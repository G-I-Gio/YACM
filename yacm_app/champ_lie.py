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


def charger(fw, card: dict) -> None:
    """Remplit le champ depuis la carte ; un champ lié est grisé (origine en info-bulle) au lieu d'être rempli."""
    lien = lien_de(fw)
    if lien:
        graphe = (fw.ctx.data.pack.types.get(fw.ctx.type_id) or {}).get("graphe") or {}
        info = tr("Lié à : {element} › {sortie}. La valeur vient de cet élément ; modifiez-la là-bas.", element=(graphe.get(lien[0]) or {}).get("nom") or lien[0], sortie=lien[1])
        for w in (fw.widget, fw.own_label):
            if w is not None:
                w.setEnabled(False)
                w.setToolTip(info)
        fw._verrou_lien = True
        return
    if getattr(fw, "_verrou_lien", False):                       # le lien a disparu (type modifié) : le champ redevient normal
        fw._verrou_lien = False
        for w in (fw.widget, fw.own_label):
            if w is not None:
                w.setEnabled(True)
                w.setToolTip("")
    fw.load(card)
