"""Alignement des éléments sélectionnés (un seul, ou plusieurs avec Maj + clic) sur la carte, sur un autre élément ou sur la sélection ; répartition à intervalles égaux (onglet Calques)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QGridLayout, QInputDialog, QLabel, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget
from yacm_engine import alignement
from yacm_engine.i18n import tr
from ..widgets import _row

PICTOS = (("gauche", "⇤"), ("centre", "↔"), ("droite", "⇥"), ("haut", "⤒"), ("milieu", "↕"), ("bas", "⤓"))
HAUTEUR_BOUTON = 46                                                      # pictogramme sur une ligne, nom court dessous


class AlignementMixin:
    """Six boutons d'alignement et le choix de la référence (la carte, un autre élément ou la sélection), deux boutons de répartition."""

    def select(self, key, rebuild_layers=True):
        if getattr(self.preview, "multi", None):
            self.preview.multi = []                       # choisir un élément seul (liste des calques, clic) remet la sélection à un élément
        super().select(key, rebuild_layers)

    def _layer_clicked(self, cur, prev):
        """Ctrl + clic dans la liste des calques : ajoute l'élément à la sélection (ou l'en retire) ; l'élément principal reste le même."""
        if cur is not None and self.sel and QApplication.keyboardModifiers() & Qt.ControlModifier and cur.data(Qt.UserRole) != self.sel:
            self.preview.basculer_multi(cur.data(Qt.UserRole))
            self.layers.blockSignals(True)
            self.layers.setCurrentRow(next((i for i in range(self.layers.count()) if self.layers.item(i).data(Qt.UserRole) == self.sel), -1))
            self.layers.blockSignals(False)
            return
        super()._layer_clicked(cur, prev)

    def _multi_change(self, _cles=None) -> None:
        self.refresh_props()                              # titre du panneau et boutons d'alignement
        self._marquer_multi()

    def refresh_layers(self):
        super().refresh_layers()
        self._marquer_multi()

    def _marquer_multi(self) -> None:
        """Tous les éléments de la sélection multiple (l'élément principal compris) sont repérés par « ◆ » dans la liste des calques, comme ils sont
        encadrés sur l'aperçu (la feuille de style du thème impose couleur et fond des lignes : seul le texte peut les distinguer)."""
        cles = self._cles_selection()
        multi = set(cles) if len(cles) > 1 else set()
        for i in range(self.layers.count()):
            it = self.layers.item(i)
            base = it.data(Qt.UserRole + 1)
            if base is None:
                base = it.text()
                it.setData(Qt.UserRole + 1, base)
            it.setText("◆ " + base.lstrip() if it.data(Qt.UserRole) in multi else base)

    def _menu_calques(self, pos) -> None:
        """Clic droit sur un objet libre de la liste : renommer."""
        it = self.layers.itemAt(pos)
        cle = it.data(Qt.UserRole) if it is not None else ""
        if not str(cle).startswith("obj:"):
            return
        menu = QMenu(self.layers)
        act = menu.addAction(tr("Renommer…"))
        if menu.exec(self.layers.viewport().mapToGlobal(pos)) is act:
            self._renommer_objet(str(cle)[4:])

    def _renommer_objet(self, oid: str) -> None:
        o = self.obj(oid)
        if o is None:
            return
        nom, ok = QInputDialog.getText(self, tr("Renommer l'élément"), tr("Nom affiché dans la liste des calques :"), text=o.get("nom") or o["id"])
        nom = nom.strip()
        if ok and nom and nom != o.get("nom"):
            o["nom"], o["nom_perso"] = nom, True
            self.commit()
            self.refresh_layers()
            self.refresh_props()

    def _cles_selection(self) -> list[str]:
        """L'élément principal puis ceux ajoutés à la sélection, limités à ceux qui ont une position."""
        autres = [k for k in (getattr(self.preview, "multi", None) or []) if k != self.sel]
        return [k for k in ([self.sel] if self.sel else []) + autres if self.geom_of(k) is not None]

    def _build_alignement(self, section) -> None:
        self.grp_align = QWidget()
        v = QVBoxLayout(self.grp_align)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.cb_align_ref = QComboBox()
        self.cb_align_ref.setToolTip(tr("Ce sur quoi les éléments sélectionnés s'alignent : la carte, un autre élément de la liste, ou (à plusieurs) la sélection elle-même. Maj + clic sur l'aperçu ou Ctrl + clic dans la liste ajoute un élément à la sélection."))
        v.addWidget(_row(tr("Aligner sur"), self.cb_align_ref))
        grille = QGridLayout()
        grille.setSpacing(4)
        self.b_align = {}
        aides = (tr("Aligner à gauche"), tr("Centrer horizontalement"), tr("Aligner à droite"),
                 tr("Aligner en haut"), tr("Centrer verticalement"), tr("Aligner en bas"))
        noms = (tr("Gauche"), tr("Centre"), tr("Droite"), tr("Haut"), tr("Milieu"), tr("Bas"))
        for i, ((mode, pictogramme), aide, nom) in enumerate(zip(PICTOS, aides, noms)):
            b = QPushButton(f"{pictogramme}\n{nom}")
            b.setMinimumHeight(HAUTEUR_BOUTON)
            b.setToolTip(aide)
            b.clicked.connect(lambda _=False, m=mode: self._aligner(m))
            self.b_align[mode] = b
            grille.addWidget(b, i // 3, i % 3)
        v.addLayout(grille)
        rep_ = QGridLayout()
        rep_.setSpacing(4)
        self.b_repartir = {}
        for i, (axe, pictogramme, aide) in enumerate((("horizontal", "⇹", tr("Répartir horizontalement : même vide entre les éléments (3 éléments au moins).")),
                                                      ("vertical", "⇳", tr("Répartir verticalement : même vide entre les éléments (3 éléments au moins).")))):
            b = QPushButton(pictogramme + " " + (tr("Répartir en largeur") if axe == "horizontal" else tr("Répartir en hauteur")))
            b.setToolTip(aide)
            b.clicked.connect(lambda _=False, a=axe: self._repartir(a))
            self.b_repartir[axe] = b
            rep_.addWidget(b, 0, i)
        v.addLayout(rep_)
        self.lbl_align_info = QLabel("")
        self.lbl_align_info.setObjectName("muted")
        self.lbl_align_info.setWordWrap(True)
        v.addWidget(self.lbl_align_info)
        section.add(self.grp_align)
        self.layers.setContextMenuPolicy(Qt.CustomContextMenu)
        self.layers.customContextMenuRequested.connect(self._menu_calques)
        self._bouton_aligner_barre()

    def _bouton_aligner_barre(self) -> None:
        """Second accès à l'alignement, dans la barre au-dessus de l'aperçu : mêmes actions, même référence que l'onglet Calques."""
        b = QToolButton()
        b.setText(tr("Aligner") + " ▾")
        b.setPopupMode(QToolButton.InstantPopup)
        b.setToolTip(tr("Aligne l'élément sélectionné (ou la sélection) : mêmes actions que dans l'onglet Calques."))
        self.menu_aligner = QMenu(b)
        self.menu_aligner.aboutToShow.connect(self._remplir_menu_aligner)
        b.setMenu(self.menu_aligner)
        self.barre_aide.layout().addWidget(b)
        self.b_aligner_barre = b

    def _remplir_menu_aligner(self) -> None:
        m = self.menu_aligner
        m.clear()
        m.addAction(tr("Sur : {ref}", ref=self.cb_align_ref.currentText())).setEnabled(False)
        for mode, picto in PICTOS:
            act = m.addAction(f"{picto}  {self.b_align[mode].text().split(chr(10))[-1]}")
            act.setEnabled(self.b_align[mode].isEnabled())
            act.triggered.connect(lambda _=False, md=mode: self._aligner(md))
        m.addSeparator()
        for axe, b in self.b_repartir.items():
            act = m.addAction(b.text())
            act.setEnabled(b.isEnabled())
            act.triggered.connect(lambda _=False, ax=axe: self._repartir(ax))

    def refresh_props(self):
        super().refresh_props()
        self._maj_alignement()

    # ------------------------------------------------------------------ état des boutons
    def _refs_alignement(self) -> list[tuple[str, str]]:
        """(clé, nom) des éléments qui peuvent servir de référence : tous ceux qui ont une position, sauf ceux de la sélection."""
        out = []
        choisis = set(self._cles_selection())
        for k in reversed(self._layer_tokens()):
            if k not in choisis and self.geom_of(k) is not None:
                o = self.obj(k[4:]) if k.startswith("obj:") else None
                out.append((k, (o.get("nom") or o["id"]) if o else self._layer_name(k)))
        return out

    def _maj_alignement(self) -> None:
        cb = self.cb_align_ref
        multi = len(self._cles_selection()) > 1
        refs = [("", tr("La carte"))] + ([("@sel", tr("La sélection"))] if multi else []) + [(k, nom) for k, nom in self._refs_alignement()]
        if [(cb.itemData(i), cb.itemText(i)) for i in range(cb.count())] != refs:          # liste inchangée : on n'y touche pas (menu ouvert, choix en cours)
            actuel = cb.currentData()
            cb.blockSignals(True)
            cb.clear()
            for k, nom in refs:
                cb.addItem(nom, k)
            cb.setCurrentIndex(max(0, cb.findData(actuel)))
            cb.blockSignals(False)
        cles = self._cles_selection()
        libres = [k for k in cles if not self.is_locked(k)]
        actif = bool(libres)
        for b in self.b_align.values():
            b.setEnabled(actif)
        for b in self.b_repartir.values():
            b.setEnabled(len(cles) >= 3 and len(libres) == len(cles))
        info = self._texte_selection(cles, libres)
        self.lbl_align_info.setText(info)
        self.lbl_align_info.setVisible(bool(info))

    def _texte_selection(self, cles, libres) -> str:
        """Titre du panneau (sélection multiple : on dit à qui s'appliquent les champs de position) et message sous les boutons d'alignement."""
        if len(cles) > 1:
            principal = self.sel_obj()
            nom = (principal.get("nom") or principal["id"]) if principal else self._layer_name(self.sel)
            self.lbl_sel.setText(tr("<b>{n} éléments sélectionnés</b>", n=len(cles)) + "<br>" + tr("Position et taille ci-dessous : « {nom} » (le premier choisi).", nom=nom))
            return "" if len(libres) == len(cles) else tr("Les éléments verrouillés ne bougent pas.")
        if libres:
            return ""
        return tr("Élément verrouillé : déverrouillez-le pour l'aligner.") if cles else tr("Sélectionnez un élément qui a une position.")

    # ------------------------------------------------------------------ action
    def _boite_de(self, key):
        g = self.geom_of(key)
        return alignement.boite(*g) if g else None

    def _boite_reference(self, cles):
        """Boîte sur laquelle on aligne : la carte, la sélection entière (« @sel ») ou un autre élément."""
        ref = self.cb_align_ref.currentData() or ""
        if ref == "@sel":
            return alignement.union([self._boite_de(k) for k in cles])
        if ref:
            return self._boite_de(ref)
        return (0.0, 0.0, *map(float, self.data.format_of(self.card.get("type"))))

    def _appliquer_decalages(self, decalages: dict) -> None:
        """Déplace chaque élément de (dx, dy) en une seule étape d'historique ; les éléments liés ne suivent pas quand plusieurs éléments sont choisis."""
        if not any(abs(dx) >= 0.05 or abs(dy) >= 0.05 for dx, dy in decalages.values()):
            return
        multi = len(decalages) > 1
        self._liaison_seule = multi
        try:
            for k, (dx, dy) in decalages.items():
                if abs(dx) >= 0.05 or abs(dy) >= 0.05:
                    self._deplacer_de(k, dx, dy)
        finally:
            self._liaison_seule = False
        self.commit()                                     # une étape d'historique par clic (pas de fusion de gestes)
        self.refresh_props()

    def _aligner(self, mode: str) -> None:
        cles = self._cles_selection()
        libres = [k for k in cles if not self.is_locked(k)]
        cible = self._boite_reference(cles) if cles else None
        if not libres or cible is None:
            return
        self._appliquer_decalages({k: alignement.decalage(mode, self._boite_de(k), cible) for k in libres})

    def _repartir(self, axe: str) -> None:
        """Même vide entre les éléments choisis (trois au moins, aucun verrouillé) ; le premier et le dernier ne bougent pas."""
        cles = self._cles_selection()
        if len(cles) < 3 or any(self.is_locked(k) for k in cles):
            return
        self._appliquer_decalages(dict(zip(cles, alignement.repartir([self._boite_de(k) for k in cles], axe))))

    def _deplacer_de(self, key: str, dx: float, dy: float) -> None:
        """Déplace un élément sans toucher à sa taille ni à son angle (l'échelle d'une image n'est pas recalculée)."""
        o = self.obj(key[4:]) if key.startswith("obj:") else None
        if o is not None:
            avant = self.geom_of(key)
            o["x"], o["y"] = round(o["x"] + dx, 1), round(o["y"] + dy, 1)
            self._propager(key, avant, (avant[0] + dx, avant[1] + dy, *avant[2:]))                          # les éléments liés suivent
            return
        cx, cy, w, h, rot = self.geom_of(key)
        self.set_geom(key, cx + dx, cy + dy, w, h, rot)
