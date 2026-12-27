"""Texte sur une ou plusieurs lignes, ajusté à sa zone (taille auto ou imposée), rempli d'une peinture (couleur ou dégradé)."""
from yacm_engine.api import draw_fit_text, tr

CFG = ("taille_max", "taille_min", "interligne", "interligne_auto", "espace_lignes", "pad", "gras", "italique", "souligne", "sans_accents", "deux_lignes_auto", "gain_deux_lignes", "alignement", "alignement_v")


def _meme_taille(c, cfg):
    """« Même taille que l'autre texte » : la taille réellement obtenue par l'autre texte (dessiné avant) devient le maximum, sans coupe en deux lignes."""
    taille = c.rep.sizes.get(c.v("meme_taille_ref")) if c.v("meme_taille") else None
    if taille:
        cfg["taille_max"], cfg["deux_lignes_auto"] = taille, False


def rendu(c):
    zone = c.v("zone")
    sortie = {"texte": c.v("texte")}                  # le texte du champ, liable à d'autres nœuds (même caché)
    if zone is None or not c.visible():
        return sortie
    cfg = {k: c.v(k) for k in CFG}
    ref = c.v("taille_max_suit")                      # le type désigne l'élément dont on suit la taille max (ex. le texte principal) ; la carte peut s'en détacher
    if ref and c.v("suit_actif"):
        mx = c.v_de(ref, "taille_max")
        try:
            rapport = float(c.v("suit_rapport") if c.v("suit_rapport") not in (None, "") else 100)
        except (TypeError, ValueError):
            rapport = 100.0
        if not 0 < rapport < 1e4:                                  # valeur absurde (négative, nulle, infinie, NaN) : rapport neutre
            rapport = 100.0
        if isinstance(mx, (int, float)) and not isinstance(mx, bool) and 0 < mx < 1e5:
            cfg["taille_max"] = mx * rapport / 100.0
    _meme_taille(c, cfg)
    texte = c.v("texte")
    if isinstance(texte, str) and "\t" in texte:           # pas de tabulation dans un texte centré : une espace
        texte = texte.replace("\t", " ")
    draw_fit_text(c.p, c.rep, c.id, texte, zone, cfg, c.v("police"), c.v("taille"), c.v("peinture"), tr(c.nom), c.v("contour"), c.rotation())
    return sortie
