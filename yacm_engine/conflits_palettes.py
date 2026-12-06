"""Conflits de dégradés à l'ouverture d'un projet : le même identifiant existe chez l'utilisateur et dans le fichier avec un contenu différent.
Le chargeur du pack garde alors la version du fichier à part, sous `<id>~fichier` ; c'est ce signe que l'on cherche. Rien n'est jamais tranché en silence."""
from __future__ import annotations

SUFFIXE = "~fichier"
CHOIX = ("miens", "fichier", "deux")          # garder ma version / utiliser celle du fichier / garder les deux


def conflits(degrades: dict) -> list[dict]:
    """[{"id", "mien", "fichier"}] : les dégradés de l'utilisateur dont le fichier ouvert porte une autre version."""
    out = []
    for cle, fichier in degrades.items():
        base = cle[:-len(SUFFIXE)] if cle.endswith(SUFFIXE) else None
        mien = degrades.get(base) if base else None
        if mien and mien.get("_origine") == "USERDATA" and fichier.get("_origine") == "FICHIER":
            out.append({"id": base, "mien": mien, "fichier": fichier})
    return out
