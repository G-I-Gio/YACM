"""Éléments « arc de cercle » (nœud `texte_courbe`) : l'élément se déplace à la souris (c'est le centre du cercle qui bouge), et la poignée du point de rotation
déplace le centre en gardant en place le milieu du texte (le rayon et l'orientation s'adaptent)."""
from __future__ import annotations

from yacm_engine import texte_courbe as geo
from yacm_engine.i18n import tr
from ..champ_lie import lien_de


class ArcMixin:
    def _arc(self, key):
        """Le calque `key` quand c'est un arc (adresses des réglages), sinon None."""
        cal = self.data.calques(self.card.get("type")).get(key)
        return cal.get("arc") if cal else None

    def _val_arc(self, adr: str, defaut: float) -> float | None:
        """Valeur d'un réglage de l'arc ; None s'il est lié à un autre élément (il ne se règle pas ici)."""
        iid, _, nom = adr.partition(".")
        v = self.data.val(self.card, adr)
        params = self.data.params_of(self.card.get("type"), iid)
        if isinstance(params.get(nom), dict):
            return None
        return geo.nombre(params.get(nom) if v is None else v, defaut, -10000, 10000)

    def geom_of(self, key: str):
        arc = self._arc(key)
        if not arc:
            return super().geom_of(key)
        it = next((i for i in self.report.items if i["key"] == key), None) if getattr(self, "report", None) else None
        cx, cy = self._val_arc(arc["centre_x"], 400), self._val_arc(arc["centre_y"], 600)
        if it is None or cx is None or cy is None or "ox" not in it:
            return None
        return cx + it["ox"], cy + it["oy"], it["w"], it["h"], 0.0

    def set_geom(self, key: str, cx, cy, w, h, rot):
        arc = self._arc(key)
        if not arc:
            return super().set_geom(key, cx, cy, w, h, rot)
        it = next((i for i in self.report.items if i["key"] == key), None)
        if it is None or "ox" not in it or self._val_arc(arc["centre_x"], 400) is None or self._val_arc(arc["centre_y"], 600) is None:
            return None
        self.data.setval(self.card, arc["centre_x"], round(cx - it["ox"], 1))
        self.data.setval(self.card, arc["centre_y"], round(cy - it["oy"], 1))
        self._champs_arc(arc, recharger=True)

    def reset_position(self):
        arc = self._arc(self.sel) if self.sel else None
        snap = (self.card.get("style_origine") or {}).get("snapshot") or {}
        if not arc:
            return super().reset_position()
        for nom in ("centre_x", "centre_y", "rayon", "orientation"):
            if arc[nom] in snap:
                self.data.setval(self.card, arc[nom], snap[arc[nom]])
        self.commit()
        self.refresh_props()

    def _geometry_from_preview(self, key, g, final):
        pivot = g.get("pivot")
        arc = self._arc(key) if pivot else None
        if not pivot:
            return super()._geometry_from_preview(key, g, final)
        if not arc or self.is_locked(key):
            return None
        self._deplacer_pivot(arc, pivot)
        self.commit("pivot:" + key)
        if final:
            self._hist_flush()
        self.refresh_props()
        return None

    def _deplacer_pivot(self, arc: dict, pivot) -> None:
        """Le centre va en `pivot` ; le milieu du texte reste au même endroit (au début du geste : la carte affichée change à chaque mouvement)."""
        val = {k: self._val_arc(arc[k], d) for k, d in (("centre_x", 400), ("centre_y", 600), ("rayon", 400), ("orientation", 0))}
        if any(v is None for v in val.values()):
            return                                                                     # un des réglages est lié à un autre élément : on ne le change pas ici
        etat = getattr(self, "_geste_pivot", None)
        courant = (val["centre_x"], val["centre_y"], val["rayon"], val["orientation"])
        if etat is None or etat[1] != courant:                                         # nouveau geste (ou la carte a été modifiée ailleurs entre-temps)
            etat = (geo.milieu(val["centre_x"], val["centre_y"], val["rayon"], val["orientation"]), courant)
        rayon, orient = geo.rayon_orientation(etat[0][0], etat[0][1], pivot[0], pivot[1], val["orientation"])
        rayon, orient = geo.nombre(rayon, 400, 1, 10000), geo.nombre(orient, 0, -360, 360)
        for k, v in (("centre_x", pivot[0]), ("centre_y", pivot[1]), ("rayon", rayon), ("orientation", orient)):
            self.data.setval(self.card, arc[k], round(v, 1))
        self._champs_arc(arc, recharger=True)
        self._geste_pivot = (etat[0], (round(pivot[0], 1), round(pivot[1], 1), round(rayon, 1), round(orient, 1)))

    def _champs_arc(self, arc: dict, recharger: bool = False, verrou: bool | None = None, reglages=()) -> None:
        """Champs de l'onglet Style qui règlent la position de l'arc : remis à jour après un déplacement à la souris, grisés quand l'élément est verrouillé."""
        panneaux = getattr(self, "panels", None)
        cles = {a.partition(".")[2] for a in arc.values()}
        if verrou is not None:
            cles |= set(reglages)
        for fw in (panneaux.fws if panneaux else []):
            ctx = getattr(fw, "ctx", None)
            if ctx is None or ctx.id != next(iter(arc.values())).partition(".")[0] or ctx.spec.get("cle") not in cles or lien_de(fw):
                continue
            if recharger:
                fw.load(self.card)
            if verrou is not None:
                for w in (fw.widget, fw.own_label):
                    if w is not None:
                        w.setEnabled(not verrou)
                        w.setToolTip(tr("Verrouillé : déverrouillez l'élément dans l'onglet Calques pour le déplacer.") if verrou else "")

    def refresh_layers(self):
        super().refresh_layers()
        for key, cal in self.data.calques(self.card.get("type")).items():
            if cal.get("arc"):
                self._champs_arc(cal["arc"], verrou=self.is_locked(key), reglages=cal.get("verrou") or ())
