"""Éditeur du conteneur de blocs : un cadre par bloc (actif, monter, descendre, dupliquer, supprimer) avec les champs de son modèle, et l'ajout d'un bloc.
Les symboles viennent d'une collection du pack ; `carte` dans la définition d'un champ ajoute le choix « comme sur la carte » (valeur lue via `contexte`)."""
from copy import deepcopy

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QToolButton, QVBoxLayout, QWidget

from yacm_app.interface import FW
from yacm_app.widgets import RichEdit
from yacm_engine.i18n import N_, tr
from yacm_engine.noeuds.conteneur_blocs import lib

COTE = 22
BOUTONS = (("↑", "up", N_("Monter")), ("↓", "down", N_("Descendre")), ("⧉", "copy", N_("Dupliquer ce bloc")), ("✕", "del", N_("Supprimer ce bloc")))


class Blocs(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.modeles = ctx.params.get("modeles") or {}
        self.blocs: list[dict] = []
        self.cadres: dict[str, QFrame] = {}
        self.widget = QWidget()
        v = QVBoxLayout(self.widget)
        v.setContentsMargins(0, 0, 0, 0)
        titre = QLabel(ctx.libelle())
        titre.setObjectName("fieldLabel")
        v.addWidget(titre)
        self.vide = QLabel(tr("Aucun bloc : « Ajouter un bloc » en crée un."))
        self.vide.setObjectName("muted")
        v.addWidget(self.vide)
        self.liste = QVBoxLayout()
        v.addLayout(self.liste)
        self.choix = QComboBox()
        for mid, m in self.modeles.items():
            self.choix.addItem(m.get("nom", mid), mid)
        ajout = QPushButton(tr("Ajouter un bloc"))
        ajout.clicked.connect(lambda: self._operer("add", None, self.choix.currentData()))
        bas = QHBoxLayout()
        self.choix.setVisible(len(self.modeles) > 1)                              # un seul modèle : rien à choisir
        bas.addWidget(self.choix, 1)
        bas.addWidget(ajout)
        v.addLayout(bas)

    # -- carte <-> widget
    def load(self, card):
        valeur = self.get(card, []) or []
        self.blocs = deepcopy([b for b in valeur if isinstance(b, dict) and b.get("id")])             # un bloc d'un modèle retiré reste dans la carte (masqué, rien n'est perdu)
        self._remplir()

    def apply(self, card):
        self.put(card, deepcopy(self.blocs))

    # -- structure (une étape d'historique par opération)
    def _operer(self, action, bloc_id, modele=None):
        self.blocs = lib.operer(self.blocs, action, bloc_id, self.modeles, modele)
        self._remplir()
        self.ctx.edited(self, None)

    def _modifier(self, bloc_id, champ_id, valeur):
        bloc = next((b for b in self.blocs if b["id"] == bloc_id), None)
        if bloc is not None:
            bloc.setdefault("valeurs", {})[champ_id] = valeur
        self.ctx.edited(self, f"bloc:{bloc_id}:{champ_id}")                       # une frappe continue = une étape

    # -- affichage
    def _remplir(self):
        while self.liste.count():
            w = self.liste.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.cadres = {b["id"]: self._cadre(b) for b in self.blocs if b.get("modele") in self.modeles}
        for cadre in self.cadres.values():
            self.liste.addWidget(cadre)
        self.vide.setVisible(not self.cadres)

    def _cadre(self, b) -> QFrame:
        modele = self.modeles[b["modele"]]
        cadre = QFrame()
        cadre.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(cadre)
        v.setContentsMargins(6, 4, 6, 4)
        v.addLayout(self._entete(b, modele))
        for ligne in modele.get("lignes", []):
            h = QHBoxLayout()
            for champ in ligne.get("champs", []):
                w = self._champ(b, champ)
                if w is not None:
                    h.addWidget(w, 1 if champ.get("souple") or champ["type"] == "texte_riche" else 0)
            v.addLayout(h)
        return cadre

    def _entete(self, b, modele) -> QHBoxLayout:
        h = QHBoxLayout()
        actif = QCheckBox(modele.get("nom", ""))
        actif.setChecked(b.get("actif", True))
        actif.setToolTip(tr("Décochez pour ne pas afficher ce bloc sur la carte"))
        actif.toggled.connect(lambda _=False: self._operer("toggle", b["id"]))
        h.addWidget(actif, 1)
        for texte, action, aide in BOUTONS:
            bouton = QToolButton()
            bouton.setText(texte)
            bouton.setToolTip(tr(aide))
            bouton.clicked.connect(lambda _=False, a=action: self._operer(a, b["id"]))
            h.addWidget(bouton)
        return h

    def _champ(self, b, champ) -> QWidget | None:
        t = champ["type"]
        if t == "separateur" or not champ.get("id"):
            return None
        valeur = (b.get("valeurs") or {}).get(champ["id"], "")
        if t == "symboles":
            return self._symboles(b, champ, valeur or [])
        if t == "texte_riche":                            # avec les boutons Gras / Italique / Souligné de tous les textes riches
            e = RichEdit(False, False, 64)
            e.set_markup(str(valeur))
            e.changed.connect(lambda: self._modifier(b["id"], champ["id"], e.markup()))
            e.edit.setPlaceholderText(champ.get("libelle", ""))
            return e
        e = QLineEdit(str(valeur))
        e.textChanged.connect(lambda txt: self._modifier(b["id"], champ["id"], txt))
        e.setPlaceholderText(champ.get("libelle", ""))
        return e

    # -- symboles
    def _options(self, champ) -> list[dict]:
        return [o for o in (self.ctx.data.pack.token(f"$collections.{champ.get('collection', '')}") or []) if not o.get("libre") and not o.get("masque")]

    def _image_carte(self, nom):
        """Image de la valeur lue sur la carte sous le nom `nom` (lien du `contexte` vers un élément à image au choix), ou None."""
        lien = (self.ctx.params.get("contexte") or {}).get(nom, {}).get("lien")
        return self.ctx.data.val(self.ctx.win.card, f"{lien[0]}.choix", None) if lien else None

    def _icone(self, champ, cle) -> QIcon:
        cle = str(cle)
        if cle.startswith("@carte."):
            cle = str(self._image_carte(cle[len("@carte."):]))
        o = next((o for o in self._options(champ) if str(o["valeur"]) == cle), None)
        img = self.ctx.data.image(o.get("image")) if o and o.get("image") else None
        return QIcon(QPixmap.fromImage(img).scaled(COTE, COTE)) if img is not None and not img.isNull() else QIcon()

    def _symboles(self, b, champ, cles) -> QWidget:
        zone = QWidget()
        h = QHBoxLayout(zone)
        h.setContentsMargins(0, 0, 0, 0)
        for i, cle in enumerate(cles):
            h.addWidget(self._bouton_symbole(b, champ, i, cle))
        h.addWidget(self._bouton_symbole(b, champ, None, None))
        h.addStretch(1)
        return zone

    def _bouton_symbole(self, b, champ, i, cle) -> QToolButton:
        bouton = QToolButton()
        if cle is None:
            bouton.setText("+")
            bouton.setToolTip(tr("Ajouter un symbole"))
        else:
            bouton.setIcon(self._icone(champ, cle))
            bouton.setIconSize(QSize(COTE, COTE))
        bouton.clicked.connect(lambda _=False: self._menu(b, champ, i, bouton))
        return bouton

    def _menu(self, b, champ, i, bouton):
        menu = QMenu(bouton)
        if champ.get("carte"):
            menu.addAction(self._icone(champ, f"@carte.{champ['carte']}"), tr("Comme sur la carte")).setData(f"@carte.{champ['carte']}")
        for o in self._options(champ):
            menu.addAction(self._icone(champ, o["valeur"]), tr(str(o.get("libelle", o["valeur"])))).setData(str(o["valeur"]))
        if i is not None:
            menu.addSeparator()
            menu.addAction(tr("Retirer ce symbole")).setData(None)
        act = menu.exec(bouton.mapToGlobal(bouton.rect().bottomLeft()))
        if act is not None:
            self.changer_symbole(b["id"], champ, i, act.data())

    def changer_symbole(self, bloc_id, champ, i, cle):
        """Ajoute (i = None), remplace ou retire (cle = None) un symbole du champ `champ` du bloc, puis enregistre (une étape d'historique)."""
        bloc = next((b for b in self.blocs if b["id"] == bloc_id), None)
        if bloc is None:
            return
        cles = list(bloc.setdefault("valeurs", {}).get(champ["id"]) or [])
        if i is None:
            cles.append(cle)
        elif cle is None:
            cles.pop(i)
        else:
            cles[i] = cle
        bloc["valeurs"][champ["id"]] = cles
        self._remplir()
        self.ctx.edited(self, None)

    # -- sélection depuis la carte
    def focus_bloc(self, bloc_id):
        for k, cadre in self.cadres.items():
            cadre.setStyleSheet("QFrame { border: 2px solid #3b82f6; }" if k == bloc_id else "")


def creer(nom, ctx):
    return Blocs(ctx)
