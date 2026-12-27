"""Sélecteur de peinture (couleur unie ou dégradé) : bouton, menu (liste cherchable de dégradés, couleurs nommées, récentes)."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QColorDialog, QGridLayout, QInputDialog, QLabel, QMenu, QMessageBox, QPushButton, QToolButton, QWidget, QWidgetAction)

from yacm_engine.i18n import dname, tr
from .confirmations import confirmer

from .liste_degrades import ListeDegrades


def swatch_pixmap(peinture: dict | None, w=44, h=22) -> QPixmap:
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    try:
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#5a544c"), 1))
        p.setBrush(_pinceau_echantillon(peinture if isinstance(peinture, dict) else {}, h))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 4, 4)
    finally:
        p.end()                                          # même si la valeur est mal formée : Qt plante si l'image est détruite pendant la peinture
    return pm


def _pinceau_echantillon(peinture: dict, h: int):
    """Couleur ou dégradé vertical de la vignette ; une valeur mal formée donne du noir (jamais d'exception)."""
    if peinture.get("type") == "degrade" and isinstance(peinture.get("stops"), list):
        g = QLinearGradient(0, 0, 0, h)
        for st in peinture["stops"]:
            if isinstance(st, dict) and isinstance(st.get("pos"), (int, float)) and not isinstance(st.get("pos"), bool):
                g.setColorAt(max(0.0, min(1.0, st["pos"])), QColor(str(st.get("couleur", "#000000"))))
        return g
    return QColor(str(peinture.get("couleur", "#000000")))


class PeintureButton(QPushButton):
    """Bouton « couleur / dégradé » : dégradés du pack, les vôtres et ceux du fichier ; couleur unie (couleurs du pack, favoris nommés, récentes) ; éditeur."""

    changed = Signal(dict)

    def __init__(self, data, parent=None, with_text=False, couleur_seule=False):
        super().__init__(parent)
        self.data = data
        self.with_text, self.couleur_seule = with_text, couleur_seule      # « Dégradé du texte » (contours) ; une couleur unie seulement (sans dégradés)
        self.alpha, self.titre = False, ""                                  # couleur unie : avec transparence ; titre de la fenêtre « Couleur unie… »
        self.value: dict = {"type": "couleur", "couleur": "#000000"}
        self.setMinimumWidth(150)
        self.setStyleSheet("text-align:left; padding:4px 8px;")
        self.clicked.connect(self._menu)
        self._refresh()

    def set_value(self, v: dict):
        self.value = v or {"type": "couleur", "couleur": "#000000"}
        self._refresh()

    def _refresh(self):
        self.setIcon(QIcon(swatch_pixmap(self.value)))
        self.setIconSize(QSize(44, 22))
        if self.value.get("type") == "texte":
            self.setIcon(QIcon())
            self.setText("  " + tr("Dégradé du texte"))
            return
        self.setText("  " + (self.value.get("nom", tr("Dégradé")) if self.value.get("type") == "degrade"
                             else self.value.get("nom") or self.value.get("couleur", "").upper()))

    def _emit(self, v):
        self.value = v
        self._refresh()
        self.changed.emit(v)

    def _liste_degrades(self, m) -> None:
        """Les dégradés : un champ de recherche et une liste (favoris, récents, groupes) dans le menu ; le choix ou la demande est lu après la fermeture du menu."""
        if self.couleur_seule:
            return
        liste = ListeDegrades(self.data)
        liste.choisi.connect(lambda did, m=m: m.choisir_degrade(did))
        liste.demande.connect(lambda action, did, m=m: m.demander("degrade", action, did))
        w = QWidgetAction(m)
        w.setDefaultWidget(liste)
        m.addAction(w)

    def _sections_couleurs(self, m) -> None:
        """Couleurs nommées : celles du pack, puis les miennes (« Favoris »), avec leur nom ; clic droit sur une des miennes : Renommer / Supprimer."""
        self.data.couleurs("favorites")                                       # migre d'abord les anciens favoris sans nom
        for origine, titre in (("DATA", tr("Couleurs du pack")), ("USERDATA", tr("Favoris"))):
            liste = [(cid, c) for cid, c in self.data.couleurs_nommees.items() if c.get("_origine") == origine]
            if not liste and origine == "DATA":
                continue
            _titre_de_section(m, titre)
            if not liste:
                vide = m.addAction(tr("Aucun pour l'instant (clic droit sur une couleur récente)"))
                vide.setEnabled(False)
            for cid, c in liste:
                a = m.addAction(QIcon(swatch_pixmap(self.data.peinture_couleur(cid), 44, 18)), dname(c))
                a.setData(("couleur", cid) if origine == "USERDATA" else None)
                a.triggered.connect(lambda _=False, cid=cid: self._choisir_couleur_nommee(cid))

    def _choisir_couleur_nommee(self, cid: str):
        pe = self.data.peinture_couleur(cid)
        if pe:
            self.data.noter_couleur(pe["couleur"])
            self._emit(pe)

    def _sous(self, ancre):
        """Point global sous le bouton (ou sous `ancre`) où s'ouvre le menu."""
        w = ancre or self
        return w.mapToGlobal(w.rect().bottomLeft())

    def _menu(self, ancre=None):
        m = _MenuPeinture(self)
        m.couleur = None
        a_txt = None
        if self.with_text:
            a_txt = m.addAction(tr("Dégradé du texte"))
            a_txt.triggered.connect(lambda: self._emit({"type": "texte"}))
        self._liste_degrades(m)
        m.addSeparator()
        a_col = m.addAction(tr("Couleur unie…"))
        courant = self.data.degrade_de(self.value) if self.value.get("type") == "degrade" else None
        a_edit, a_new = self._actions_degrade(m, courant)
        m.addSeparator()
        self._sections_couleurs(m)
        _titre_de_section(m, tr("Récentes"))
        grille = _GrilleCouleurs(self.data.couleurs("recentes"), self.data.couleurs("favorites"))
        grille.choisie.connect(m.choisir_couleur)
        grille.bascule.connect(lambda c, m=m: self._basculer_depuis_menu(c, m))
        w = QWidgetAction(m)
        w.setDefaultWidget(grille)
        m.addAction(w)
        m.addSeparator()
        a_gerer = m.addAction(tr("Dégradés et couleurs…"))
        r = m.exec(self._sous(ancre))
        if m.demande:                                                       # clic droit sur un dégradé ou sur l'une de mes couleurs
            self._gerer(*m.demande)
        elif m.degrade:
            pe = self.data.peinture_degrade(m.degrade)
            if pe:
                self._choisir_degrade(pe, m.degrade, self.data.degrades[m.degrade].get("_origine", ""))
        elif m.couleur:
            self._emit_couleur(m.couleur)
        elif r is not None and r == a_col:
            self._couleur_unie()
        elif r is not None and r == a_gerer:
            self._bibliotheque()
        elif r is not None and r in (a_edit, a_new):
            self._editer_degrade(r == a_edit, courant)

    def _bibliotheque(self):
        """Ouvre la bibliothèque en mode choix : le dégradé (ou, pour une couleur seule, la couleur nommée) choisi s'applique."""
        from .dialogs import PalettesDialog
        dlg = PalettesDialog(self.data, self, mode="couleur" if self.couleur_seule else "choix")
        if not (dlg.exec() and dlg.choix()):
            return
        did = dlg.choix()
        if self.couleur_seule:
            e = dict(self.data.entrees_palette("couleurs")).get(did)
            if e:
                self._emit_couleur(e["couleur"])
            return
        pe = self.data.peinture_degrade(did)
        if pe:
            self._choisir_degrade(pe, did, self.data.degrades[did].get("_origine", ""))

    def _actions_degrade(self, m, courant):
        """« Modifier ce dégradé… » et « Nouveau dégradé… », grisés (avec la raison) quand le pack les interdit."""
        if self.couleur_seule:
            return None, None
        a_edit = m.addAction(tr("Modifier ce dégradé…")) if self.value.get("type") == "degrade" else None
        if a_edit is not None and not self.data.degrade_modifiable(courant[0] if courant else None):
            a_edit.setText(tr("Modifier ce dégradé… (verrouillé par le pack)"))
            a_edit.setEnabled(False)
        a_new = m.addAction(tr("Nouveau dégradé…"))
        if not self.data.peut_ajouter("degrades"):
            a_new.setText(tr("Nouveau dégradé… (non autorisé par le pack)"))
            a_new.setEnabled(False)
        return a_edit, a_new

    def _couleur_unie(self):
        depart = QColor(self.value.get("couleur", "#000000")) if self.value.get("type") == "couleur" else QColor("#000000")
        c = QColorDialog.getColor(depart, self, self.titre or tr("Couleur unie"), QColorDialog.ShowAlphaChannel if self.alpha else QColorDialog.ColorDialogOptions())
        if c.isValid():
            self._emit_couleur(c.name(QColor.HexArgb) if self.alpha and c.alpha() < 255 else c.name())

    def _editer_degrade(self, modifier: bool, courant):
        """« Modifier ce dégradé… » (copie du dégradé appliqué) ou « Nouveau dégradé… » : ouvre l'éditeur et applique le résultat."""
        from .dialogs import GradientDialog
        vide = {"type": "degrade", "nom": tr("Mon dégradé"), "stops": [{"pos": 0.0, "couleur": "#ffffff"}, {"pos": 1.0, "couleur": "#808080"}]}
        if modifier and self.value.get("type") == "degrade":
            ref = self.value.get("ref")                                   # le dégradé de la bibliothèque dont la carte dépend (ses repères ont pu changer depuis)
            cible = ref if ref in self.data.degrades else (courant[0] if courant else None)
            dlg = GradientDialog(self.data, self.value, self, mode="copie", cible_id=cible)
        else:
            dlg = GradientDialog(self.data, vide, self, mode="nouveau")
        if dlg.exec():
            v = dlg.result_value()
            if getattr(dlg, "saved_id", None):
                self.data.copier_degrade_dans_projet(dlg.saved_id)
            self._emit(v)

    def _choisir_degrade(self, pe: dict, did: str, origine: str):
        self.data.noter_degrade(did)                                        # en tête des récents
        if origine == "USERDATA":
            self.data.copier_degrade_dans_projet(did)                       # le projet ouvert garde une copie de ce dégradé
        self._emit(pe)

    def _emit_couleur(self, c: str):
        self.data.noter_couleur("#" + c[-6:])                                # les récentes ne gardent pas la transparence
        self._emit({"type": "couleur", "couleur": c})

    def _basculer_depuis_menu(self, c: str, menu):
        """Clic droit sur une couleur récente : le menu se ferme, la question est posée, puis le menu est rouvert à jour (pas de menu dans le menu)."""
        menu.close()
        QTimer.singleShot(0, lambda: (self._basculer_favorite(c), self._menu()))

    def _basculer_favorite(self, c: str):
        """Ajoute la couleur à mes favoris (le nom est demandé) ou, si elle y est déjà, propose de l'en retirer."""
        if c not in self.data.couleurs("favorites") and not self.data.peut_ajouter("couleurs"):
            QMessageBox.information(self, tr("Ajouter aux favoris"), tr("Ce pack n'autorise pas d'ajouter des couleurs."))
            return
        if c in self.data.couleurs("favorites"):
            if confirmer(self, tr("Retirer des favoris"), tr("Retirer {c} de vos favoris ? Les cartes qui l'utilisent ne changent pas.", c=c.upper())):
                self.data.basculer_favorite(c)
            return
        nom, ok = QInputDialog.getText(self, tr("Ajouter aux favoris"), tr("Nom de cette couleur :"), text=c.upper())
        if ok:
            self.data.basculer_favorite(c, nom)

    def _gerer(self, genre: str, action: str, ident: str):
        if genre == "couleur":
            self._gerer_couleur(action, ident)
        else:
            self._gerer_degrade(action, ident)

    def _gerer_couleur(self, action: str, cid: str):
        c = self.data.couleurs_nommees.get(cid)
        if not c:
            return
        if action == "renommer":
            nom, ok = QInputDialog.getText(self, tr("Renommer la couleur"), tr("Nom :"), text=c.get("nom", ""))
            if ok and nom.strip():
                self.data.renommer_couleur(cid, nom.strip())
        elif action == "supprimer":
            if confirmer(self, tr("Supprimer la couleur"), tr("Supprimer « {n} » de vos favoris ? Les cartes qui l'utilisent ne changent pas.", n=c.get("nom", cid))):
                self.data.supprimer_couleur(cid)

    def _gerer_degrade(self, action: str, did: str):
        from .dialogs import GradientDialog
        d = self.data.degrades.get(did)
        if not d:
            return
        if action == "modifier":
            GradientDialog(self.data, self.data.peinture_degrade(did), self, mode="bibliotheque", cible_id=did).exec()
        elif action == "renommer":
            nom, ok = QInputDialog.getText(self, tr("Renommer le dégradé"), tr("Nom :"), text=d.get("nom", ""))
            if ok and nom.strip():
                from .dialogs import nom_pris
                nom_pris.enregistrer(self, self.data, nom.strip(), lambda n, remp: self.data.renommer_degrade(did, n, remp))
        elif action == "etiquettes":
            texte, ok = QInputDialog.getText(self, tr("Étiquettes du dégradé"), tr("Étiquettes, séparées par des virgules :"), text=", ".join(self.data.etiquettes_perso_degrade(did)))
            if ok:
                self.data.definir_etiquettes_degrade(did, [t for t in texte.split(",")])
        elif action == "supprimer":
            if confirmer(self, tr("Supprimer le dégradé"), tr("Supprimer « {n} » de vos dégradés ? Les cartes qui l'utilisent ne changent pas.", n=d.get("nom", did))):
                self.data.supprimer_degrade(did)


def _titre_de_section(m: QMenu, texte: str):
    """Intitulé de section d'un menu (addSection n'affiche pas le texte avec le thème de l'application)."""
    m.addSeparator()
    a = m.addAction(texte)
    a.setEnabled(False)
    f = a.font()
    f.setBold(True)
    a.setFont(f)


class _MenuPeinture(QMenu):
    """Menu des couleurs : un clic droit sur l'une de mes couleurs (Renommer / Supprimer) ; la liste des dégradés (voir `ListeDegrades`) y transmet son choix ou sa demande."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.demande = None
        self.couleur = None
        self.degrade = None

    def choisir_degrade(self, did: str):
        self.degrade = did
        self.close()

    def demander(self, genre: str, action: str, ident: str):
        self.demande = (genre, action, ident)
        self.close()

    def choisir_couleur(self, c: str):
        self.couleur = c
        self.close()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.RightButton:
            a = self.actionAt(e.pos())
            cible = a.data() if a is not None else None
            if cible:
                genre, ident = cible
                sous = QMenu(self)
                actions = {}
                actions[sous.addAction(tr("Renommer…"))] = "renommer"
                actions[sous.addAction(tr("Supprimer…"))] = "supprimer"
                r = sous.exec(e.globalPos())
                if r is not None:
                    self.demande = (genre, actions[r], ident)
                    self.close()
                return
        super().mouseReleaseEvent(e)


class _GrilleCouleurs(QWidget):
    """Grille de pastilles de couleur (30 au plus, 10 par ligne). Clic = choisir ; clic droit = ajouter aux favoris (avec un nom) / retirer des favoris."""

    choisie = Signal(str)
    bascule = Signal(str)

    def __init__(self, couleurs: list[str], favorites: list[str], parent=None, favoris_modifiables: bool = True):
        super().__init__(parent)
        self._modifiables = favoris_modifiables                 # faux : le clic droit ne propose pas d'ajouter aux favoris (éditeur de dégradé)
        self._lay = QGridLayout(self)
        self._lay.setContentsMargins(10, 2, 10, 4)
        self._lay.setSpacing(3)
        self.remplir(couleurs, favorites)

    def remplir(self, couleurs: list[str], favorites: list[str]):
        while self._lay.count():
            w = self._lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not couleurs:
            lab = QLabel(tr("Aucune pour l'instant"))
            lab.setObjectName("muted")
            self._lay.addWidget(lab, 0, 0)
            return
        for i, c in enumerate(couleurs[:30]):
            b = QToolButton()
            b.setFixedSize(22, 22)
            fav = c in favorites
            b.setStyleSheet(f"QToolButton{{background:{c}; border:{'2px solid #f0c040' if fav else '1px solid #5a544c'}; border-radius:4px;}}")
            b.setToolTip(c.upper() + ("  ★" if fav else "") + (tr("\nClic droit : ajouter aux favoris / retirer des favoris") if self._modifiables else ""))
            b.clicked.connect(lambda _=False, c=c: self.choisie.emit(c))
            if self._modifiables:
                b.setContextMenuPolicy(Qt.CustomContextMenu)
                b.customContextMenuRequested.connect(lambda _pos, c=c: self.bascule.emit(c))
            self._lay.addWidget(b, i // 10, i % 10)


def choisir_couleur(data, ancre, depart: str, titre: str = "", alpha: bool = False) -> str | None:
    """Le geste unique pour choisir une couleur unie hors des styles : le même menu que les sélecteurs de peinture (couleurs du pack, vos favoris, récentes), puis
    « Couleur unie… » pour les autres. `ancre` : le bouton sous lequel le menu s'ouvre. Renvoie « #rrggbb » (« #aarrggbb » si `alpha` et transparente), ou None si on annule."""
    b = PeintureButton(data, ancre.window() if ancre is not None else None, couleur_seule=True)       # pas fille de `ancre` : elle hériterait de sa feuille de style (menu et fenêtres teintés)
    b.alpha, b.titre = alpha, titre
    b.set_value({"type": "couleur", "couleur": depart})
    choix: list = []
    b.changed.connect(lambda v: choix.append(v.get("couleur")))
    b._menu(ancre)
    b.deleteLater()
    return choix[-1] if choix else None
