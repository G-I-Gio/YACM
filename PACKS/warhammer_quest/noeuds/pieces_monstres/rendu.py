"""Une pièce d'or « VAUT … OR » par monstre qui en a une (port de `monstre_pieces`). Sortie `present` : au moins une pièce est dessinée."""


def rendu(c):
    mons = c.v("liste") or []
    xs, y = c.v("x"), c.v("y")
    any_coin = False
    if c.visible():
        coin = c.module("piece_or", "rendu.py")
        pas = {k: c.v(k) for k in ("police", "police_secours", "etirement_secours", "largeur_max", "lignes", "paliers")}
        for j, m in enumerate(mons):
            if str(m.get("or", "")).strip():
                coin.draw_coin(c.p, c.pack, pas, c.v("image"), xs[min(j, len(xs) - 1)], y, m["or"])
                any_coin = True
    return {"present": any_coin}
