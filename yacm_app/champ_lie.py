"""Champs dont la valeur vient d'un lien du graphe du type (`{"lien": [instance, sortie]}`).

Un lien n'est ni un nombre ni un texte : les champs de la fenêtre ne doivent jamais le lire comme une valeur. Ils sont grisés, avec l'origine du lien en info-bulle,
et la valeur se modifie à l'élément d'origine."""
from yacm_engine.i18n import tr


def est_lien(v) -> bool:
    return isinstance(v, dict) and isinstance(v.get("lien"), (list, tuple)) and len(v["lien"]) == 2


def valeur_propre(v):
    """`v`, ou `None` si c'est un lien (une entrée liée n'a pas de valeur par défaut qui lui soit propre)."""
    return None if est_lien(v) else v


def lien_de(fw) -> tuple[str, str] | None:
    """(instance, sortie) quand le type relie l'entrée de ce champ à une autre ; `None` pour un champ libre ou une section qui n'est pas un champ d'entrée."""
    ctx = getattr(fw, "ctx", None)
    v = ctx.params.get(ctx.spec.get("cle")) if ctx is not None and isinstance(getattr(ctx, "params", None), dict) else None
    return (str(v["lien"][0]), str(v["lien"][1])) if est_lien(v) else None


_CACHE: list = [None, None]                                   # [clé de la carte, sorties du graphe] : un seul rendu minuscule par état de carte


def valeur_liee(fw, card: dict, lien):
    """Valeur actuelle de la sortie liée (calculée par un rendu minuscule du graphe), `None` si elle n'existe pas."""
    import json
    from yacm_engine import graph
    cle = json.dumps([id(fw.ctx.data.pack), card.get("type"), card.get("style_origine"), card.get("valeurs")], sort_keys=True, default=str)
    if _CACHE[0] != cle:
        pack = fw.ctx.data.pack
        _, rep = graph.render_card(card, pack, scale=0.02, with_report=True, _sans_marge=True)
        _CACHE[:] = [cle, getattr(rep, "sorties", {}) or {}]
    return (_CACHE[1].get(lien[0]) or {}).get(lien[1])


def _montrer_valeur(fw, card: dict, lien) -> None:
    """Affiche dans le champ grisé la valeur réellement utilisée (et non celle par défaut du champ)."""
    adresse = fw.ctx.path()
    val = valeur_liee(fw, card, lien) if adresse else None
    if val is None:
        return
    fw.load({**card, "valeurs": {**(card.get("valeurs") or {}), adresse: val}})


def charger(fw, card: dict) -> None:
    """Remplit le champ depuis la carte ; un champ lié est grisé (origine en info-bulle) au lieu d'être rempli."""
    from . import visibilite
    visibilite.installer(fw, card)                                      # champ à `visible_si` : suit désormais les valeurs de la carte (voir visibilite.py)
    lien = lien_de(fw)
    if lien:
        graphe = (fw.ctx.data.pack.types.get(fw.ctx.type_id) or {}).get("graphe") or {}
        info = tr("Lié à : {element} › {sortie}. La valeur vient de cet élément ; modifiez-la là-bas.", element=(graphe.get(lien[0]) or {}).get("nom") or lien[0], sortie=lien[1])
        for w in (fw.widget, fw.own_label):
            if w is not None:
                w.setEnabled(False)
                w.setToolTip(info)
        _montrer_valeur(fw, card, lien)
        if not getattr(fw, "_suit_lien", False):                 # une modification ailleurs peut changer la valeur liée : on la réaffiche
            fw._suit_lien = True
            dependances = fw.maj_dependances

            def maj(c, _d=dependances):
                _d(c)
                win = fw.ctx.win
                avant, win._loading = win._loading, True
                try:
                    _montrer_valeur(fw, c, lien)
                finally:
                    win._loading = avant
            fw.maj_dependances = maj
        fw._verrou_lien = True
        return
    if getattr(fw, "_verrou_lien", False):                       # le lien a disparu (type modifié) : le champ redevient normal
        fw._verrou_lien = False
        for w in (fw.widget, fw.own_label):
            if w is not None:
                w.setEnabled(True)
                w.setToolTip("")
    fw.load(card)
