"""Export des cartes (images, planches, PDF)."""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget
from pathlib import Path

from yacm_engine.i18n import tr
from ..couleurs_ui import AVERTISSEMENT
from ..confirmations import confirmer

from .apercus import GridPreview
from ..erreurs import afficher_erreur
from ..widgets_peinture import choisir_couleur

_log = logging.getLogger("yacm")


class ExportDialog(QDialog):
    """Fenêtre d'export unique : carte courante, planche du deck, PNG individuels."""

    def __init__(self, data, files, card, card_stem, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QSpinBox
        from ..deck import sheet_plan
        self._plan = sheet_plan
        from ..deck import group_by_format, reference_format
        self.groups = group_by_format(data, files) if files else {}
        self.ref_format = reference_format(self.groups) if self.groups else tuple(data.pack.format)
        self.data, self.files, self.card, self.card_stem = data, files, card, card_stem
        self.deck = data.deck()
        g = self.deck["grille"]
        ex = self.deck.get("export", {})
        self.setWindowTitle(tr("Exporter — {deck}", deck=self.deck["nom"]))
        self.setMinimumWidth(660)
        lay = QVBoxLayout(self)

        self.chk_card = QCheckBox(tr("Carte courante en PNG"))
        self.chk_card.setChecked(ex.get("carte", True))
        self.chk_all = QCheckBox(tr("PNG individuels du deck ({n}), numérotés dans l'ordre du deck", n=len(files)))
        self.chk_all.setChecked(ex.get("individuels", False))
        self.chk_sheet = QCheckBox(tr("Planche du deck ({n} carte(s))", n=len(files)))
        self.chk_sheet.setChecked(ex.get("planche", True))
        for c in (self.chk_card, self.chk_all, self.chk_sheet):
            c.toggled.connect(self._update)
        lay.addWidget(self.chk_card)
        lay.addWidget(self.chk_all)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Échelle des PNG :")))
        self.cb_scale = QComboBox()
        fw, fh = data.pack.format
        self.cb_scale.addItem(f"{fw} × {fh}  (1×)", 1.0)
        self.cb_scale.addItem(f"{fw * 2} × {fh * 2}  (2×)", 2.0)
        self.cb_scale.setCurrentIndex(1 if ex.get("echelle", 1.0) == 2.0 else 0)
        row.addWidget(self.cb_scale)
        row.addStretch(1)
        lay.addLayout(row)
        from yacm_engine import nommage
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Nom des fichiers PNG :")))
        self.cb_nommage = QComboBox()
        libelles = {"pos_nom_id": tr("Rang_nom_identifiant"), "pos_nom": tr("Rang_nom"), "nom_id": tr("Nom_identifiant"), "nom": tr("Nom")}
        defaut_pack = nommage.modele_du_pack(data.pack)
        if defaut_pack not in nommage.MODELES:                 # le pack propose son propre modèle : il s'ajoute à la liste commune
            self.cb_nommage.addItem(tr("Modèle du pack : {m}", m=defaut_pack), defaut_pack)
        for k in nommage.MODELES:
            self.cb_nommage.addItem(libelles[k] + ("  " + tr("(défaut du pack)") if k == defaut_pack else ""), k)
        self.cb_nommage.setCurrentIndex(max(0, self.cb_nommage.findData(ex.get("nommage") or defaut_pack)))
        self.cb_nommage.setToolTip(tr("Rang dans le deck, nom de la carte (« Renommer… » dans la galerie) et identifiant court de la carte, qui ne change jamais."))
        row.addWidget(self.cb_nommage, 1)
        lay.addLayout(row)
        lay.addSpacing(6)
        lay.addWidget(self.chk_sheet)

        # --- options de la planche
        self.box_sheet = QWidget()
        sl = QVBoxLayout(self.box_sheet)
        sl.setContentsMargins(26, 0, 0, 0)
        r = QHBoxLayout()
        self.sp_rows, self.sp_cols = QSpinBox(), QSpinBox()
        for sp, v in ((self.sp_rows, g["lignes"]), (self.sp_cols, g["colonnes"])):
            sp.setRange(1, 30)
            sp.setValue(v)
            sp.valueChanged.connect(self._update)
        r.addWidget(QLabel(tr("Lignes")))
        r.addWidget(self.sp_rows)
        r.addWidget(QLabel(tr("Colonnes")))
        r.addWidget(self.sp_cols)
        r.addSpacing(16)
        r.addWidget(QLabel(tr("Fond")))
        self.bg = g["fond"]
        self.btn_bg = QPushButton("  ")
        self.btn_bg.setFixedWidth(60)
        self.btn_bg.clicked.connect(self._pick_bg)
        r.addWidget(self.btn_bg)
        r.addStretch(1)
        sl.addLayout(r)
        self.chk_multi = QCheckBox(tr("Générer autant de planches que nécessaire si le deck dépasse la grille"))
        self.chk_multi.setChecked(g.get("planches_multiples", True))
        self.chk_multi.toggled.connect(self._update)
        sl.addWidget(self.chk_multi)
        from ..deck import profil_defaut, profils_export
        self.profils = profils_export(data.pack)
        r = QHBoxLayout()
        r.addWidget(QLabel(tr("Profil d'export")))
        self.cb_profil = QComboBox()
        for p in self.profils:
            self.cb_profil.addItem(p["nom"] if p["id"] != "libre" else tr(p["nom"]), p["id"])
        self.cb_profil.setCurrentIndex(max(0, self.cb_profil.findData(profil_defaut(data.pack, g))))
        self.cb_profil.setToolTip(tr("Limites de la planche (taille en pixels, lignes, colonnes) : une planche trop grande est réduite pour les respecter."))
        self.cb_profil.currentIndexChanged.connect(self._update)
        self.cb_profil.activated.connect(self._profil_choisi)
        r.addWidget(self.cb_profil, 1)
        sl.addLayout(r)
        self.lbl_warn = QLabel("")
        self.lbl_warn.setWordWrap(True)
        self.lbl_warn.setStyleSheet(f"color:{AVERTISSEMENT};")
        sl.addWidget(self.lbl_warn)
        self.grid = GridPreview()
        self.grid.ratio = tuple(self.ref_format)
        self.grid.ratio = self.ref_format
        sl.addWidget(self.grid)
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("muted")
        self.lbl_info.setWordWrap(True)
        sl.addWidget(self.lbl_info)
        r = QHBoxLayout()
        r.addWidget(QLabel(tr("Nom de la planche :")))
        self.ed_name = QLineEdit(ex.get("nom_planche", ""))
        self.ed_name.setPlaceholderText(tr("DECK_AAAAMMJJ-HHMMSS"))
        r.addWidget(self.ed_name, 1)
        sl.addLayout(r)
        lay.addWidget(self.box_sheet)

        # --- destination
        lay.addSpacing(6)
        self.default_dir = data.user / "EXPORTS" / (data.project.name if data.project else "carte")
        last = ex.get("dossier")
        self.custom = bool(last)
        self.ed_dir = QLineEdit(last or str(self.default_dir))
        self.ed_dir.textEdited.connect(self._dir_edited)
        b = QPushButton(tr("Parcourir…"))
        b.clicked.connect(self._pick_dir)
        b_def = QPushButton(tr("Dossier par défaut"))
        b_def.clicked.connect(self._reset_dir)
        r = QHBoxLayout()
        r.addWidget(QLabel(tr("Destination :")))
        r.addWidget(self.ed_dir, 1)
        r.addWidget(b)
        r.addWidget(b_def)
        lay.addLayout(r)
        self.lbl_dest = QLabel("")
        self.lbl_dest.setObjectName("muted")
        self.lbl_dest.setWordWrap(True)
        lay.addWidget(self.lbl_dest)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.button(QDialogButtonBox.Close).setText(tr("Fermer"))
        self.btn_go = bb.addButton(tr("Exporter"), QDialogButtonBox.AcceptRole)
        self.btn_go.setObjectName("accent")
        self.btn_go.clicked.connect(self._export)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._update()

    # -- interface
    def _pick_bg(self):
        c = choisir_couleur(self.data, self.btn_bg, self.bg, tr("Couleur de fond de la planche"))
        if c:
            self.bg = c
            self._update()

    def _dir_edited(self, _t):
        self.custom = Path(self.ed_dir.text()) != self.default_dir
        self._update()

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, tr("Choisir le dossier d'export"), self.ed_dir.text())
        if d:
            self.ed_dir.setText(d)
            self.custom = Path(d) != self.default_dir
            self._update()

    def _reset_dir(self):
        self.ed_dir.setText(str(self.default_dir))
        self.custom = False
        self._update()

    def profil(self) -> dict:
        pid = self.cb_profil.currentData()
        return next((p for p in self.profils if p["id"] == pid), self.profils[0])

    def set_profil(self, pid: str):
        """Choisit un profil comme le ferait l'utilisateur (la grille et le fond du profil sont appliqués)."""
        self.cb_profil.setCurrentIndex(max(0, self.cb_profil.findData(pid)))
        self._profil_choisi()

    def _profil_choisi(self, *_):
        """Choix explicite d'un profil : sa grille et son fond deviennent ceux de la planche (l'ouverture du dialogue ne touche pas aux réglages du deck)."""
        pf = self.profil()
        if pf.get("grille"):
            self.sp_rows.setValue(pf["grille"][0])
            self.sp_cols.setValue(pf["grille"][1])
        if pf.get("fond"):
            self.bg = pf["fond"]
        self._update()

    def _update(self, *_):
        r, c = self.sp_rows.value(), self.sp_cols.value()
        pf = self.profil()
        self.box_sheet.setVisible(self.chk_sheet.isChecked())
        pl = self._plan(len(self.files), r, c, pf, self.ref_format)
        self.btn_bg.setStyleSheet(f"QPushButton{{background:{self.bg}; border:1px solid #6a6258;}}")
        warns = []
        if pl["hors_limites"]:
            lim = " × ".join(x for x in (tr("{n} lignes", n=pf["max_lignes"]) if pf.get("max_lignes") else "",
                                         tr("{n} colonnes", n=pf["max_colonnes"]) if pf.get("max_colonnes") else "") if x)
            warns.append(tr("⚠ Hors limites du profil « {p} » (maximum {l}){r}.", p=pf["nom"], l=lim,
                            r=tr(" : la planche sera réduite pour tenir dans {px} px", px=pf["max_px"]) if pf.get("max_px") else ""))
        multi = self.chk_multi.isChecked()
        pages = -(-len(self.files) // pl["slots"]) if self.files else 0
        if pl["overflow"] and not multi:
            warns.append(tr("⚠ {n} carte(s) ne tiennent pas dans la grille et ne seront pas exportées (cochez « Générer autant de planches que nécessaire »).", n=pl["overflow"]))
        if len(self.groups) > 1:
            warns.append(tr("⚠ Le deck mélange {n} formats ({f}) : le mode d'export de la planche vous sera demandé.", n=len(self.groups),
                            f=", ".join(f"{w}×{h}" for w, h in self.groups)))
        self.lbl_warn.setText("\n".join(warns))
        self.grid.set_state(r, c, pl["used"], 0 if multi else pl["overflow"])
        w, h = pl["size"]
        self.lbl_info.setText(tr("{u} carte(s) / {s} emplacements — planche {w} × {h} px", u=pl["used"], s=pl["slots"], w=w, h=h)
                              + (tr(" (échelle {p})", p=f"{pl['scale']:.0%}") if pl["reduit"] else "")
                              + (("\n" + tr(pf["aide"], c=c, r=r, u=pl["used"])) if pf.get("aide") else "")
                              + (("\n" + tr("{n} cartes → {p} planches ; la dernière contient {u} carte(s).", n=len(self.files), p=pages,
                                           u=len(self.files) - (pages - 1) * pl["slots"])) if multi and pages > 1 else ""))
        if self.custom:
            self.lbl_dest.setText(tr("Les fichiers seront écrits directement dans ce dossier."))
        else:
            self.lbl_dest.setText(tr("Un sous-dossier daté AAAAMMJJ-HHMMSS sera créé à chaque export."))
        any_ = self.chk_card.isChecked() or self.chk_all.isChecked() or self.chk_sheet.isChecked()
        self.btn_go.setEnabled(any_ and (bool(self.files) or self.chk_card.isChecked()))
        if not self.files:
            self.chk_all.setEnabled(False)
            self.chk_sheet.setEnabled(False)

    def _save_choices(self):
        self.deck["grille"] = {"lignes": self.sp_rows.value(), "colonnes": self.sp_cols.value(), "fond": self.bg,
                               "profil": self.cb_profil.currentData(), "limite_tts": self.cb_profil.currentData() == "tts", "planches_multiples": self.chk_multi.isChecked()}
        self.deck["export"] = {"carte": self.chk_card.isChecked(), "individuels": self.chk_all.isChecked(),
                               "planche": self.chk_sheet.isChecked(), "echelle": self.cb_scale.currentData(),
                               "nom_planche": self.ed_name.text().strip(), "nommage": self.cb_nommage.currentData(),
                               "dossier": self.ed_dir.text() if self.custom else ""}
        self.data.save_deck(self.deck)

    # -- formats mélangés
    def ask_mixed_formats(self):
        """Avertissement « formats mélangés » : renvoie le mode d'export de la planche
        (marges / rogne / tel_quel / separe) ou None si l'utilisateur annule."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(tr("Formats de cartes différents"))
        box.setText(tr("Ce deck contient des cartes de formats différents :\n{l}\n\nUne planche demande des cartes de même taille. Que faire ?",
                       l="\n".join(f"• {w} × {h} px : {len(fl)} carte(s)" for (w, h), fl in self.groups.items())))
        b_adj = box.addButton(tr("Ajuster automatiquement la résolution…"), QMessageBox.AcceptRole)
        b_asis = box.addButton(tr("Exporter tel quel"), QMessageBox.AcceptRole)
        b_sep = box.addButton(tr("Exporter séparément, un fichier par format"), QMessageBox.AcceptRole)
        box.addButton(tr("Annuler l'export"), QMessageBox.RejectRole)
        box.exec()
        c = box.clickedButton()
        if c is b_asis:
            return "tel_quel"
        if c is b_sep:
            return "separe"
        if c is not b_adj:
            return None
        w, h = self.ref_format
        sub = QMessageBox(self)
        sub.setWindowTitle(tr("Ajuster la résolution"))
        sub.setText(tr("Toutes les cartes sont ramenées au format le plus répandu ({w} × {h}).", w=w, h=h))
        b_m = sub.addButton(tr("Garder les proportions (marges)"), QMessageBox.AcceptRole)
        b_r = sub.addButton(tr("Rogner pour remplir"), QMessageBox.AcceptRole)
        sub.addButton(tr("Annuler l'export"), QMessageBox.RejectRole)
        sub.exec()
        return "marges" if sub.clickedButton() is b_m else "rogne" if sub.clickedButton() is b_r else None

    # -- export
    def _export(self):
        import time
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QProgressDialog
        from ..workspace import slugify
        from ..deck import export_sheet, split_pages, page_name
        from yacm_engine import render_card

        self._save_choices()
        mixed_mode = None
        if self.chk_sheet.isChecked() and len(self.groups) > 1:
            mixed_mode = self.ask_mixed_formats()
            if mixed_mode is None:
                return
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = Path(self.ed_dir.text().strip() or self.default_dir)
        out = base if self.custom else base / stamp
        scale = self.cb_scale.currentData()
        n_total = (1 if self.chk_card.isChecked() else 0) + (len(self.files) if self.chk_all.isChecked() else 0) \
            + (len(self.files) if self.chk_sheet.isChecked() else 0)
        noms = self.data.noms_export(self.files, self.cb_nommage.currentData())
        nom_de = lambda p: f"{noms[p]}.png"
        courante = next((f for f in self.files if f.stem == self.card_stem), None)
        card_name = nom_de(courante) if courante is not None else f"{slugify(self.card_stem)}.png"
        sheet_name = (slugify(self.ed_name.text()) if self.ed_name.text().strip() else f"DECK_{stamp}") + ".png"
        targets = []
        if self.chk_card.isChecked():
            targets.append(out / card_name)
        slots = self.sp_rows.value() * self.sp_cols.value()
        multi = self.chk_multi.isChecked()

        def pages_of(name, fl):
            """[(nom de fichier, cartes)] : une planche, ou autant que nécessaire."""
            ch = split_pages(fl, slots) if multi else [fl[:slots]]
            return [(page_name(name, i, len(ch)), c) for i, c in enumerate(ch)]

        sheet_jobs = []
        if self.chk_sheet.isChecked():
            base_jobs = [(sheet_name.replace(".png", f"_{w}x{h}.png"), fl, "tel_quel") for (w, h), fl in self.groups.items()] \
                if mixed_mode == "separe" else [(sheet_name, self.files, mixed_mode or "marges")]
            for name, fl, md in base_jobs:
                sheet_jobs += [(n, c, md) for n, c in pages_of(name, fl)]
            targets += [out / n for n, _, _ in sheet_jobs]
        if self.chk_all.isChecked():
            targets += [out / "cartes" / nom_de(p) for p in self.files]
        if self.custom:
            exist = [t for t in targets if t.exists()]
            if exist and not confirmer(
                    self, tr("Fichiers existants"), tr("{n} fichier(s) existent déjà dans la destination et seront remplacés. Continuer ?", n=len(exist))):
                return
        pd = QProgressDialog(tr("Export en cours…"), tr("Annuler"), 0, max(1, n_total), self)
        pd.setWindowModality(Qt.WindowModal)
        pd.setMinimumDuration(0)
        done = [0]

        class Cancelled(Exception):
            pass

        def tick(label=""):
            done[0] += 1
            pd.setValue(min(done[0], pd.maximum()))
            if label:
                pd.setLabelText(label)
            QApplication.processEvents()
            if pd.wasCanceled():
                raise Cancelled()

        result = []
        try:
            out.mkdir(parents=True, exist_ok=True)
            if self.chk_card.isChecked():
                render_card(self.card, self.data.pack, scale=scale).save(str(out / card_name), "PNG")
                tick(tr("Carte courante…"))
                result.append(f"• {card_name}")
            if self.chk_all.isChecked():
                (out / "cartes").mkdir(exist_ok=True)
                for i, p in enumerate(self.files, 1):
                    render_card(self.data.load_card(p), self.data.pack, scale=scale).save(
                        str(out / "cartes" / nom_de(p)), "PNG")
                    tick(tr("PNG individuels… {i}/{n}", i=i, n=len(self.files)))
                result.append(tr("• cartes/ ({n} PNG)", n=len(self.files)))
            if self.chk_sheet.isChecked():
                done_cards = [0]
                for name, fl, md in sheet_jobs:
                    pl = export_sheet(self.data, fl, self.sp_rows.value(), self.sp_cols.value(), self.bg,
                                      self.profil(), out / name, lambda i, n: tick(tr("Planche {f}… {i}/{n}", f=name, i=i + 1, n=n)), mode=md)
                    done_cards[0] += len(fl)
                    result.append(tr("• {f} — {w} × {h} px ({c} colonnes, {r} lignes, {u} cartes)", f=name, w=pl["size"][0],
                                     h=pl["size"][1], c=self.sp_cols.value(), r=self.sp_rows.value(), u=pl["used"]))
        except Cancelled:
            return
        except Exception as exc:
            _log.exception("exception rattrapée")
            pd.cancel()
            afficher_erreur(self, tr("Export impossible"), exc)
            return
        pd.setValue(pd.maximum())
        box = QMessageBox(self)
        box.setWindowTitle(tr("Export terminé"))
        box.setText(f"{out}\n\n" + "\n".join(result))
        b_open = box.addButton(tr("Ouvrir le dossier"), QMessageBox.ActionRole)
        box.addButton(tr("Fermer"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() == b_open:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        self.accept()
