"""Fenêtre d'une collection (liste de choix partagée par plusieurs éléments) : voir, chercher, ajouter, modifier, dupliquer, ordonner, masquer, supprimer, restaurer.

Tout passe par `yacm_engine.collections_edition` (écarts de l'utilisateur ; le pack n'est jamais modifié) : la fenêtre ne fait que présenter les entrées et les droits.
`utilisees` : fonction sans argument qui renvoie les valeurs utilisées par les cartes du projet (pour refuser de supprimer une entrée utilisée)."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QVBoxLayout)

from yacm_engine import collections_edition as ce
from yacm_engine import collections_partage as cs
from yacm_engine.i18n import tr
from ..confirmations import confirmer



class EntreeDialog(QDialog):
    """Nom, texte et image d'une entrée. Résultat : `libelle`, `texte`, `image` (chemin du fichier choisi, ou None si inchangée)."""

    def __init__(self, entree: dict | None, pack, parent=None, data=None):
        super().__init__(parent)
        self._data = data                                   # l'espace de travail : « Choisir une image… » ouvre la bibliothèque d'images
        self.setWindowTitle(tr("Modifier l'entrée") if entree else tr("Nouvelle entrée"))
        self.image = None
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.libelle = QLineEdit((entree or {}).get("libelle", ""))
        self.texte = QLineEdit((entree or {}).get("texte", "") if (entree or {}).get("texte") != (entree or {}).get("libelle") else "")
        self.texte.setPlaceholderText(tr("(le nom, si vide)"))
        form.addRow(tr("Nom affiché :"), self.libelle)
        form.addRow(tr("Texte affiché sur la carte :"), self.texte)
        lay.addLayout(form)
        self.apercu = QLabel()
        self.apercu.setFixedSize(96, 96)
        self.apercu.setAlignment(Qt.AlignCenter)
        self.apercu.setStyleSheet("border:1px solid #555;border-radius:4px;")
        chemin = pack.abspath((entree or {}).get("image")) if (entree or {}).get("image") else None
        self._montrer(str(chemin) if chemin else None)
        b = QPushButton(tr("Choisir une image…"))
        b.clicked.connect(self._choisir)
        ligne = QHBoxLayout()
        ligne.addWidget(self.apercu)
        ligne.addWidget(b)
        ligne.addStretch(1)
        lay.addLayout(ligne)
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)

    def _montrer(self, chemin: str | None) -> None:
        pm = QPixmap(chemin) if chemin else QPixmap()
        if pm.isNull():
            self.apercu.setText(tr("(aucune image)"))
        else:
            self.apercu.setPixmap(pm.scaled(92, 92, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _choisir(self) -> None:
        from .bibliotheque_styles import choisir_images
        if self._data is None:
            raise ValueError("EntreeDialog : `data` est nécessaire (bibliothèque d'images)")
        fs = choisir_images(self._data, self, tr("Choisir une image"))
        if fs:
            self.image = fs[0]
            self._montrer(fs[0])

    def _valider(self) -> None:
        if not self.libelle.text().strip():
            QMessageBox.warning(self, self.windowTitle(), tr("L'entrée doit avoir un nom."))
            return
        self.accept()


class CollectionDialog(QDialog):
    """`pack` : le pack actif ; `cid` : l'identifiant de la collection. `choisie` : la valeur de la dernière entrée ajoutée ou dupliquée (None sinon).
    `ops` : les opérations sur les entrées (celles de l'utilisateur ; la fenêtre de l'auteur du pack met les siennes)."""
    ops = ce

    def __init__(self, pack, cid: str, parent=None, utilisees: Callable[[], set] | None = None, data=None):
        super().__init__(parent)
        self.pack, self.cid, self._utilisees, self._data = pack, cid, utilisees, data
        self.choisie: str | None = None
        self.version_initiale = pack.collections_version
        col = pack.collection(cid)
        self.setWindowTitle(tr("Collection « {n} »", n=col["nom"]))
        self.resize(560, 460)
        lay = QVBoxLayout(self)
        if col["description"]:
            d = QLabel(col["description"])
            d.setWordWrap(True)
            d.setObjectName("muted")
            lay.addWidget(d)
        self.droits = QLabel(self._texte_droits())
        self.droits.setWordWrap(True)
        self.droits.setToolTip(tr("Ce que le créateur du pack autorise sur cette collection. Il peut le changer dans le fichier de la collection."))
        lay.addWidget(self.droits)
        self.filtre = QLineEdit()
        self.filtre.setPlaceholderText(tr("Rechercher…"))
        self.filtre.textChanged.connect(self._remplir)
        lay.addWidget(self.filtre)
        corps = QHBoxLayout()
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(40, 40))
        self.liste.currentItemChanged.connect(lambda *_: self._etat_boutons())
        self.liste.itemDoubleClicked.connect(lambda *_: self._modifier())
        corps.addWidget(self.liste, 1)
        corps.addLayout(self._colonne_boutons())
        lay.addLayout(corps, 1)
        self.aide = QLabel("")
        self.aide.setObjectName("muted")
        self.aide.setWordWrap(True)
        lay.addWidget(self.aide)
        fermer = QDialogButtonBox(QDialogButtonBox.Close)
        fermer.rejected.connect(self.accept)
        lay.addWidget(fermer)
        self._remplir()

    # ------------------------------------------------------------------ construction
    def _colonne_boutons(self) -> QVBoxLayout:
        col = QVBoxLayout()
        self.boutons: dict[str, QPushButton] = {}
        for cle, texte, action in (("ajouter", tr("＋ Ajouter…"), self._ajouter), ("modifier", tr("Modifier…"), self._modifier), ("dupliquer", tr("Dupliquer"), self._dupliquer),
                                   ("monter", tr("▲ Monter"), lambda: self._deplacer(-1)), ("descendre", tr("▼ Descendre"), lambda: self._deplacer(1)),
                                   ("masquer", tr("Masquer"), self._masquer), ("restaurer", tr("Restaurer"), self._restaurer), ("supprimer", tr("Supprimer"), self._supprimer),
                                   ("adopter", tr("Importer dans ma collection"), self._adopter), ("adopter_tout", tr("Tout importer du fichier"), lambda: self._adopter(True))):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, a=action: a())
            col.addWidget(b)
            self.boutons[cle] = b
        col.addStretch(1)
        if self.pack.user:
            for cle, texte, action in (("exporter", tr("Exporter…"), self._exporter), ("importer", tr("Importer…"), self._importer)):
                b = QPushButton(texte)
                b.clicked.connect(lambda _=False, a=action: a())
                col.addWidget(b)
                self.boutons[cle] = b
        return col

    def _entrees(self) -> list[dict]:
        """Les entrées présentées : la collection telle que l'utilisateur la voit."""
        return self.pack.collection(self.cid)["entrees"]

    def _droits(self) -> dict:
        return self.pack.collection(self.cid)["droits"]

    def _texte_droits(self) -> str:
        return self._ligne_droits(self._droits())

    @staticmethod
    def _ligne_droits(droits: dict) -> str:
        """Les droits de l'utilisateur, en clair : « Autorisé : … — Interdit : … »."""
        noms = (("ajouter", tr("ajouter")), ("modifier", tr("modifier")), ("masquer", tr("masquer")), ("supprimer", tr("supprimer")))
        oui = [n for k, n in noms if droits[k]]
        non = [n for k, n in noms if not droits[k]]
        return tr("Vous pouvez : {oui}.", oui=", ".join(oui)) if not non else (tr("Vous pouvez : {oui}. Interdit par le pack : {non}.", oui=", ".join(oui), non=", ".join(non)) if oui else tr("Collection en lecture seule : le pack n'autorise aucune modification."))

    def _remplir(self, *_) -> None:
        """Remplit la liste (filtrée par la recherche) en gardant la sélection."""
        garde = self._valeur()
        self.liste.clear()
        motif = self.filtre.text().strip().lower()
        for o in self._entrees():
            if o.get("libre") or (motif and motif not in o["libelle"].lower()):
                continue
            it = QListWidgetItem(self._texte(o))
            it.setData(Qt.UserRole, o["valeur"])
            chemin = self.pack.abspath(o["image"]) if o.get("image") else None
            pm = QPixmap(str(chemin)) if chemin else QPixmap()
            if not pm.isNull():
                it.setIcon(QIcon(pm.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            self.liste.addItem(it)
            if o["valeur"] == garde:
                self.liste.setCurrentItem(it)
        self._etat_boutons()

    @staticmethod
    def _texte(o: dict) -> str:
        marques = [tr("ajoutée")] if o["origine"] == "perso" else [tr("du fichier")] if o["origine"] == "fichier" else []
        marques += [tr("modifiée")] if o["modifie"] else []
        marques += [tr("masquée")] if o["masque"] else []
        return o["libelle"] + (f"   ({', '.join(marques)})" if marques else "")

    def _valeur(self) -> str | None:
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def _entree(self) -> dict | None:
        v = self._valeur()
        return next((o for o in self._entrees() if o["valeur"] == v), None)

    def _etat_boutons(self) -> None:
        droits = self._droits()
        o = self._entree()
        b = self.boutons
        b["ajouter"].setEnabled(droits["ajouter"])
        b["dupliquer"].setEnabled(o is not None and droits["ajouter"])
        propre = o is not None and o["origine"] != "fichier"                      # une entrée du fichier de la carte ne se modifie pas : on la duplique
        b["modifier"].setEnabled(propre and (o["origine"] == "perso" or droits["modifier"]))
        b["monter"].setEnabled(propre and droits["modifier"] and not self.filtre.text().strip())
        b["descendre"].setEnabled(b["monter"].isEnabled())
        b["masquer"].setEnabled(o is not None and droits["masquer"])
        b["masquer"].setText(tr("Afficher") if o is not None and o["masque"] else tr("Masquer"))
        b["restaurer"].setEnabled(o is not None and o["origine"] == "pack" and (o["modifie"] or o["masque"]))
        b["supprimer"].setEnabled(o is not None and o["origine"] == "perso" and droits["supprimer"])
        self._etat_adoption(o, droits)
        self._infobulles(droits, o)
        self.aide.setText(self._aide(o))

    def _etat_adoption(self, o: dict | None, droits: dict) -> None:
        """Les boutons d'import n'existent que si le fichier ouvert apporte des entrées ; « Importer » vaut pour l'entrée choisie, « Tout importer » pour toutes."""
        n = sum(e.get("origine") == "fichier" for e in self._entrees())
        b = self.boutons
        b["adopter"].setVisible(n > 0)
        b["adopter_tout"].setVisible(n > 1)
        b["adopter"].setEnabled(o is not None and o["origine"] == "fichier" and droits["ajouter"])
        b["adopter_tout"].setEnabled(n > 1 and droits["ajouter"])

    def _infobulles(self, droits: dict, o: dict | None) -> None:
        """Un bouton grisé dit pourquoi : droit refusé par le pack, ou entrée du fichier."""
        refus = tr("Non autorisé par le pack.")
        for cle in ("ajouter", "adopter", "adopter_tout", "dupliquer", "modifier", "monter", "descendre", "masquer", "supprimer"):
            droit = {"dupliquer": "ajouter", "adopter": "ajouter", "adopter_tout": "ajouter", "monter": "modifier", "descendre": "modifier"}.get(cle, cle)
            if not droits[droit]:
                tip = refus
            elif o is not None and o["origine"] == "fichier" and cle in ("modifier", "monter", "descendre", "supprimer"):
                tip = tr("Entrée du fichier de la carte : importez-la dans votre collection (ou dupliquez-la) pour la modifier.")
            elif cle == "supprimer" and o is not None and o["origine"] == "pack":
                tip = tr("Une entrée du pack se masque, elle ne se supprime pas.")
            else:
                tip = ""
            self.boutons[cle].setToolTip(tip)

    @staticmethod
    def _aide(o: dict | None) -> str:
        if o is None:
            return tr("Les cartes gardent la valeur choisie : modifier une entrée met à jour toutes les cartes qui l'utilisent.")
        if o["origine"] == "fichier":
            return tr("Entrée enregistrée dans le fichier ouvert : elle y reste figée. « Importer dans ma collection » en fait une entrée à vous, sous le même nom interne : les cartes ne changent pas.")
        if o["origine"] == "pack":
            return tr("Entrée du pack : vous pouvez la modifier ou la masquer ; « Restaurer » lui rend ses valeurs d'origine.")
        return tr("Entrée ajoutée par vous : elle reste dans vos données lors d'une mise à jour du pack.")

    # ------------------------------------------------------------------ actions
    def _faire(self, action) -> bool:
        """Exécute une opération du moteur ; un refus (droit, nom vide…) s'affiche en message. Rafraîchit la liste si elle a réussi."""
        try:
            action()
        except ValueError as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return False
        self._remplir()
        return True

    def _ajouter(self) -> None:
        dlg = EntreeDialog(None, self.pack, self, self._data)
        if dlg.exec() == QDialog.Accepted:
            def agir():
                self.choisie = self.ops.ajouter(self.pack, self.cid, dlg.libelle.text(), dlg.texte.text() or None, dlg.image)
            if self._faire(agir):
                self._selectionner(self.choisie)

    def _modifier(self) -> None:
        o = self._entree()
        if o is None or not self.boutons["modifier"].isEnabled():
            return
        dlg = EntreeDialog(o, self.pack, self, self._data)
        if dlg.exec() == QDialog.Accepted:
            self._faire(lambda: self.ops.modifier(self.pack, self.cid, o["valeur"], dlg.libelle.text(), dlg.texte.text(), dlg.image))

    def _dupliquer(self) -> None:
        v = self._valeur()
        def agir():
            self.choisie = self.ops.dupliquer(self.pack, self.cid, v)
        if v and self._faire(agir):
            self._selectionner(self.choisie)

    def _deplacer(self, sens: int) -> None:
        v = self._valeur()
        if v:
            self._faire(lambda: self.ops.deplacer(self.pack, self.cid, v, sens))

    def _masquer(self) -> None:
        o = self._entree()
        if o is not None:
            self._faire(lambda: ce.masquer(self.pack, self.cid, o["valeur"], not o["masque"]))

    def _restaurer(self) -> None:
        v = self._valeur()
        if v:
            self._faire(lambda: ce.restaurer(self.pack, self.cid, v))

    def _supprimer(self) -> None:
        o = self._entree()
        if o is None:
            return
        if confirmer(self, self.windowTitle(), tr("Supprimer « {n} » ? Les cartes qui l'utilisent afficheront la première entrée de la liste.", n=o["libelle"])):
            self._faire(lambda: self.ops.supprimer(self.pack, self.cid, o["valeur"], self._utilisees() if self._utilisees else ()))

    def _adopter(self, tout: bool = False) -> None:
        v = self._valeur()
        if not tout and not v:
            return
        n = []
        if self._faire(lambda: n.append(ce.adopter(self.pack, self.cid, None if tout else [v]))):
            QMessageBox.information(self, self.windowTitle(), tr("{n} entrée(s) importée(s) dans votre collection : elles y restent quand le fichier est fermé.", n=n[0]))

    def _exporter(self) -> None:
        f, _ = QFileDialog.getSaveFileName(self, tr("Exporter la collection"), self.cid + cs.EXT, tr("Collection YACM (*{e})", e=cs.EXT))
        if not f:
            return
        try:
            cs.exporter(self.pack, self.cid, f)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        QMessageBox.information(self, self.windowTitle(), tr("Collection exportée : vos entrées et vos modifications."))

    def _importer(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, tr("Importer une collection"), "", tr("Collection YACM (*{e})", e=cs.EXT))
        if not f:
            return
        try:
            r = cs.importer(self.pack, f)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        self._remplir()
        QMessageBox.information(self, self.windowTitle(), tr("{a} entrée(s) ajoutée(s), {m} modifiée(s), {i} déjà présente(s) ignorée(s).", a=r["ajoutees"], m=r["modifiees"], i=r["ignorees"]))

    def _selectionner(self, valeur: str | None) -> None:
        for i in range(self.liste.count()):
            if self.liste.item(i).data(Qt.UserRole) == valeur:
                self.liste.setCurrentRow(i)

    def modifiee(self) -> bool:
        """Les écarts de l'utilisateur ont-ils changé depuis l'ouverture de la fenêtre ?"""
        return self.pack.collections_version != self.version_initiale
