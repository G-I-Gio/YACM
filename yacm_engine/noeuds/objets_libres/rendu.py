"""Objets libres (images, encarts de texte) : « dessous » (sous le cadre) ou « dessus » selon l'entrée `dessus`."""
from yacm_engine.api import draw_object, item, obj_size
from yacm_engine.i18n import tr


def rendu(c):
    want = bool(c.v("dessus", False))
    for o in c.objs():
        try:                                                    # un objet mal formé (fichier édité à la main) n'empêche pas les autres
            if bool(o.get("dessus", o["kind"] == "texte")) == want:
                if not getattr(c.root, "ordre_actif", False):  # ordre de dessin personnalisé : la carte dessine les objets elle-même
                    draw_object(c.p, o, c.pack, c.rep, c.objs(), c.W)
                w_, h_ = obj_size(o, c.pack)
                c.rep.items.append(item("obj:" + o["id"], o.get("nom", ""), o["kind"], o["x"], o["y"], w_, h_, o.get("rot", 0),
                                        True, True, o["kind"] == "image"))
        except Exception as exc:
            ident = o.get("id", "?") if isinstance(o, dict) else "?"
            c.rep.warnings.append(tr("Objet « {id} » ignoré : données invalides ({e})", id=ident, e=f"{type(exc).__name__}: {exc}"))
