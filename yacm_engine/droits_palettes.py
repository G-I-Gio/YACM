"""Droits du créateur de pack sur les palettes (dégradés et couleurs nommées).

Dans `pack.json` : `"palettes": {"degrades": {"ajouter": false}, "couleurs": {"ajouter": true}}`.
`ajouter` (défaut vrai) autorise l'utilisateur à créer ses propres entrées de ce genre. Dans un dégradé du pack,
`"modifiable": false` interdit de le prendre comme point de départ d'une modification (défaut : vrai).
Ces droits ne retirent rien : ce que l'utilisateur possède déjà reste utilisable, renommable et supprimable."""
from __future__ import annotations

GENRES = ("degrades", "couleurs")


def peut_ajouter(manifest: dict, genre: str) -> bool:
    """L'utilisateur peut-il créer ses propres dégradés (`genre` = « degrades ») ou couleurs (« couleurs ») ?"""
    palettes = manifest.get("palettes")
    reglage = palettes.get(genre) if isinstance(palettes, dict) else None          # une clé mal formée (liste, nombre…) ne bloque rien : le contrôleur la signale
    return not (isinstance(reglage, dict) and reglage.get("ajouter", True) is False)


def est_modifiable(entree: dict | None) -> bool:
    """Une entrée du pack se modifie sauf si elle porte `"modifiable": false` ; celles de l'utilisateur ou du fichier, toujours."""
    if not entree:
        return False
    return entree.get("_origine") != "DATA" or entree.get("modifiable", True) is not False


def erreurs(manifest: dict) -> list[str]:
    """Messages pour une clé `palettes` mal formée."""
    p = manifest.get("palettes")
    if p is None:
        return []
    if not isinstance(p, dict):
        return ["pack.json : « palettes » doit être un objet"]
    out = []
    for genre, r in p.items():
        if genre not in GENRES:
            out.append(f"pack.json : palettes.{genre} inconnu (attendu : {', '.join(GENRES)})")
        elif not isinstance(r, dict) or not isinstance(r.get("ajouter", True), bool):
            out.append(f"pack.json : palettes.{genre}.ajouter doit être vrai ou faux")
    return out
