"""Conteneur de blocs : mesure. Chaque bloc suit un MODÈLE (lignes de champs) ; on le mesure à une taille de texte donnée (hauteur de chaque ligne, largeur des champs, tient-il ?)
avant de placer quoi que ce soit : le rendu choisit la plus grande taille pour laquelle tous les blocs tiennent dans la zone."""
from yacm_engine.api import QFontMetricsF, QRectF, layout_flow, make_font, paint_of, parse_markup
from yacm_engine.noeuds.symboles.rendu import positions

ECART_SYMBOLE = 5          # espace entre deux symboles (px)
PART_SYMBOLES = 0.30       # part maximale de la largeur occupée par les symboles d'une ligne
INTERLIGNE = 1.08
MARGE_TEXTE = 12           # air autour d'un texte d'une ligne (px)


def pinceau_zone(peinture, y: float, h: float):
    """La peinture réglée dans l'onglet Style (couleur unie ou dégradé sur toute la hauteur de la zone) ; None sans réglage."""
    if not isinstance(peinture, dict):
        return None
    if peinture.get("type") == "couleur" and peinture.get("couleur"):
        return paint_of(peinture, y, y + h)
    return paint_of(peinture, y, y + h) if peinture.get("type") == "degrade" and peinture.get("stops") else None


class Contexte:
    """Ce que le rendu partage entre ses fonctions : le nœud, la zone, la police, les valeurs de la carte lisibles par les blocs (`@carte.<nom>`) et les symboles des collections."""

    def __init__(self, c):
        self.c = c
        self.x, self.y, self.w, self.h = c.v("zone")
        self.famille = c.v("police")
        self.pinceau = pinceau_zone(c.v("peinture"), self.y, self.h)
        self.carte = {k: c.resoudre(v) for k, v in (c.v("contexte") or {}).items()}
        self._options: dict = {}

    def symbole(self, collection: str, cle) -> str | None:
        """Chemin de l'image du symbole `cle` (valeur de la collection, ou `@carte.<nom>` : valeur lue sur la carte) ; None s'il est inconnu."""
        cle = str(cle)
        if cle.startswith("@carte."):
            cle = str(self.carte.get(cle[len("@carte."):]))
        if collection not in self._options:
            self._options[collection] = {str(o["valeur"]): o for o in (self.c.pack.token(f"$collections.{collection}") or []) if not o.get("libre")}
        o = self._options[collection].get(cle)
        return o.get("image") if o else None


def _champ_symboles(ctx, champ, valeurs, px):
    cles = valeurs.get(champ.get("id")) or []
    cles = cles if isinstance(cles, list) else []
    hauteur = px * 1.16
    cote, xs = positions([0, 0, ctx.w * PART_SYMBOLES, hauteur], max(1, len(cles)), ECART_SYMBOLE, "gauche")
    largeur = (xs[len(cles) - 1] + cote + 10) if cles else 0
    return {"champ": champ, "cles": cles, "cote": cote, "xs": xs, "largeur": largeur, "hauteur": hauteur if cles else 0}


def _champ_texte(ctx, champ, valeurs, px):
    police = make_font(champ.get("police") or ctx.famille, int(px * champ.get("taille", 1.0)), bool(champ.get("gras")))
    texte = str(valeurs.get(champ.get("id"), ""))
    return {"champ": champ, "texte": texte, "police": police, "largeur": QFontMetricsF(police).horizontalAdvance(texte) + MARGE_TEXTE if texte else 0, "hauteur": px * 1.45}


def _champ_riche(ctx, champ, valeurs, px, x=None, largeur=None):
    """Texte riche mis en page dans la largeur qu'on lui laisse (toute la zone seul sur sa ligne ; le reste de la ligne à côté d'autres champs)."""
    x0, w = ctx.x if x is None else x, ctx.w if largeur is None else largeur
    paras = parse_markup(str(valeurs.get(champ.get("id"), "")))
    famille, px = champ.get("police") or ctx.famille, px * champ.get("taille", 1.0)
    res = layout_flow([{"paras": paras, "px": px, "gap": 0, "family": famille}], famille, QRectF(x0, 0, w, 100000), None, 0, INTERLIGNE) if any(paras) else None
    ok = res is None or (res.fits and res.max_right <= x0 + w + 0.5)
    return {"champ": champ, "res": res, "largeur": w, "hauteur": res.bottom + 5 if res else 0, "ok": ok}


def _champ(ctx, champ, valeurs, px):
    t = champ["type"]
    if t == "separateur":
        return {"champ": champ, "largeur": ctx.w, "hauteur": px * 0.65, "ok": True}
    return {"symboles": _champ_symboles, "texte_riche": _champ_riche}.get(t, _champ_texte)(ctx, champ, valeurs, px)


def _champs_de_ligne(ligne: dict) -> list[dict]:
    """Les champs d'une ligne. Seuls un texte riche ou un séparateur peuvent occuper toute une ligne : mêlés à d'autres champs, le séparateur disparaît et le texte riche se lit comme un texte d'une ligne."""
    champs = ligne.get("champs", [])
    if len(champs) < 2:
        return champs
    return [ch for ch in champs if ch["type"] != "separateur"]


def _mesurer_ligne(ctx, ligne: dict, valeurs: dict, px: int) -> list[dict]:
    """Champs mesurés d'une ligne. À côté d'autres champs, un texte riche prend toute la place restante (après les champs de gauche) et passe à la ligne."""
    champs = _champs_de_ligne(ligne)
    autres = [_champ(ctx, ch, valeurs, px) for ch in champs if ch["type"] != "texte_riche" or len(champs) < 2]
    if len(champs) < 2:
        return autres
    gauche = sum(m["largeur"] for m in autres if m["champ"].get("aligne") != "droite")
    libre = max(40.0, ctx.w - sum(m["largeur"] for m in autres))
    riches = [_champ_riche(ctx, ch, valeurs, px, ctx.x + gauche, libre) for ch in champs if ch["type"] == "texte_riche"]
    return autres + riches


def mesurer_bloc(ctx, modele: dict, bloc: dict, px: int) -> dict:
    """Le bloc à la taille de texte `px` : ses lignes (champs mesurés, hauteur), sa hauteur totale et s'il tient en largeur."""
    valeurs = bloc.get("valeurs") or {}
    lignes = []
    for ligne in modele.get("lignes", []):
        champs = _mesurer_ligne(ctx, ligne, valeurs, px)
        lignes.append({"champs": champs, "hauteur": max([m["hauteur"] for m in champs] + [0]), "ok": all(m.get("ok", True) for m in champs)})
    return {"bloc": bloc, "modele": modele, "lignes": lignes, "hauteur": max(sum(li["hauteur"] for li in lignes), px * 0.3), "ok": all(li["ok"] for li in lignes)}


def mesurer(ctx, blocs: list, modeles: dict, px: int, ecart: float):
    """(blocs mesurés, hauteur totale avec les écarts, tout tient en largeur) à la taille `px`."""
    mesures = [mesurer_bloc(ctx, modeles[b["modele"]], b, px) for b in blocs]
    total = sum(m["hauteur"] for m in mesures) + ecart * max(0, len(mesures) - 1)
    return mesures, total, all(m["ok"] for m in mesures)
