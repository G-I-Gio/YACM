"""Texte choisi dans une liste, ou écrit librement. Sorties : `texte`, et `valeur` (la valeur de l'option retenue : un autre élément, par exemple une image au choix, peut la reprendre par un lien pour rester synchronisé).

options = [{valeur, libelle, texte}] ou, pour la saisie libre, [{valeur, libelle, libre: true}] (c'est alors l'entrée `libre` qui sert).
Le texte d'une option peut contenir `{n}`, `{n+1}` et `{n-1}` : ils prennent la valeur de l'entrée `nombre`, ramenée entre
`bornes` = [minimum, maximum] si elles sont données. La première option sert si le choix est inconnu."""


def _nombre(n, bornes):
    if len(bornes) == 2:
        return max(bornes[0], min(bornes[1], n))
    return n


def rendu(c):
    opts = c.v("options") or []
    val = c.v("choix")
    opt = next((o for o in opts if str(o.get("valeur")) == str(val)), opts[0] if opts else {})
    valeur = opt.get("valeur")
    if opt.get("libre"):
        return {"texte": c.v("libre") or "", "valeur": valeur}
    n = int(c.v("nombre") or 0)
    b = c.v("bornes") or []
    texte = str(opt.get("texte", ""))
    for motif, delta in (("{n+1}", 1), ("{n-1}", -1), ("{n}", 0)):
        texte = texte.replace(motif, str(_nombre(n + delta, b)))
    return {"texte": texte, "valeur": valeur}
