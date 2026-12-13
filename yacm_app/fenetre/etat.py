"""État de la carte ouverte : calques, géométrie, titre, styles."""
from __future__ import annotations

from PySide6.QtWidgets import QMenu, QMessageBox, QInputDialog
from yacm_engine.i18n import dname, tr
from ..couleurs_ui import AVERTISSEMENT
from ..confirmations import confirmer
from ..workspace import slugify as _slug
from ..dialogs import ApplyStyleDialog


class EtatMixin:
    """État de la carte ouverte : calques, géométrie, titre, styles."""

    # ================================================================== accès modèle
    def objs(self) -> list:
        return self.card["objets"]

    def obj(self, oid: str):
        return next((o for o in self.card["objets"] if o["id"] == oid), None)

    def etat_de_reference(self):
        """Carte telle qu'à son ouverture : « Appliquer à d'autres cartes » y compare la carte courante, même après un enregistrement.
        None si la carte n'a pas été ouverte depuis un fichier (le dialogue compare alors à la dernière version enregistrée)."""
        return self._ouverture

    def sel_obj(self):
        return self.obj(self.sel[4:]) if self.sel and self.sel.startswith("obj:") else None

    def is_locked(self, key: str) -> bool:
        if key.startswith("obj:"):
            o = self.obj(key[4:])
            return bool(o and o.get("verrou"))
        return self.card["verrous"].get(key, True)

    def locks(self) -> dict:
        d = {k: self.card["verrous"].get(k, True) for k in self.data.calques(self.card.get("type"))}
        for o in self.objs():
            d["obj:" + o["id"]] = bool(o.get("verrou"))
        return d

    def geom_of(self, key: str):
        """(cx, cy, w, h, rot) d'un élément, calculé depuis la carte (None si inexistant)."""
        if key.startswith("obj:"):
            o = self.obj(key[4:])
            if not o:
                return None
            if o["kind"] == "image":
                img = self.data.image(o.get("fichier"))
                s = o.get("echelle", 1.0)
                w, h = (img.width() * s, img.height() * s) if img else (100.0, 100.0)
            else:
                w, h = float(o["l"]), float(o["h"])
            return o["x"], o["y"], w, h, o.get("rot", 0)
        cal = self.data.calques(self.card.get("type")).get(key)
        pl = self.data.val(self.card, cal["zone"]) if cal else None
        if pl is None:
            return None
        if cal["point"]:                                   # position seule : la taille est celle de l'image
            img = self.data.image(self.data.val(self.card, cal["image"])) if cal.get("image") else None
            w, h = (img.width(), img.height()) if img else (145, 145)
            return pl[0] + w / 2, pl[1] + h / 2, w, h, self._cal_rot(cal)
        return pl[0] + pl[2] / 2, pl[1] + pl[3] / 2, pl[2], pl[3], self._cal_rot(cal)

    def _cal_rot(self, cal) -> float:
        """Angle enregistré d'un champ (0 si son nœud ne gère pas la rotation)."""
        return float(self.data.val(self.card, cal["rotation"], 0) or 0) if cal and cal.get("rotation") else 0.0

    def _rotatable(self, key: str) -> bool:
        """Un objet libre ou un champ dont le nœud déclare une rotation."""
        if key.startswith("obj:"):
            return True
        return bool((self.data.calques(self.card.get("type")).get(key) or {}).get("rotation"))

    def _set_cal_rot(self, cal, rot) -> None:
        if cal.get("rotation"):
            r = round(((rot + 180) % 360) - 180, 1)
            if r:
                self.data.setval(self.card, cal["rotation"], r)
            else:
                self.card.get("valeurs", {}).pop(cal["rotation"], None)            # 0 = valeur par défaut : rien dans le fichier

    def set_geom(self, key: str, cx, cy, w, h, rot):
        if key.startswith("obj:"):
            o = self.obj(key[4:])
            o["x"], o["y"], o["rot"] = round(cx, 1), round(cy, 1), round(rot, 1)
            if o["kind"] == "image":
                img = self.data.image(o.get("fichier"))
                if img:
                    o["echelle"] = round(max(0.02, w / img.width()), 4)
            else:
                o["l"], o["h"] = round(max(10, w)), round(max(10, h))
        else:
            cal = self.data.calques(self.card.get("type"))[key]
            self._set_cal_rot(cal, rot)
            if cal["point"]:
                self.data.setval(self.card, cal["zone"], [round(cx - w / 2), round(cy - h / 2)])
            else:
                self.data.setval(self.card, cal["zone"], [round(cx - w / 2), round(cy - h / 2), round(w), round(h)])

    # ================================================================== état <-> interface
    def sync_ui(self):
        """Recharge tous les widgets depuis self.card (les panneaux sont reconstruits si le type de carte change)."""
        self._loading = True
        sig = self.data.type_signature(self.card.get("type"))
        if self.panels.type_id != self.card.get("type") or getattr(self, "_panels_sig", None) != sig:       # nouveau type, ou même type dont les éléments ont changé (éditeur)
            self.panels.rebuild(self.card.get("type"))
            self._panels_sig = sig
        self.panels.load(self.card)
        self.panels.mark_ecarts(self.card)
        self.serie_box.refresh()
        sid = (self.card.get("serie") or {}).get("id")
        self.act_apply_serie.setEnabled(bool(sid and self.data.serie_infos(sid)))
        self.apply_box.setVisible(self.data.project is not None)
        self._loading = False
        self._update_style_label()
        self.refresh_layers()
        self.refresh_props()
        self._update_title()
        self.refresh_history()

    def _update_style_label(self):
        so = self.card.get("style_origine") or {}
        n = sum(len(v) for v in self.data.style_diff(self.card, so.get("id")).values())
        if getattr(self, "editeur", None):                          # éditeur de type : l'écart est voulu (réglages propres au type), pas un avertissement
            ecart = ("<br><span style='color:#8d8576'>" + tr("Réglages propres au type (différents du style) : {n}", n=n) + "</span>") if n else tr("<br><span style='color:#8d8576'>Identique au style</span>")
        else:
            ecart = ("<br><span style='color:" + AVERTISSEMENT + "'>" + tr("Éléments modifiés depuis ce style : {n}", n=n) + "</span>") if n else tr("<br><span style='color:#8d8576'>Identique au style</span>")
        rappel = ("<br><span style='color:#8d8576'>" + tr("Éditeur de type : ces réglages deviennent les valeurs par défaut du type.") + "</span>") if getattr(self, "editeur", None) else ""
        self.lbl_style.setText(tr("Style d'origine : <b>{nom}</b>", nom=dname(self.data.styles.get(so.get("id"), {"nom": so.get("nom", "—")}))) + ecart + rappel)

    def mark_dirty(self):
        if not self.dirty:
            self.dirty = True
        self._update_title()

    def _update_title(self):
        name = self.path.stem if self.path else tr("nouvelle carte")
        deck = self.data.deck()["nom"] if self.data.project else tr("aucun projet")
        emb = tr(" · pack embarqué (lecture seule)") if self.data.embedded_from else ""
        if getattr(self, "editeur", None):
            self.setWindowTitle(tr("{mark}ÉDITEUR DE TYPE — {t} · {pack} · YACM", mark="● " if self.dirty else "",
                                   t=dname(self.data.types.get(self.editeur["type"], {"nom": self.editeur["type"]})), pack=self.data.pack.nom))
            self._maj_bouton_enreg()
            return
        self.setWindowTitle(tr("{mark}{name} — projet « {deck} » · {pack}{emb} · YACM", mark="● " if self.dirty else "", name=name,
                               deck=deck, pack=self.data.pack.nom if self.data.pack else "—", emb=emb))
        if hasattr(self, "act_save"):
            temp = bool(self.data.session and self.data.session["kind"] == "deck" and self.data.project)
            self.act_save.setText(tr("Importer le projet dans mes projets") if temp else tr("Enregistrer le projet"))
            tip = tr("Ce deck est temporaire : l'importer dans vos projets le rend permanent (la carte en cours y est enregistrée)") if temp else \
                tr("Enregistre le projet « {deck} » avec la carte en cours", deck=deck) if self.data.project else \
                tr("Enregistre la carte dans un projet — un projet sera créé si besoin")
            self.act_save.setToolTip(tip)

    def _mentions_menu(self, edit, btn):
        m = QMenu(self)
        for cat in self.data.mention_cats:
            sub = m.addMenu(dname(cat))
            if not cat["mentions"]:
                sub.addAction(tr("(vide)")).setEnabled(False)
            for t in cat["mentions"]:
                a = sub.addAction(t.replace("\n", " ↵ ") + ("   ★" if t in cat.get("perso", []) else ""))
                a.triggered.connect(lambda _=False, t=t: edit.setPlainText(t))
        m.addSeparator()
        a_save = m.addAction(tr("Enregistrer cette mention…"))
        r = m.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
        if r == a_save:
            self._save_mention(edit)

    def _save_mention(self, edit):
        txt = edit.toPlainText().strip()
        if not txt:
            self._flash(tr("Le texte du bas est vide"), warn=True)
            return
        names = [dname(c) for c in self.data.mention_cats] + [tr("＋ Nouvelle catégorie…")]
        name, ok = QInputDialog.getItem(self, tr("Enregistrer la mention"), tr("Catégorie :"), names, 0, False)
        if not ok:
            return
        if name.startswith("＋"):
            n, ok = QInputDialog.getText(self, tr("Nouvelle catégorie"), tr("Nom de la catégorie :"))
            if not ok or not n.strip():
                return
            cid = self.data.new_mention_cat(n.strip())
        else:
            cid = next(c["id"] for c in self.data.mention_cats if dname(c) == name)
        self.data.save_mention(cid, txt)
        self._flash(tr("Mention enregistrée dans « {cat} »", cat=name if not name.startswith("＋") else n))

    def action_apply_style(self, reapply: bool):
        so = self.card.get("style_origine") or {}
        if reapply and so.get("id") not in self.data.styles:
            self._flash(tr("Le style d'origine n'existe plus"), warn=True)
            return
        dlg = ApplyStyleDialog(self.data, self.card, so.get("id") if reapply else None, self)
        if dlg.exec():
            sid, cats, reset = dlg.result_values()
            keep_obj = dlg.keep_objects()
            if not keep_obj:
                n = len(self.card.get("objets") or [])
                if QMessageBox.question(self, tr("Supprimer mes objets ?"),
                                        tr("{n} objet(s) ajouté(s) à cette carte seront supprimés.", n=n),
                                        QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
                    return
            if dlg.changes_type():
                self.data.convert_card(self.card, sid, cats, reset, keep_obj)
                self.commit()
                self.sync_ui()
                self._flash(tr("Style « {nom} » appliqué", nom=dname(self.data.styles[sid])))
                return
            if not cats:
                return
            self.data.apply_style(self.card, sid, cats, reset, keep_obj)
            self.commit()
            self.sync_ui()
            self._flash(tr("Style « {nom} » appliqué", nom=dname(self.data.styles[sid])))

    def action_save_style(self):
        name, ok = QInputDialog.getText(self, tr("Enregistrer comme style"), tr("Nom du style :"),
                                        text=(self.card.get("style_origine") or {}).get("nom", "") + " (perso)")
        if not ok or not name.strip():
            return
        if _slug(name) in self.data.styles and not confirmer(
                self, tr("Style existant"), tr("Un style porte déjà ce nom. Le remplacer par votre version ?")):
            return
        portee = "type"
        box = QMessageBox(self)
        box.setWindowTitle(tr("Portée du style"))
        box.setText(tr("Où ce style sera-t-il utilisable ?"))
        var = self.data.card_variant(self.card)
        b_var = box.addButton(tr("Cette variante seulement"), QMessageBox.AcceptRole) if var else None
        b_type = box.addButton(tr("Tout ce type de carte"), QMessageBox.AcceptRole)
        b_pack = box.addButton(tr("Tout le pack (tous les types)"), QMessageBox.AcceptRole)
        box.addButton(tr("Annuler"), QMessageBox.RejectRole)
        box.exec()
        c = box.clickedButton()
        if c is b_var:
            portee = "variante"
        elif c is b_pack:
            portee = "pack"
        elif c is not b_type:
            return
        self.data.save_style(self.card, name.strip(), portee=portee)
        self.commit()
        self._update_style_label()
        self._flash(tr("Style « {nom} » enregistré dans USERDATA/STYLES", nom=name.strip()))
