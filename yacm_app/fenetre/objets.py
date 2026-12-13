"""Édition des objets de la carte : réglages, ajout, déplacement, aperçu interactif."""
from __future__ import annotations

import copy
from pathlib import Path
from PySide6.QtCore import Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit
from yacm_engine.i18n import tr
from ..diagnostic import perf
from ..workspace import CARD_EXTS
from ..dialogs import LibraryDialog
from yacm_engine import ordre
from yacm_engine.draw import strip_markup
from ..widgets import RichEdit
from ..noms_objets import nom_unique
from ..widgets_peinture import choisir_couleur


class ObjetsMixin:
    """Édition des objets de la carte : réglages, ajout, déplacement, aperçu interactif."""
    _ext_geste = None                                  # (clé, extension de hauteur mesurée au début du geste de redimensionnement)

    # ------------------------------------------------------------------ propriétés
    def _lock_toggled(self, on):
        if self._pl or not self.sel:
            return
        o = self.sel_obj()
        if o:
            o["verrou"] = on
        else:
            self.card["verrous"][self.sel] = on
        self.commit()
        self.refresh_layers()
        self.refresh_props()
        self.preview.locks = self.locks()
        self.preview.update()

    def _coords_edited(self, *_):
        if self._pl or not self.sel or self.is_locked(self.sel):
            return
        g = self.geom_of(self.sel)
        if not g:
            return
        o = self.sel_obj()
        w, h = self.sp_w.value(), self.sp_h.value()
        if not o and not self.data.calques(self.card.get("type")).get(self.sel, {}).get("redimensionnable", True):
            w, h = g[2], g[3]
        if o and o["kind"] == "image":
            ratio = g[3] / g[2] if g[2] else 1
            h = w * ratio
        self.set_geom(self.sel, self.sp_x.value() + w / 2, self.sp_y.value() + h / 2, w, h, self.sp_rot.value())
        self.commit("coords:" + self.sel)
        self.refresh_props()

    def _rot_by(self, d):
        o = self.sel_obj()
        if o is None:                                     # champ du type de carte
            cal = self.data.calques(self.card.get("type")).get(self.sel) if self.sel else None
            if not cal or not cal.get("rotation") or self.is_locked(self.sel):
                return
            avant = self.geom_of(self.sel)
            self._set_cal_rot(cal, self._cal_rot(cal) + d)
            self._propager(self.sel, avant, self.geom_of(self.sel))                       # éléments liés (rotation synchronisée)
            self.commit("rot:" + self.sel)
            self.refresh_props()
            return
        if o.get("verrou"):
            return
        g = self.geom_of(self.sel)
        self.set_geom(self.sel, g[0], g[1], g[2], g[3], (o.get("rot", 0) + d + 180) % 360 - 180)         # via set_geom : les éléments liés suivent
        self.commit()
        self.refresh_props()

    def reset_position(self):
        key = self.sel
        if not key or key.startswith("obj:"):
            return
        cal = self.data.calques(self.card.get("type")).get(key)
        snap = (self.card.get("style_origine") or {}).get("snapshot") or {}
        if cal and cal["zone"] in snap:
            self.data.setval(self.card, cal["zone"], list(snap[cal["zone"]]))
            if cal.get("rotation"):
                self._set_cal_rot(cal, float(snap.get(cal["rotation"], 0) or 0))
            self.commit()
            self.refresh_props()
            self._flash(tr("Position du style rétablie"))

    def _obj_flags_edited(self, *_):
        o = self.sel_obj()
        if self._pl or not o:
            return
        o["visible"] = self.chk_visible.isChecked()
        if o.get("dessus", o["kind"] == "texte") != self.chk_dessus.isChecked() and self.card.get("ordre"):
            self.card["ordre"] = [k for k in self.card["ordre"] if k != "obj:" + o["id"]]      # reprend sa place d'origine
        o["dessus"] = self.chk_dessus.isChecked()
        o["contour"] = self.chk_contour.isChecked()
        o["marge"] = self.sp_marge.value()
        mode = self.cb_contour_mode.currentData() or "auto"
        if mode == "auto":
            o.pop("contour_mode", None)                          # valeur par défaut : rien dans le fichier
        else:
            o["contour_mode"] = mode
        self.cb_contour_mode.setEnabled(o["contour"])
        self.commit("flags")
        self.refresh_layers()

    def _evite_edited(self, on):
        o = self.sel_obj()
        if self._pl or not o:
            return
        if on:
            o["evite"] = True
        else:
            o.pop("evite", None)                      # valeur par défaut : rien dans le fichier
        self.commit("op:evite")

    def _objprop(self, k, v):
        o = self.sel_obj()
        if self._pl or not o:
            return
        o[k] = v
        self.commit("op:" + k)

    def _objtext_edited(self):
        o = self.sel_obj()
        if self._pl or not o:
            return
        o["markup"] = self.o_text.markup()
        first = strip_markup(o["markup"]).strip().split("\n")[0][:24]
        if not o.get("nom_perso") and (o.get("nom", "").startswith(("Texte", "Encart", tr("Texte"), tr("Encart"))) or not o.get("nom")):
            o["nom"] = first or tr("Encart de texte")
        self.commit("objtext")
        self.refresh_layers()

    def _objsize_edited(self, *_):
        o = self.sel_obj()
        if self._pl or not o:
            return
        self.o_size.setEnabled(not self.o_auto.isChecked())
        o["taille"] = None if self.o_auto.isChecked() else self.o_size.value()
        self.commit("objsize")

    def _cadre_edited(self, *_):
        o = self.sel_obj()
        if self._pl or not o:
            return
        cad = o.setdefault("cadre", {})
        cad["actif"] = self.o_cadre.isChecked()
        cad["epaisseur"] = self.o_cadre_ep.value()
        cad["rayon"] = self.o_rayon.value()
        if self.o_fond.isChecked():
            cad["fond"] = cad.get("fond") or "#ffffffff"
        else:
            cad["fond"] = None
        self.commit("cadre")

    def _cadre_color(self, which):
        o = self.sel_obj()
        if not o:
            return
        cad = o.setdefault("cadre", {})
        cur = cad.get("couleur", "#000000") if which == "couleur" else (cad.get("fond") or "#ffffffff")
        bouton = self.o_cadre_col if which == "couleur" else self.o_fond_col
        c = choisir_couleur(self.data, bouton, cur, tr("Couleur du cadre") if which == "couleur" else tr("Couleur de fond"), alpha=which == "fond")
        if c:
            cad[which] = c if which == "couleur" else QColor(c).name(QColor.HexArgb)
            if which == "fond":
                self.o_fond.setChecked(True)
            self.commit()

    # ------------------------------------------------------------------ objets
    def add_image_object(self):
        dlg = LibraryDialog(self.data, self.data.dossier_images(), tr("Bibliothèque d'images"), self)
        if dlg.exec() and dlg.selected:
            self._add_image(dlg.selected)

    def _add_image(self, rel):
        if self.data.image(rel) is None:
            self._flash(tr("Image illisible : {rel}", rel=rel), warn=True)
            return
        o = self.data.make_image_object(self.card, rel)
        self.objs().append(o)
        self.commit()
        self.select("obj:" + o["id"])
        self.tabs.setCurrentIndex(2)

    def change_object_image(self):
        o = self.sel_obj()
        if not o or o["kind"] != "image":
            return
        dlg = LibraryDialog(self.data, self.data.dossier_images(), tr("Changer l'image"), self)
        if dlg.exec() and dlg.selected:
            img = self.data.image(dlg.selected)
            if img:
                o["fichier"] = dlg.selected
                o["nom"] = Path(dlg.selected).stem
                self.commit()
                self.refresh_layers()
                self.refresh_props()

    def add_text_object(self):
        o = self.data.make_text_object(self.card)
        o["nom"] = nom_unique(o["nom"], (x.get("nom") for x in self.objs()))
        self.objs().append(o)
        self.commit()
        self.select("obj:" + o["id"])
        self.tabs.setCurrentIndex(2)
        self.o_text.edit.setFocus()
        self.o_text.edit.selectAll()

    def duplicate_selected(self):
        o = self.sel_obj()
        if not o:
            return
        n = copy.deepcopy(o)
        n["id"] = self.data.new_object_id(self.card)
        n["x"], n["y"] = o["x"] + 24, o["y"] + 24
        n["verrou"] = False
        n.pop("liaison", None)                                                   # la copie n'est liée à rien
        n["nom"] = nom_unique(n.get("nom") or n["id"], (x.get("nom") for x in self.objs()))
        self.objs().append(n)
        self.commit()
        self.select("obj:" + n["id"])

    def delete_selected(self):
        o = self.sel_obj()
        if not o:
            return
        self.objs().remove(o)
        self.nettoyer_liaisons_carte()
        ordre.normalize(self.data.pack, self.card, self.data.type_of(self.card.get("type")))
        self.commit()
        self.select(None)

    def move_selected(self, d):
        key = self.sel
        if not key:
            return
        t = self.data.type_of(self.card.get("type"))
        toks = self._layer_tokens()
        if self.is_locked(key):
            self._flash(tr("Calque verrouillé : déverrouillez-le pour changer son ordre"), warn=True)
            return
        if not ordre.move(self.data.pack, self.card, t, key, d, toks, [k for k in toks if self.is_locked(k)]):
            return
        self.commit()
        self.refresh_layers()
        self.refresh_props()

    def reset_layer_order(self):
        if not self.card.get("ordre"):
            return
        ordre.reset(self.card)
        self.commit()
        self.refresh_layers()
        self._flash(tr("Ordre des calques rétabli"))

    # ------------------------------------------------------------------ souris / clavier (aperçu)
    def _extension_zone(self, key, final) -> float:
        """Hauteur dont la zone affichée dépasse la zone enregistrée (nœud à `extension_h`) ; 0 pour les autres éléments.
        Mesurée au début du geste : le rapport affiché reste celui d'avant tant que la carte n'est pas redessinée, alors que la zone enregistrée change à chaque
        mouvement (mesurée à chaque fois, la différence grossissait et la zone rétrécissait plus vite que la souris)."""
        cal = self.data.calques(self.card.get("type")).get(key)
        inst = self.data.types.get(self.card.get("type"), {}).get("graphe", {}).get(key)
        noeud = self.data.pack.node_of(inst) if inst else None
        if not (cal and not cal["point"] and self.report and noeud is not None and "extension_h" in noeud.entrees):
            return 0.0
        it = next((i for i in self.report.items if i["key"] == key), None)
        pl = self.data.val(self.card, cal["zone"])
        if not (it and pl):
            return 0.0
        ext = self._ext_geste[1] if self._ext_geste and self._ext_geste[0] == key else it["h"] - pl[3]
        self._ext_geste = None if final else (key, ext)
        return ext

    @perf.mesure("déplacement (gestionnaire souris)")
    def _geometry_from_preview(self, key, g, final):
        if self.is_locked(key) or not self.geom_of(key):
            return
        ext = self._extension_zone(key, final)
        self._lowres = not final
        self.set_geom(key, g["cx"], g["cy"] - ext / 2, g["w"], g["h"] - ext, g["rot"])
        self.commit("drag:" + key)
        if final:
            self._hist_flush()
        self.refresh_props()

    @Slot(str, float)
    def _wheel_scaled(self, key, k):
        if self.is_locked(key) or not self.geom_of(key):
            return
        cx, cy, w, h, rot = self.geom_of(key)
        self.set_geom(key, cx, cy, w * k, h * k, rot)
        self.commit("wheel:" + key)
        self.refresh_props()

    def _nudged(self, dx, dy):
        key = self.sel
        if not key or self.is_locked(key) or not self.geom_of(key):
            return
        cx, cy, w, h, rot = self.geom_of(key)
        self.set_geom(key, cx + dx, cy + dy, w, h, rot)
        self.commit("nudge:" + key)
        self.refresh_props()

    # ------------------------------------------------------------------ fichiers déposés / collés
    def _files_dropped(self, files):
        for f in files:
            ext = Path(f).suffix.lower()
            if ext in (".png", ".webp", ".jpg", ".jpeg", ".bmp"):
                self._add_image(self.data.import_image(f))
            elif ext in CARD_EXTS and self.maybe_save():
                self.open_path(Path(f))
                return

    def _paste_image(self):
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QPlainTextEdit)) or (w and w.parent() and isinstance(w.parent(), RichEdit)):
            if hasattr(w, "paste"):
                w.paste()
            return
        img = QApplication.clipboard().image()
        if not img.isNull():
            self._add_image(self.data.import_qimage(img, "collage"))
            self._flash(tr("Image collée dans la bibliothèque d'images"))
