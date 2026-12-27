"""Dessine l'image de l'option choisie ; sortie `valeur` : la valeur de l'option retenue.  options = [{valeur, libelle, image, pos: [x, y]}] (la première si le choix est inconnu) ; une option `libre: true` est l'« image personnalisée » : c'est l'entrée `perso` (chemin d'une image de la bibliothèque) qui sert.
Avec une `zone` [x, y, l, h] (exposée en calque par l'élément), l'image choisie est ajustée dans cette zone (proportions gardées, centrée) : l'élément est alors
déplaçable, redimensionnable et tournant ; sans zone, chaque option est dessinée à sa taille d'origine à sa position `pos`, ou étirée sur toute la carte avec `pleine_carte` (qui l'emporte sur la zone : un élément à zone peut ainsi basculer entre « pleine carte » et « libre »)."""
from yacm_engine.api import QRectF, dessiner_image, item, tr


def _dessiner(c, img, rect):
    dessiner_image(c.p, img, rect, c.v("opacite"), c.v("miroir"), c.v("teinte"))


def rendu(c):
    opts = c.v("options") or []
    if not opts:
        return
    val = c.v("choix")
    opt = next((o for o in opts if str(o["valeur"]) == str(val)), opts[0])
    sortie = {"valeur": opt["valeur"]}                # la valeur retenue, liable à d'autres nœuds (même caché)
    if not c.visible():
        return sortie
    img = c.image((c.v("perso") or None) if opt.get("libre") else opt.get("image"))     # choix « image personnalisée » : l'image est celle que l'utilisateur a choisie sur la carte
    zone = None if c.v("pleine_carte") else c.v("zone")            # pleine carte : la zone (si l'élément en a une) est ignorée, l'image est étirée
    if zone is not None:
        _dans_zone(c, img, zone)
        return sortie
    if img and c.v("pleine_carte"):
        _dessiner(c, img, QRectF(0, 0, c.W, c.H))
    elif img:
        x, y = opt.get("pos") or (0, 0)
        _dessiner(c, img, QRectF(int(x), int(y), img.width(), img.height()))
    return sortie


def _dans_zone(c, img, zone):
    x, y, w, h = zone
    if img and img.width() and img.height():
        k = min(w / img.width(), h / img.height())
        iw, ih = img.width() * k, img.height() * k
        with c.tourne(x + w / 2, y + h / 2):
            _dessiner(c, img, QRectF(x + (w - iw) / 2, y + (h - ih) / 2, iw, ih))
    c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, c.rotation(), True, True))
