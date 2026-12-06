"""Fenêtre « Modèles de blocs » d'un conteneur de blocs (depuis l'engrenage de l'élément) : le créateur décrit les modèles (lignes de champs), leurs propriétés et les réglages du conteneur."""
from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMenu, QPushButton,
                               QSpinBox, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from yacm_engine.i18n import N_, tr
from yacm_engine.types_perso import blocs as bl

from ..widgets_peinture import PeintureButton

TYPES = (("texte", N_("Texte sur une ligne")), ("texte_riche", N_("Texte riche (plusieurs lignes)")), ("symboles", N_("Symboles d'une collection")), ("separateur", N_("Séparateur")))
LIBELLE_TYPE = {k: v for k, v in TYPES}


class BlocsDialog(QDialog):
    """Résultat dans `resultat` : {"modeles": …, "reglages": …} (rien tant que la fenêtre n'est pas acceptée)."""

    def __init__(self, info: dict, parent=None, data=None):
        super().__init__(parent)
        self.data = data
        self.setWindowTitle(tr("Modèles de blocs"))
        self.resize(720, 780)
        self.info = info
        self.modeles: dict = deepcopy(info["modeles"])
        self.resultat: dict = {}
        self._en_cours = False
        lay = QVBoxLayout(self)
        self._barre_modeles(lay)
        self.arbre = QTreeWidget()
        self.arbre.setHeaderHidden(True)
        self.arbre.currentItemChanged.connect(lambda *_: self._afficher_champ())
        lay.addWidget(self.arbre, 1)
        self._barre_champs(lay)
        self._fiche_champ(lay)
        self._reglages(lay)
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        boutons.accepted.connect(self._ok)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)
        self._remplir_modeles()

    # -- construction
    def _barre_modeles(self, lay) -> None:
        h = QHBoxLayout()
        h.addWidget(QLabel(tr("Modèle de bloc :")))
        self.liste = QComboBox()
        self.liste.currentIndexChanged.connect(lambda *_: self._remplir_arbre())
        h.addWidget(self.liste, 1)
        for texte, fn in ((N_("Nouveau"), self._nouveau_modele), (N_("Renommer"), self._renommer_modele), (N_("Dupliquer"), self._dupliquer_modele), (N_("Supprimer"), self._supprimer_modele)):
            b = QPushButton(tr(texte))
            b.clicked.connect(lambda _=False, f=fn: f())
            h.addWidget(b)
        lay.addLayout(h)
        note = QLabel(tr("Un bloc suit un modèle : des lignes, chacune avec ses champs. Retirer un modèle ou un champ masque ce qui a déjà été saisi sur les cartes (les valeurs restent dans les cartes)."))
        note.setWordWrap(True)
        note.setObjectName("muted")
        lay.addWidget(note)

    def _barre_champs(self, lay) -> None:
        h = QHBoxLayout()
        b_ligne = QPushButton(tr("Ajouter une ligne"))
        b_ligne.clicked.connect(self._ajouter_ligne)
        self.b_champ = QPushButton(tr("Ajouter un champ"))
        menu = QMenu(self.b_champ)
        for t, lib in TYPES:
            menu.addAction(tr(lib)).triggered.connect(lambda _=False, t=t: self._ajouter_champ(t))
        self.b_champ.setMenu(menu)
        for w in (b_ligne, self.b_champ):
            h.addWidget(w)
        for texte, d in (("↑", -1), ("↓", 1)):
            b = QPushButton(texte)
            b.setFixedWidth(34)
            b.clicked.connect(lambda _=False, d=d: self._deplacer(d))
            h.addWidget(b)
        b_sup = QPushButton(tr("Retirer"))
        b_sup.clicked.connect(self._retirer)
        h.addWidget(b_sup)
        h.addStretch(1)
        lay.addLayout(h)

    def _fiche_champ(self, lay) -> None:
        self.fiche = QGroupBox(tr("Champ sélectionné"))
        f = QFormLayout(self.fiche)
        self.f_libelle = QLineEdit()
        self.f_souple = QCheckBox(tr("Prend la place restante de la ligne"))
        self.f_droite = QCheckBox(tr("Aligné à droite"))
        self.f_gras = QCheckBox(tr("Gras"))
        self.f_taille = QDoubleSpinBox()
        self.f_taille.setRange(0.5, 3.0)
        self.f_taille.setSingleStep(0.1)
        self._couleur = ""
        self.f_couleur = PeintureButton(self.data, couleur_seule=True)          # le sélecteur des autres éléments ; « × » : la couleur des blocs
        self.f_couleur.changed.connect(self._couleur_choisie)
        aucune = QToolButton()
        aucune.setText("×")
        aucune.setToolTip(tr("Couleur des blocs (pas de couleur propre à ce champ)"))
        aucune.clicked.connect(lambda: self._couleur_choisie({}))
        self.w_couleur = QWidget()
        h = QHBoxLayout(self.w_couleur)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.f_couleur, 1)
        h.addWidget(aucune)
        self.f_police = QComboBox()
        self.f_police.addItem(tr("— police des blocs —"), "")
        for fam in self.info.get("polices", []):
            self.f_police.addItem(fam, fam)
        self.f_collection = QComboBox()
        for cid, nom in self.info["collections"]:
            self.f_collection.addItem(nom, cid)
        self.f_carte = QComboBox()
        self.f_carte.addItem(tr("— aucun —"), "")
        for i, nom in self.info["sources"]:
            self.f_carte.addItem(nom, i)
        self.f_defaut = QCheckBox(tr("Un nouveau bloc commence par cette valeur de la carte"))
        self.lignes_fiche = {"libelle": (QLabel(tr("Libellé (dans l'éditeur) :")), self.f_libelle), "souple": (None, self.f_souple), "droite": (None, self.f_droite), "gras": (None, self.f_gras),
                             "taille": (QLabel(tr("Taille du texte (× la taille commune) :")), self.f_taille), "couleur": (QLabel(tr("Couleur du texte :")), self.w_couleur),
                             "police": (QLabel(tr("Police du texte :")), self.f_police),
                             "collection": (QLabel(tr("Collection des symboles :")), self.f_collection), "carte": (QLabel(tr("Proposer « comme sur la carte » avec :")), self.f_carte), "defaut": (None, self.f_defaut)}
        for lab, w in self.lignes_fiche.values():
            f.addRow(lab, w) if lab else f.addRow(w)
        self.f_libelle.editingFinished.connect(self._lire_champ)
        for w in (self.f_souple, self.f_droite, self.f_gras, self.f_defaut):
            w.toggled.connect(lambda *_: self._lire_champ())
        self.f_taille.editingFinished.connect(self._lire_champ)
        for w in (self.f_collection, self.f_carte, self.f_police):
            w.currentIndexChanged.connect(lambda *_: self._lire_champ())
        lay.addWidget(self.fiche)

    def _reglages(self, lay) -> None:
        g = QGroupBox(tr("Réglages du conteneur"))
        f = QFormLayout(g)
        self.r = {}
        for cle, lib in (("espacement", N_("Espace entre deux blocs (px) :")), ("taille_max", N_("Taille de texte maximale (px) :")), ("taille_min", N_("Taille de texte minimale (px) :"))):
            sp = QSpinBox()
            sp.setRange(bl.REGLAGES[cle][0], bl.REGLAGES[cle][1])
            sp.setValue(int(self.info["reglages"][cle]))
            self.r[cle] = sp
            f.addRow(tr(lib), sp)
        lay.addWidget(g)

    # -- modèles
    def _id(self):
        return self.liste.currentData()

    def _remplir_modeles(self, choisi: str | None = None) -> None:
        self.liste.blockSignals(True)
        self.liste.clear()
        for mid, m in self.modeles.items():
            self.liste.addItem(m["nom"], mid)
        self.liste.setCurrentIndex(max(0, self.liste.findData(choisi)) if choisi else 0)
        self.liste.blockSignals(False)
        self._remplir_arbre()

    def _nom_demande(self, titre: str, defaut: str = "") -> str | None:
        nom, ok = QInputDialog.getText(self, titre, tr("Nom du modèle :"), text=defaut)
        return nom.strip() if ok and nom.strip() else None

    def _nouveau_modele(self) -> None:
        nom = self._nom_demande(tr("Nouveau modèle"))
        if nom:
            mid, m = bl.modele_neuf(nom, self.modeles)
            self.modeles[mid] = m
            self._remplir_modeles(mid)

    def _renommer_modele(self) -> None:
        if self._id() is None:
            return
        nom = self._nom_demande(tr("Renommer le modèle"), self.modeles[self._id()]["nom"])
        if nom:
            self.modeles[self._id()]["nom"] = nom
            self._remplir_modeles(self._id())

    def _dupliquer_modele(self) -> None:
        if self._id() is None:
            return
        mid = bl.identifiant_libre(self.modeles[self._id()]["nom"] + "_copie", set(self.modeles))
        self.modeles[mid] = {**deepcopy(self.modeles[self._id()]), "nom": self.modeles[self._id()]["nom"] + " " + tr("(copie)")}
        self._remplir_modeles(mid)

    def _supprimer_modele(self) -> None:
        if len(self.modeles) > 1 and self._id() is not None:
            del self.modeles[self._id()]
            self._remplir_modeles()

    # -- arbre : lignes (parents) et champs (enfants)
    def _remplir_arbre(self, choisi: tuple | None = None) -> None:
        self.arbre.blockSignals(True)
        self.arbre.clear()
        m = self.modeles.get(self._id()) or {"lignes": []}
        for i, ligne in enumerate(m["lignes"]):
            noeud = QTreeWidgetItem(self.arbre, [tr("Ligne {n}", n=i + 1)])
            noeud.setData(0, Qt.UserRole, (i, None))
            for j, c in enumerate(ligne["champs"]):
                e = QTreeWidgetItem(noeud, [f"{c.get('libelle') or tr(LIBELLE_TYPE.get(c['type'], 'Texte'))}  —  {tr(LIBELLE_TYPE.get(c['type'], 'Texte'))}"])
                e.setData(0, Qt.UserRole, (i, j))
            noeud.setExpanded(True)
        self.arbre.blockSignals(False)
        self._choisir(choisi)

    def _choisir(self, pos: tuple | None) -> None:
        for k in range(self.arbre.topLevelItemCount()):
            ligne = self.arbre.topLevelItem(k)
            for it in [ligne] + [ligne.child(n) for n in range(ligne.childCount())]:
                if pos is not None and it.data(0, Qt.UserRole) == pos:
                    self.arbre.setCurrentItem(it)
                    return
        self.arbre.setCurrentItem(None)
        self._afficher_champ()

    def _position(self) -> tuple | None:
        it = self.arbre.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _lignes(self) -> list:
        return self.modeles[self._id()]["lignes"]

    def _champ(self) -> dict | None:
        pos = self._position()
        return self._lignes()[pos[0]]["champs"][pos[1]] if pos and pos[1] is not None else None

    def _ajouter_ligne(self) -> None:
        if self._id() is not None:
            self._lignes().append({"champs": [bl.champ_neuf("texte", tr("Texte"), self.modeles[self._id()])]})
            self._remplir_arbre((len(self._lignes()) - 1, 0))

    def _ajouter_champ(self, type_champ: str) -> None:
        pos = self._position()
        if self._id() is None or pos is None:
            return
        lib = tr(LIBELLE_TYPE[type_champ])
        champ = bl.champ_neuf(type_champ, lib, self.modeles[self._id()])
        if type_champ == "symboles" and self.info["collections"]:
            champ["collection"] = self.info["collections"][0][0]
        self._lignes()[pos[0]]["champs"].append(champ)
        self._remplir_arbre((pos[0], len(self._lignes()[pos[0]]["champs"]) - 1))

    def _deplacer(self, d: int) -> None:
        pos = self._position()
        if pos is None:
            return
        i, j = pos
        liste, k = (self._lignes(), i) if j is None else (self._lignes()[i]["champs"], j)
        if 0 <= k + d < len(liste):
            liste[k], liste[k + d] = liste[k + d], liste[k]
            self._remplir_arbre((i + d, None) if j is None else (i, j + d))

    def _retirer(self) -> None:
        pos = self._position()
        if pos is None:
            return
        i, j = pos
        if j is None:
            if len(self._lignes()) > 1:
                del self._lignes()[i]
        elif len(self._lignes()[i]["champs"]) > 1:
            del self._lignes()[i]["champs"][j]
        self._remplir_arbre()

    # -- fiche du champ
    def _afficher_champ(self) -> None:
        c = self._champ()
        self.fiche.setEnabled(c is not None)
        self._en_cours = True
        quoi = {"texte": ("libelle", "souple", "droite", "gras", "taille", "couleur", "police"), "texte_riche": ("libelle", "taille", "couleur", "police"), "symboles": ("libelle", "collection", "carte", "defaut"), "separateur": ()}.get(c["type"] if c else "", ())
        for cle, (lab, w) in self.lignes_fiche.items():
            for x in (lab, w):
                if x is not None:
                    x.setVisible(cle in quoi)
        if c:
            self.f_libelle.setText(c.get("libelle", ""))
            self.f_souple.setChecked(bool(c.get("souple")))
            self.f_droite.setChecked(c.get("aligne") == "droite")
            self.f_gras.setChecked(bool(c.get("gras")))
            self.f_taille.setValue(float(c.get("taille", 1.0)))
            self._couleur = c.get("couleur", "")
            self.f_couleur.set_value({"type": "couleur", "couleur": self._couleur or "#151515"})
            self.f_police.setCurrentIndex(max(0, self.f_police.findData(c.get("police", ""))))
            self.f_collection.setCurrentIndex(max(0, self.f_collection.findData(c.get("collection"))))
            self.f_carte.setCurrentIndex(max(0, self.f_carte.findData(c.get("carte", ""))))
            self.f_defaut.setChecked(bool(c.get("defaut")))
            self.f_defaut.setEnabled(bool(c.get("carte")))
        self._en_cours = False

    def _couleur_choisie(self, v: dict) -> None:
        self._couleur = v.get("couleur", "") if v.get("type") == "couleur" else ""
        self.f_couleur.set_value({"type": "couleur", "couleur": self._couleur or "#151515"})
        self._lire_champ()

    def _lire_champ(self) -> None:
        c = self._champ()
        if c is None or self._en_cours:
            return
        for cle, v in (("libelle", self.f_libelle.text().strip()), ("souple", self.f_souple.isChecked()), ("gras", self.f_gras.isChecked()), ("couleur", self._couleur),
                       ("aligne", "droite" if self.f_droite.isChecked() else ""), ("taille", self.f_taille.value() if abs(self.f_taille.value() - 1.0) > 1e-9 else 0), ("carte", self.f_carte.currentData() or ""), ("police", self.f_police.currentData() or "")):
            if v:
                c[cle] = v
            else:
                c.pop(cle, None)
        if c["type"] == "symboles":
            c["collection"] = self.f_collection.currentData()
            carte = c.get("carte")
            if carte and self.f_defaut.isChecked():
                c["defaut"] = [f"@carte.{carte}"]
            else:
                c.pop("defaut", None)
            self.f_defaut.setEnabled(bool(carte))
        pos = self._position()
        self._remplir_arbre(pos)

    # -- validation
    def _ok(self) -> None:
        self.resultat = {"modeles": self.modeles, "reglages": {k: sp.value() for k, sp in self.r.items()}}
        self.accept()
