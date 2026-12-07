"""Fenêtre « Export impression » : PDF pour l'imprimeur (une carte par page) ou feuilles à imprimer chez soi (A4…), avec aperçu."""
from __future__ import annotations
import logging

import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QProgressDialog, QPushButton, QScrollArea, QSplitter,
                               QTableWidget, QVBoxLayout, QWidget)

from yacm_engine import impression as imp, mise_en_page as mp
from yacm_engine.graph import render_card

from . import dos_impression as di, impression_reglages
from .impression_bord import BordBlancMixin, _spin
from .impression_champs import ChampsImpressionMixin
from .impression_tableau import remplir_tableau
from yacm_engine.i18n import tr
from .erreurs import afficher_erreur

APERCU_DPI = 50                 # résolution minimale de l'aperçu
APERCU_DPI_MAX = 150            # et maximale : l'aperçu est rendu à la taille où il s'affiche, pour que les repères restent lisibles
FORMATS = (("imprimeur", "Imprimeur : une carte par page, recto puis verso"), ("feuille", "Feuilles à imprimer chez soi : plusieurs cartes par page"),
           ("plie", "Feuilles à plier : recto et verso sur une seule face, à plier puis coller"))

_log = logging.getLogger(__name__)


class ImpressionDialog(ChampsImpressionMixin, BordBlancMixin, QDialog):
    def __init__(self, ws, parent=None):
        super().__init__(parent)
        self.ws = ws
        self.pack = ws.pack
        self.setWindowTitle(tr("Export impression"))
        self.resize(1180, 760)
        cfg = impression_reglages.nettoyer(ws.config().get("impression"))
        base = imp.parametres(self.pack)
        self.dos: list[dict] = []
        self.dos_dossier = cfg.get("dossier_png", "")
        self.couleur = cfg.get("couleur", "#000000")
        self.cartes: list[Path] = []
        self._cartes_cache: dict = {}
        self._miniatures: dict = {}
        self._page = 0

        racine = QHBoxLayout(self)
        cut = QSplitter(Qt.Horizontal)
        racine.addWidget(cut)

        # ---------------------------------------------------------------- réglages (colonne de gauche)
        gauche = QWidget()
        gl = QVBoxLayout(gauche)
        self.cb_format = QComboBox()
        for k, t in FORMATS:
            self.cb_format.addItem(tr(t), k)
        self.cb_format.setCurrentIndex(max(0, self.cb_format.findData(cfg.get("format", "imprimeur"))))
        gl.addWidget(self.cb_format)

        g1 = QGroupBox(tr("Cartes et dos"))
        f1 = QFormLayout(g1)
        self.cb_recto = QComboBox()
        self._fichiers: dict = {}                                # dossiers temporaires des .yacmdeck choisis : dossier -> nom
        self._remplir_projets(self.cb_recto)
        f1.addRow(tr("Cartes (recto) du projet"), self.cb_recto)
        self.cb_src = QComboBox()
        for k, t in (("sans", tr("Sans dos (rectos seuls)")), ("recto", tr("Le recto (identique)")), ("projet", tr("Cartes d'un projet")), ("png", tr("Dossier de PNG"))):
            self.cb_src.addItem(t, k)
        self.cb_src.setCurrentIndex(max(0, self.cb_src.findData(cfg.get("source_dos", "sans"))))
        f1.addRow(tr("Dos"), self.cb_src); self._bouton_recto(f1)
        self.cb_dos_projet = QComboBox()
        self._remplir_projets(self.cb_dos_projet)
        self.cb_dos_projet.setCurrentIndex(max(0, self._index_de(self.cb_dos_projet, cfg.get("dos_projet"))))
        self.cb_dos_projet._avant = self.cb_dos_projet.currentIndex()
        f1.addRow(tr("Projet des dos"), self.cb_dos_projet)
        r = QHBoxLayout()
        self.lbl_dossier = QLabel("")
        self.lbl_dossier.setWordWrap(True)
        b = QPushButton(tr("Choisir…"))
        b.clicked.connect(self._choisir_dossier)
        r.addWidget(b)
        r.addWidget(self.lbl_dossier, 1)
        self.row_dossier = QWidget()
        self.row_dossier.setLayout(r)
        r.setContentsMargins(0, 0, 0, 0)
        f1.addRow(tr("Dossier"), self.row_dossier)
        self.f1 = f1
        gl.addWidget(g1)

        g2 = QGroupBox(tr("Dimensions"))
        f2 = QFormLayout(g2)
        tm = cfg.get("taille_mm") or base["taille_mm"]
        self.sp_w, self.sp_h = _spin(tm[0], 10, 500), _spin(tm[1], 10, 500)
        r = QHBoxLayout()
        r.addWidget(self.sp_w)
        r.addWidget(QLabel("×"))
        r.addWidget(self.sp_h)
        f2.addRow(tr("Carte coupée"), r)
        self.sp_fond = _spin(cfg.get("fond_perdu_mm", base["fond_perdu_mm"]), 0, 20)
        f2.addRow(tr("Fond perdu"), self.sp_fond)
        self._section_bord(f2, cfg, base)
        self.chk_vrond = QCheckBox(tr("Arrondir les angles du visuel"))
        self.chk_vrond.setChecked(cfg.get("visuel_arrondi", base["visuel_rayon_mm"] > 0))
        self.chk_vrond.setToolTip(tr("Les angles de la carte elle-même sont arrondis avant le bord blanc : le blanc apparaît derrière."))
        self.sp_vrayon = _spin(cfg.get("visuel_rayon_mm", base["visuel_rayon_mm"] or 2.5), 0.5, 10)
        r = QHBoxLayout()
        r.addWidget(self.chk_vrond, 1)
        r.addWidget(self.sp_vrayon)
        f2.addRow("", r)
        self.cb_coins = QComboBox()
        self.cb_coins.addItem(tr("Simple (angle droit)"), "simple")
        self.cb_coins.addItem(tr("Arrondi (arc guide)"), "arrondi")
        self.cb_coins.setCurrentIndex(max(0, self.cb_coins.findData(cfg.get("coins", base["coins"]))))
        self.sp_rayon = _spin(cfg.get("rayon_coin_mm", base["rayon_coin_mm"]), 0.5, 10)
        r = QHBoxLayout()
        r.addWidget(self.cb_coins, 1)
        r.addWidget(self.sp_rayon)
        f2.addRow(tr("Coins"), r)
        f2.addRow(tr("Résolution"), self._champ_dpi(cfg.get("dpi", base["dpi"])))
        r = QHBoxLayout()
        self.cb_coul = QComboBox()
        self.cb_coul.addItem(tr("Automatique (bords haut et bas)"), "uni")
        self.cb_coul.addItem(tr("Couleur imposée"), "couleur")
        self.cb_coul.setCurrentIndex(max(0, self.cb_coul.findData(cfg.get("mode_fond", "uni"))))
        self.btn_coul = QPushButton("  ")
        self.btn_coul.setFixedWidth(50)
        self.btn_coul.clicked.connect(self._choisir_couleur)
        r.addWidget(self.cb_coul, 1)
        r.addWidget(self.btn_coul)
        f2.addRow(tr("Couleur du fond perdu"), r)
        self.lbl_defo = QLabel("")
        self.lbl_defo.setWordWrap(True)
        self.lbl_defo.setStyleSheet("color:#f0a25a;")
        f2.addRow(self.lbl_defo)
        gl.addWidget(g2)

        self.g3 = QGroupBox(tr("Feuille"))
        f3 = self.f3 = QFormLayout(self.g3)
        self.cb_page = QComboBox()
        for nom, (w, h) in mp.FORMATS_PAGE.items():
            self.cb_page.addItem(tr("{nom} ({w} × {h} mm)", nom=tr(nom), w=f"{w:g}", h=f"{h:g}"), nom)
        self.cb_page.addItem(tr("Personnalisé…"), "perso")
        self.cb_page.setCurrentIndex(max(0, self.cb_page.findData(cfg.get("page", "A4"))))
        f3.addRow(tr("Papier"), self.cb_page)
        pm = cfg.get("page_mm") or [210, 297]
        self.sp_pw, self.sp_ph = _spin(pm[0], 30, 2000), _spin(pm[1], 30, 2000)
        self.row_perso = QWidget()
        r = QHBoxLayout(self.row_perso)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(self.sp_pw)
        r.addWidget(QLabel("×"))
        r.addWidget(self.sp_ph)
        f3.addRow("", self.row_perso)
        self.sp_marge = _spin(cfg.get("marge_mm", 5), 0, 50)
        self.sp_marge.setToolTip(tr("Marge que l'imprimante ne peut pas imprimer, sur chaque bord de la feuille."))
        f3.addRow(tr("Marge de l'imprimante"), self.sp_marge)
        self.cb_orient = QComboBox()
        for k, t in (("auto", tr("Automatique (le plus de cartes)")), ("portrait", tr("Portrait")), ("paysage", tr("Paysage"))):
            self.cb_orient.addItem(t, k)
        self.cb_orient.setCurrentIndex(max(0, self.cb_orient.findData(cfg.get("orientation", "auto"))))
        f3.addRow(tr("Orientation"), self.cb_orient)
        self.cb_bord = QComboBox()
        self.cb_bord.addItem(tr("Par le bord court"), "court")
        self.cb_bord.addItem(tr("Par le bord long"), "long")
        self.cb_bord.setCurrentIndex(max(0, self.cb_bord.findData(cfg.get("retournement", "court"))))
        self.cb_bord.setToolTip(tr("Comment vous retournez la feuille pour imprimer le verso : le verso est placé en miroir en conséquence."))
        f3.addRow(tr("Retourner la feuille"), self.cb_bord)
        self.cb_pli = QComboBox()
        self.cb_pli.addItem(tr("Pli horizontal : verso au-dessus, tourné de 180°"), "horizontal")
        self.cb_pli.addItem(tr("Pli vertical : verso à gauche"), "vertical")
        self.cb_pli.setCurrentIndex(max(0, self.cb_pli.findData(cfg.get("pli", "horizontal"))))
        self.cb_pli.setToolTip(tr("Chaque carte est une paire verso + recto de part et d'autre de la ligne de pli (deux petits traits dans la marge). On plie, on colle, on découpe."))
        f3.addRow(tr("Sens du pli"), self.cb_pli)
        self.sp_ecart = _spin(cfg.get("ecart_pli_mm", 0.0), 0, 5, 1)
        self.sp_ecart.setToolTip(tr("Espace laissé entre le verso et le recto pour compenser l'épaisseur du papier au pli (0 en général)."))
        f3.addRow(tr("Écart au pli"), self.sp_ecart)
        gl.addWidget(self.g3)

        g4 = QGroupBox(tr("Finitions"))
        f4 = self.f4 = QFormLayout(g4)
        self.chk_reperes = QCheckBox(tr("Repères de coupe (noirs ou blancs selon le fond)"))
        self.chk_reperes.setChecked(cfg.get("reperes", self.cb_format.currentData() == "feuille"))
        f4.addRow(self.chk_reperes)
        self._champs_forme_reperes(f4, cfg, base)
        self.cb_rep_faces = QComboBox()
        for k, t in (("verso", tr("Verso seulement")), ("recto", tr("Recto seulement")), ("les_deux", tr("Recto et verso"))):
            self.cb_rep_faces.addItem(t, k)
        self.cb_rep_faces.setCurrentIndex(max(0, self.cb_rep_faces.findData(cfg.get("reperes_faces", base["reperes_faces"]))))
        self.cb_rep_faces.setToolTip(tr("Sur le verso, le recto reste propre et les repères suivent le même alignement. Sans dos, les repères sont posés sur le recto."))
        self.cb_rep_mode.setEnabled(self.chk_reperes.isChecked()); self.cb_rep_faces.setEnabled(self.chk_reperes.isChecked()); self.chk_prolonger.setEnabled(self.chk_reperes.isChecked())
        f4.addRow(tr("Repères sur"), self.cb_rep_faces)
        self.chk_calage = QCheckBox(tr("Caler le verso"))
        self.chk_calage.setChecked(cfg.get("calage", False))
        f4.addRow(self.chk_calage)
        self.sp_cx, self.sp_cy = _spin(cfg.get("calage_mm", [0, 0])[0], -10, 10, 2), _spin(cfg.get("calage_mm", [0, 0])[1], -10, 10, 2)
        self.row_calage = QWidget()
        r = QHBoxLayout(self.row_calage)
        r.setContentsMargins(0, 0, 0, 0)
        r.addWidget(QLabel("X"))
        r.addWidget(self.sp_cx)
        r.addWidget(QLabel("Y"))
        r.addWidget(self.sp_cy)
        f4.addRow(self.row_calage)
        gl.addWidget(g4)
        gl.addStretch(1)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(gauche)
        zone.setMinimumWidth(380)
        cut.addWidget(zone)

        # ---------------------------------------------------------------- aperçu et tableau (colonne de droite)
        droite = QWidget()
        dl = QVBoxLayout(droite)
        self.lbl_resume = QLabel("")
        self.lbl_resume.setWordWrap(True)
        dl.addWidget(self.lbl_resume)
        nav = QHBoxLayout()
        self.b_prec, self.b_suiv = QPushButton("◀"), QPushButton("▶")
        self.b_prec.clicked.connect(lambda: self._aller(-1))
        self.b_suiv.clicked.connect(lambda: self._aller(1))
        self.lbl_page = QLabel("")
        nav.addWidget(self.b_prec)
        nav.addWidget(self.lbl_page, 1, Qt.AlignCenter)
        nav.addWidget(self.b_suiv)
        dl.addLayout(nav)
        self.apercu = QLabel("")
        self.apercu.setAlignment(Qt.AlignCenter)
        self.apercu.setMinimumHeight(260)
        self.apercu.setStyleSheet("background:#555;")
        dl.addWidget(self.apercu, 3)
        self.lbl_appar = QLabel("")
        self.lbl_appar.setWordWrap(True)
        self.lbl_appar.setStyleSheet("color:#f0a25a;")
        dl.addWidget(self.lbl_appar)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([tr("Recto"), tr("Carte"), tr("Dos"), tr("Inclure"), tr("Quantité")])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(64)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setColumnWidth(0, 52)
        dl.addWidget(self.table, 2)
        bb = QDialogButtonBox()
        self.btn_export = bb.addButton(tr("Exporter en PDF…"), QDialogButtonBox.AcceptRole)
        bb.addButton(tr("Fermer"), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.exporter)
        bb.rejected.connect(self.reject)
        dl.addWidget(bb)
        cut.addWidget(droite)
        cut.setStretchFactor(1, 1)

        self._temporisateur = QTimer(self)
        self._temporisateur.setSingleShot(True)
        self._temporisateur.setInterval(250)
        self._temporisateur.timeout.connect(self._rafraichir_apercu)
        self.cb_format.activated.connect(lambda *_: self.chk_reperes.setChecked(self.cb_format.currentData() in ("feuille", "plie")))
        for w in (self.cb_pli, self.cb_format, self.cb_page, self.cb_orient, self.cb_bord, self.cb_coul, self.cb_dpi, self.cb_coins, self.cb_rep_mode, self.cb_rep_faces, self.cb_bord_mode):
            w.currentIndexChanged.connect(self._reglage)
        for w in (self.sp_w, self.sp_h, self.sp_fond, self.sp_bord, self.sp_rayon, self.sp_vrayon, *self.sp_cotes, *self.sp_hv, self.sp_dpi, self.sp_pw, self.sp_ph, self.sp_marge, self.sp_cx, self.sp_cy, self.sp_ecart):
            w.valueChanged.connect(self._reglage)
        for w in (self.chk_reperes, self.chk_calage, self.chk_vrond, self.chk_prolonger):
            w.toggled.connect(self._reglage)
        self.cb_recto.currentIndexChanged.connect(lambda *_: self._projet_choisi(self.cb_recto))
        self.cb_src.currentIndexChanged.connect(self._recharger)
        self.cb_dos_projet.currentIndexChanged.connect(lambda *_: self._projet_choisi(self.cb_dos_projet))
        self._recharger()

    # ------------------------------------------------------------------ état
    FICHIER = "__fichier__"

    @staticmethod
    def _index_de(cb: QComboBox, valeur) -> int:
        """Indice de l'entrée portant `valeur` (comparaison Python : findData ne retrouve pas toujours un chemin)."""
        return next((i for i in range(cb.count()) if cb.itemData(i) == valeur), -1)

    def _remplir_projets(self, cb: QComboBox):
        """Projet ouvert en premier (choisi d'office), puis les autres projets, puis les decks déjà lus depuis un fichier, puis « un fichier… »."""
        cb.blockSignals(True)
        cb.clear()
        ouvert = self.ws.project
        if ouvert is not None:
            cb.addItem(tr("{n} (projet ouvert)", n=self.ws.deck().get("nom") or ouvert.name), None)
        for slug, nom in self.ws.projects():
            if ouvert is None or (ouvert.parent.name, ouvert.name) != ("PROJETS", slug):
                cb.addItem(nom, slug)
        for dossier, nom in self._fichiers.items():
            cb.addItem(tr("{n} (fichier)", n=nom), Path(dossier))
        cb.addItem(tr("Un fichier .yacmdeck…"), self.FICHIER)
        cb.blockSignals(False)

    def _projet_choisi(self, cb: QComboBox):
        if cb.currentData() == self.FICHIER:
            avant = getattr(cb, "_avant", 0)
            chemin, _ = QFileDialog.getOpenFileName(self, tr("Choisir un deck"), str(self.ws.user), tr("Decks YACM (*.yacmdeck)"))
            try:
                if not chemin:
                    raise ValueError("")
                dossier, nom = self.ws.deck_fichier_temporaire(chemin)
            except Exception as e:
                if str(e):
                    afficher_erreur(self, tr("Export impression"), e)
                cb.blockSignals(True)
                cb.setCurrentIndex(min(avant, cb.count() - 1))
                cb.blockSignals(False)
                return
            self._fichiers[str(dossier)] = nom
            for c in (self.cb_recto, self.cb_dos_projet):          # le nouveau deck est proposé dans les deux listes
                cur = c.currentData() if c is not cb else None
                self._remplir_projets(c)
                if c is not cb:
                    c.blockSignals(True)
                    c.setCurrentIndex(max(0, self._index_de(c, cur)))
                    c.blockSignals(False)
            cb.blockSignals(True)
            cb.setCurrentIndex(self._index_de(cb, Path(dossier)))
            cb.blockSignals(False)
        cb._avant = cb.currentIndex()
        self._recharger()

    def _recto_slug(self):
        return self.cb_recto.currentData()

    def _choisir_dossier(self):
        d = QFileDialog.getExistingDirectory(self, tr("Dossier contenant les dos (PNG)"), self.dos_dossier or str(self.ws.user))
        if d:
            self.dos_dossier = d
            self._recharger()

    def _choisir_couleur(self):
        c = QColorDialog.getColor(QColor(self.couleur), self, tr("Couleur du fond perdu"))
        if c.isValid():
            self.couleur = c.name()
            self.cb_coul.setCurrentIndex(self.cb_coul.findData("couleur"))
            self._reglage()

    def _charger_dos(self):
        src = self.cb_src.currentData()
        if src == "projet":
            return di.dos_depuis_projet(self.ws, self.cb_dos_projet.currentData())
        if src == "png":
            return di.dos_depuis_dossier(self.dos_dossier) if self.dos_dossier else []
        return []

    def _recharger(self, *_):
        """Recto ou source de dos modifiés : relit les cartes et les dos, propose l'appariement, refait le tableau."""
        self._sauver_quantites()
        slug = self._recto_slug()
        src_dos = self.cb_src.currentData() == "projet"
        self.pack.set_layers(di.couches_ressources(self.ws, slug, self.cb_dos_projet.currentData() if src_dos else slug))
        self._cartes_cache.clear()
        self._miniatures.clear()
        self.cartes = di.cartes_du_projet(self.ws, slug)
        self.dos = self._charger_dos()
        src = self.cb_src.currentData()
        self.cb_dos_projet.setVisible(src == "projet")
        self.f1.labelForField(self.cb_dos_projet).setVisible(src == "projet")
        self.row_dossier.setVisible(src == "png")
        self.f1.labelForField(self.row_dossier).setVisible(src == "png")
        self.lbl_dossier.setText(self.dos_dossier or tr("(aucun dossier choisi)"))
        quant = di.charger_quantites(self.ws, slug)
        ap = di.apparier(len(self.cartes), len(self.dos), src == "recto")
        self.lbl_appar.setText("" if ap["auto"] else tr("{c} cartes pour {d} dos : choisissez le dos de chaque carte dans le tableau.", c=len(self.cartes), d=len(self.dos)))
        remplir_tableau(self, ap, quant)
        self._quantites_slug = slug
        self._reglage()

    def _bouton_recto(self, form):
        """Bouton rapide sous la source de dos : « Identique au recto » pour toutes les cartes."""
        self.b_tout_recto = QPushButton(tr("Recto identique pour toutes les cartes"))
        self.b_tout_recto.setToolTip(tr("Pour les cartes sans dos propre : le verso reproduit le recto. Se choisit aussi carte par carte dans le tableau."))
        self.b_tout_recto.clicked.connect(self._tout_recto)
        form.addRow(self.b_tout_recto)

    def _tout_recto(self):
        """Bouton rapide : « Identique au recto » pour chaque carte du tableau."""
        for i in range(len(self.cartes)):
            cb = self.table.cellWidget(i, 2)
            cb.blockSignals(True)
            cb.setCurrentIndex(cb.findData(di.RECTO))
            cb.blockSignals(False)
        self._reglage()

    def _titre(self, path: Path) -> str:
        try:
            return self._carte(path).get("_titre") or self.ws.card_title(self._carte(path)) or path.stem
        except Exception:
            return path.stem

    def _carte(self, path: Path) -> dict:
        if path not in self._cartes_cache:
            self._cartes_cache[path] = self.ws.load_card(path)
        return self._cartes_cache[path]

    def _miniature(self, path: Path) -> QPixmap:
        if path not in self._miniatures:
            try:
                img = render_card(self._carte(path), self.pack, scale=0.1)
                self._miniatures[path] = QPixmap.fromImage(img).scaledToHeight(58, Qt.SmoothTransformation)
            except Exception:
                self._miniatures[path] = QPixmap(1, 1)
        return self._miniatures[path]

    def _lignes(self) -> tuple[list[bool], list[int], list]:
        incl = [self.table.cellWidget(i, 3).ck.isChecked() for i in range(len(self.cartes))]
        qte = [self.table.cellWidget(i, 4).value() for i in range(len(self.cartes))]
        dos = [self.table.cellWidget(i, 2).currentData() for i in range(len(self.cartes))]
        return incl, qte, dos

    def _sauver_quantites(self):
        if not hasattr(self, "_quantites_slug") or not self.cartes or not self.table.rowCount():
            return
        slug = self._quantites_slug
        try:
            _, qte, _ = self._lignes()
            di.enregistrer_quantites(self.ws, slug, {p.name: q for p, q in zip(self.cartes, qte) if len(qte) == len(self.cartes)})
        except Exception:                                      # les quantités ne bloquent pas la fermeture
            _log.warning("quantités non enregistrées", exc_info=True)

    # ------------------------------------------------------------------ réglages
    def _valeurs(self) -> dict:
        page = self.cb_page.currentData()
        page_mm = (self.sp_pw.value(), self.sp_ph.value()) if page == "perso" else mp.FORMATS_PAGE[page]
        format_ = self.cb_format.currentData()
        return {"format": format_, "taille_mm": (self.sp_w.value(), self.sp_h.value()), "fond_perdu_mm": self.sp_fond.value(),
                "dpi": self._dpi(), "bord": {"mm": self._bord_mm(), "coins": self.cb_coins.currentData(), "rayon_mm": self.sp_rayon.value(),
                         "visuel_rayon_mm": self.sp_vrayon.value() if self.chk_vrond.isChecked() else 0.0},
                "mode": self.cb_coul.currentData(), "couleur": self.couleur, "page_mm": page_mm,
                "marge_mm": self.sp_marge.value(), "orientation": self.cb_orient.currentData(),
                "calage_mm": (self.sp_cx.value(), self.sp_cy.value()) if self.chk_calage.isChecked() else (0.0, 0.0),
                "reperes": self.chk_reperes.isChecked(), "reperes_mode": self.cb_rep_mode.currentData(), "reperes_faces": self.cb_rep_faces.currentData(),
                "prolonger": self.chk_prolonger.isChecked(),
                "pli": self.cb_pli.currentData(), "ecart_pli_mm": self.sp_ecart.value()}

    def _reglage(self, *_):
        plie = self.cb_format.currentData() == "plie"
        self.g3.setVisible(self.cb_format.currentData() in ("feuille", "plie"))
        for w, visible in ((self.cb_bord, not plie), (self.cb_pli, plie), (self.sp_ecart, plie)):         # réglages propres à l'un ou l'autre format
            self.f3.setRowVisible(w, visible)
        for w in (self.cb_rep_faces, self.chk_calage, self.row_calage):                                    # une seule face imprimée : ni faces de repères ni calage du verso
            self.f4.setRowVisible(w, not plie)
        self.row_perso.setVisible(self.cb_page.currentData() == "perso")
        self.row_calage.setEnabled(self.chk_calage.isChecked())
        self.btn_coul.setStyleSheet(f"background:{self.couleur};")
        self.btn_coul.setEnabled(self.cb_coul.currentData() == "couleur")
        self.sp_rayon.setEnabled(self.cb_coins.currentData() == "arrondi")
        self.cb_rep_mode.setEnabled(self.chk_reperes.isChecked()); self.cb_rep_faces.setEnabled(self.chk_reperes.isChecked()); self.chk_prolonger.setEnabled(self.chk_reperes.isChecked())
        self.f4.setRowVisible(self.chk_prolonger, not plie)
        self.sp_vrayon.setEnabled(self.chk_vrond.isChecked())
        self._maj_bord()
        self._temporisateur.start()

    def _sequence(self):
        incl, qte, dos = self._lignes()
        avec_dos = self.cb_src.currentData() != "sans" and bool(self.dos)
        return [(f"r{k}", di.cle_verso(k, j, avec_dos)) for k, j in
                ((self.cartes.index(c), j) for c, j in di.sequence(self.cartes, dos, qte, incl))]

    def _plan_carte(self, v, dpi):
        return {**imp.plan(self.pack.format, v["taille_mm"], v["fond_perdu_mm"], dpi, v["bord"]["mm"]), "prolonger": v["prolonger"]}

    def _image(self, v, dpi):
        def image(cle):
            if cle.startswith("d"):
                return di.image_dos(self.dos[int(cle[1:])], self.ws, self.pack, v["taille_mm"], v["fond_perdu_mm"], dpi, v["mode"], v["couleur"], v["bord"])[0]
            return imp.rendre_pour_impression(self._carte(self.cartes[int(cle[1:])]), self.pack, v["taille_mm"], v["fond_perdu_mm"], dpi, v["mode"], v["couleur"], v["bord"])[0]
        return image

    def _forme(self, v, dpi):
        """(plan de carte, grille, pages, items, axe) ; pages = None si rien à imprimer ou si la carte ne tient pas."""
        items = self._sequence()
        if not items:
            return None, None, None, items, "vertical"
        pc = self._plan_carte(v, dpi)
        axe = "vertical"
        try:
            if v["format"] == "feuille":
                axe = mp.axe_depuis_bord(mp.grille(v["page_mm"], pc["total_mm"], v["marge_mm"], v["orientation"])["orientation"], self.cb_bord.currentData())
            g, pages = mp.mise_en_forme(items, pc, v["format"], v["page_mm"], v["marge_mm"], v["orientation"], axe, v["pli"], v["ecart_pli_mm"])
        except ValueError as e:
            self.lbl_resume.setText(str(e))
            return None, None, None, items, axe
        return pc, g, pages, items, axe

    def _aller(self, d):
        self._page += d
        self._rafraichir_apercu()

    def _rafraichir_apercu(self):
        v = self._valeurs()
        dpi = APERCU_DPI
        pc, g, pages, items, axe = self._forme(v, dpi)
        if pages is not None:                                    # résolution adaptée à la place disponible (au moins APERCU_DPI)
            cible = self.apercu.size()
            vu = min((cible.width() - 8) / (g["page_mm"][0] / 25.4), (cible.height() - 8) / (g["page_mm"][1] / 25.4))
            dpi = int(max(APERCU_DPI, min(APERCU_DPI_MAX, vu)))
            if dpi != APERCU_DPI:
                pc, g, pages, items, axe = self._forme(v, dpi)
        if pages is None:
            self.apercu.clear()
            self.lbl_page.setText("")
            self.b_prec.setEnabled(False)
            self.b_suiv.setEnabled(False)
            self.btn_export.setEnabled(False)
            if not items:
                self.lbl_resume.setText(tr("Aucune carte à imprimer."))
            return
        self.btn_export.setEnabled(True)
        n = len(items)
        tot = pc["total_mm"]
        if v["format"] in ("feuille", "plie"):
            self.lbl_resume.setText(tr("{n} carte(s), {p} page(s) — {o}, {k} carte(s) par feuille, carte avec fond perdu {w:g} × {h:g} mm",
                                       n=n, p=len(pages), o=tr("paysage") if g["orientation"] == "paysage" else tr("portrait"), k=g["nombre"], w=tot[0], h=tot[1]))
        else:
            self.lbl_resume.setText(tr("{n} carte(s), {p} page(s) de {w:g} × {h:g} mm (fond perdu compris)", n=n, p=len(pages), w=tot[0], h=tot[1]))
        self._page = max(0, min(self._page, len(pages) - 1))
        pg = pages[self._page]
        self.lbl_page.setText(tr("Page {i} / {n} — {c}", i=self._page + 1, n=len(pages), c=tr("rectos") if pg["cote"] == "recto" else tr("à plier") if pg["cote"] == "plie" else tr("versos")))
        self.b_prec.setEnabled(self._page > 0)
        self.b_suiv.setEnabled(self._page < len(pages) - 1)
        try:
            img = mp.apercu_page(pg, g, pc, mp.Cache(self._image(v, dpi)), v["reperes"], v["calage_mm"], v["reperes_mode"], mp.faces_effectives(v["reperes_faces"], pages))
        except Exception as e:                                   # dos manquant ou illisible
            self.apercu.setText(str(e))
            return
        cible = self.apercu.size()
        self.apercu.setPixmap(QPixmap.fromImage(img).scaled(max(50, cible.width() - 8), max(50, cible.height() - 8), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._temporisateur.start()

    # ------------------------------------------------------------------ export
    def _memoriser(self):
        v = self._valeurs()
        self.ws.set_config("impression", {
            "format": v["format"], "source_dos": self.cb_src.currentData(), "dos_projet": self.cb_dos_projet.currentData() if isinstance(self.cb_dos_projet.currentData(), str) and self.cb_dos_projet.currentData() != self.FICHIER else None, "dossier_png": self.dos_dossier,
            "taille_mm": list(v["taille_mm"]), "fond_perdu_mm": v["fond_perdu_mm"], **self._bord_memo(),
            "visuel_arrondi": self.chk_vrond.isChecked(), "visuel_rayon_mm": self.sp_vrayon.value(), "coins": v["bord"]["coins"], "rayon_coin_mm": v["bord"]["rayon_mm"], "dpi": v["dpi"], "mode_fond": v["mode"], "couleur": self.couleur,
            "page": self.cb_page.currentData(), "page_mm": [self.sp_pw.value(), self.sp_ph.value()], "marge_mm": v["marge_mm"],
            "orientation": v["orientation"], "retournement": self.cb_bord.currentData(), "reperes": v["reperes"], "reperes_mode": v["reperes_mode"], "reperes_faces": v["reperes_faces"], "reperes_prolonger": v["prolonger"], "calage": self.chk_calage.isChecked(), "pli": v["pli"], "ecart_pli_mm": v["ecart_pli_mm"],
            "calage_mm": [self.sp_cx.value(), self.sp_cy.value()]})

    def exporter(self):
        v = self._valeurs()
        pc, g, pages, items, axe = self._forme(v, v["dpi"])
        if pages is None:
            return
        nom = (self.cb_recto.currentText() or "impression") + ({"feuille": " — feuilles", "plie": " — feuilles à plier"}.get(v["format"], " — imprimeur"))
        chemin, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le PDF"), str(Path(self.ws.user) / f"{nom}.pdf"), "PDF (*.pdf)")
        if not chemin:
            return
        if not chemin.lower().endswith(".pdf"):
            chemin += ".pdf"
        self._memoriser()
        prog = QProgressDialog(tr("Écriture du PDF…"), tr("Annuler"), 0, len(pages), self)
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(0)
        prog.setCancelButton(None)
        try:
            r = mp.ecrire_pdf(chemin, items, self._image(v, v["dpi"]), pc, v["format"], v["page_mm"], v["marge_mm"], v["orientation"], axe, v["calage_mm"],
                              v["reperes"], progres=lambda n, t: (prog.setValue(n), prog.repaint()),
                              mode_reperes=v["reperes_mode"], faces_reperes=v["reperes_faces"], pli=v["pli"], ecart_pli_mm=v["ecart_pli_mm"])
        except Exception as e:
            prog.close()
            QMessageBox.warning(self, tr("Export impression"), tr("Le PDF n'a pas pu être écrit : {e}", e=str(e)))
            return
        prog.close()
        self.chemin_ecrit = chemin
        QMessageBox.information(self, tr("Export impression"), tr("{p} page(s) écrite(s) dans {f}", p=r["pages"], f=chemin))

    def done(self, code):
        self._sauver_quantites()
        try:
            self._memoriser()
        except Exception:                                      # la fermeture ne doit jamais échouer
            _log.warning("réglages d'impression non mémorisés", exc_info=True)
        try:
            self.ws.apply_layers()
        except Exception:
            _log.warning("ressources du projet non rétablies", exc_info=True)
        for dossier in self._fichiers:
            shutil.rmtree(dossier, ignore_errors=True)
        super().done(code)
