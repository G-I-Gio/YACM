"""Lecture JSON d'un contenu reçu (fichier partagé, archive, import) : tout échec est une ValueError, y compris un JSON imbriqué à l'excès,
que `json.loads` signale par un RecursionError, que les appelants (qui attendent une ValueError) ne rattraperaient pas."""
from __future__ import annotations

import json

from .i18n import tr


def loads(contenu):
    """`json.loads`, avec une ValueError lisible pour un contenu trop imbriqué."""
    try:
        return json.loads(contenu)
    except RecursionError as exc:
        raise ValueError(tr("JSON trop imbriqué")) from exc
