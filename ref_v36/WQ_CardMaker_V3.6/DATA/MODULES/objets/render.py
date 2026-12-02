"""Objets libres (images, encarts de texte) : « dessous » (sous le cadre) ou « dessus » selon le paramètre `dessus`."""
from wqcards.api import draw_object, item, obj_size


def render(c):
    want = bool(c.params.get("dessus", False))
    for o in c.objs():
        if bool(o.get("dessus", o["kind"] == "texte")) == want:
            draw_object(c.p, o, c.data, c.rep)
            w_, h_ = obj_size(o, c.data)
            c.rep.items.append(item("obj:" + o["id"], o.get("nom", ""), o["kind"], o["x"], o["y"], w_, h_, o.get("rot", 0),
                                    True, True, o["kind"] == "image"))
