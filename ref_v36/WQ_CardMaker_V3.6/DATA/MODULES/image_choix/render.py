"""Dessine l'image de l'option choisie.  params.options = [{valeur, libelle, image, pos:[x, y]}]."""


def render(c):
    if not c.visible():
        return
    opts = c.params.get("options") or []
    if not opts:
        return
    val = c.champ("choix", None)
    opt = next((o for o in opts if str(o["valeur"]) == str(val)), opts[0])
    img = c.image(opt.get("image"))
    if img:
        x, y = opt.get("pos") or (0, 0)
        c.p.drawImage(int(x), int(y), img)
