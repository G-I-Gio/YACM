"""Une ligne de la liste « Éléments du type » (éditeur de type) : nom, ▲ ▼ ⚙ 🗑, et dessous un résumé de l'état de l'élément."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from yacm_engine.i18n import tr


def texte_resume(r: dict) -> str:
    """Résumé d'un élément (voir `types_perso.resume_element`) en une ligne ; vide s'il n'y a rien de particulier à dire."""
    parts = []
    if r["genre"]:
        parts.append(tr("{n} image(s)", n=r["n"]) if r["genre"] == "image" else tr("{n} texte(s)", n=r["n"]))
        if r["autre"]:
            parts.append(tr("« Autre » autorisé"))
    if r["table"]:
        parts.append(tr("{n} ligne(s) × {m} colonne(s)", n=r["table"][0], m=r["table"][1]))
    if r["tout_fixe"]:
        parts.append(tr("définitif"))
    elif r["fixe"]:
        noms = {"contenu": tr("texte"), "style": tr("style"), "calque": tr("position")}
        parts.append(tr("définitif : {c}", c=", ".join(noms[c] for c in r["fixe"])))
    if r["etat"]:
        parts.append(tr("optionnel") if r["etat"] == "option" else tr("absent"))
    return " · ".join(parts)


def ligne_element(win, iid: str, libelle: str, resume: str) -> QWidget:
    """Le nom (clic : sélectionne l'élément sur la carte), l'ordre, les réglages ⚙, la suppression ; sous le nom, `resume` s'il n'est pas vide."""
    cadre = QWidget()
    haut = QVBoxLayout(cadre)
    haut.setContentsMargins(0, 0, 0, 0)
    haut.setSpacing(0)
    ligne = QWidget()
    lg = QHBoxLayout(ligne)
    lg.setContentsMargins(0, 0, 0, 0)
    nom_b = QPushButton(libelle)
    nom_b.setFlat(True)
    nom_b.setCursor(Qt.PointingHandCursor)
    nom_b.setStyleSheet("QPushButton{text-align:left;padding:3px 4px;border:none;background:transparent;}QPushButton:hover{color:#c9a24b;}")
    nom_b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    nom_b.setMinimumWidth(60)
    nom_b.setToolTip(tr("Sélectionner cet élément sur la carte"))
    nom_b.clicked.connect(lambda _=False, i=iid: win.action_editeur_selectionner(i))
    lg.addWidget(nom_b, 1)
    lg.setSpacing(2)
    for sym, tip, delta in (("▲", tr("Monter : l'élément passe plus haut dans les onglets Contenu et Style"), -1), ("▼", tr("Descendre : l'élément passe plus bas dans les onglets Contenu et Style"), 1)):
        fl = QToolButton()
        fl.setText(sym)
        fl.setToolTip(tip)
        fl.setFixedSize(28, 26)
        fl.clicked.connect(lambda _=False, i=iid, d=delta: win.action_editeur_deplacer_element(i, d))
        lg.addWidget(fl)
    for sym, tip, fn, style in (("⚙", tr("Réglages de cet élément : nom, modifiable ou définitif, verrou, suppression"), win.action_editeur_element, ""),
                                ("🗑", tr("Supprimer cet élément du type (une version de sécurité est faite d'abord)"), win.action_editeur_supprimer_element,
                                 "QToolButton{color:#e04040;font-weight:bold;}")):
        b = QToolButton()
        b.setText(sym)
        b.setFixedSize(28, 26)
        b.setToolTip(tip)
        if style:
            b.setStyleSheet(style)
        b.clicked.connect(lambda _=False, i=iid, f=fn: f(i))
        lg.addWidget(b)
    haut.addWidget(ligne)
    if resume:
        lbl = QLabel(resume)
        lbl.setObjectName("muted")
        lbl.setContentsMargins(4, 0, 0, 2)
        lbl.setWordWrap(True)
        haut.addWidget(lbl)
    return cadre
