"""Rendu de l'aperçu et avertissements."""
from __future__ import annotations

import time
from PySide6.QtWidgets import QMessageBox
from yacm_engine.i18n import tr
from ..diagnostic import perf
from ..couleurs_ui import AVERTISSEMENT
from yacm_engine import render_card


class RenduMixin:
    """Rendu de l'aperçu et avertissements."""

    # ================================================================== rendu
    def schedule_render(self):
        """Au plus un rendu toutes les ~12 ms, MÊME pendant un déplacement continu (le minuteur n'est pas relancé à chaque
        mouvement : sinon, tant que la souris bouge, aucun rendu n'a lieu et l'aperçu gèle)."""
        if not self.render_timer.isActive():
            self.render_timer.start()

    def _do_render(self):
        self._hist_flush()
        low = self._lowres                                  # pendant un glissement : résolution réduite seulement si le plein rendu est lent, plein rendu au lâcher
        t0 = time.perf_counter()
        t_plein = getattr(self, "_t_plein", 0.0)
        echelle = (0.5 if t_plein > 0.15 else 0.75 if t_plein > 0.06 else 1.0) if low else 1.0
        img, rep = render_card(self.card, self.data.pack, scale=echelle, with_report=True)
        t1 = time.perf_counter()
        if echelle == 1.0:
            self._t_plein = t1 - t0
        low = low and echelle < 1.0
        self.report = rep
        self.preview.set_state(img, rep.items, self.sel, self.locks(), size=self.data.format_of(self.card.get("type")), marge=rep.marge)
        t2 = time.perf_counter()
        perf.compter("rendu de la carte", (t2 - t0) * 1000)
        perf.image_lente((t2 - t0) * 1000, rendu=f"{(t1 - t0) * 1000:.0f}", mise_en_place=f"{(t2 - t1) * 1000:.0f}", echelle=echelle, carte=f"{img.width()}x{img.height()}",
                         elements=len(rep.items), apercu=f"{self.preview.width()}x{self.preview.height()}")
        if low:
            return
        # tailles automatiques affichées dans les compteurs
        self._loading = True
        self.panels.show_sizes(rep.sizes)
        self._loading = False
        self._update_style_label()
        if rep.warnings:
            self._flash("⚠  " + " · ".join(rep.warnings), warn=True)
        else:
            noms = self._noms_tailles(self.card.get("type"))
            parts = [f"{noms.get(k, k)} {v} px" for k, v in rep.sizes.items()]
            self._flash("  ·  ".join(parts) + "      —  " + (tr("modifié") if self.dirty else tr("enregistré")))

    def _noms_tailles(self, type_id) -> dict:
        """{clé de taille automatique: libellé} déduit du pack : nom de l'instance, ou libellé de l'entrée liée à un sous-élément."""
        noms = {}
        for inst in self.data.instances(type_id):
            noms[inst["id"]] = tr(inst["nom"])
            for sp in inst["node"].entrees.values():
                if sp.get("element") and sp.get("libelle"):
                    noms[sp["element"]] = tr(sp["libelle"])
        return noms

    def _flash(self, msg: str, warn=False):
        self.status.setText(msg)
        self.status.setStyleSheet(f"color:{AVERTISSEMENT};" if warn else "")

    # ================================================================== galerie
    def _show_warnings(self):
        """Messages accumulés par l'espace de travail (ex. deck.json illisible sauvegardé)."""
        msgs, self.data.avertissements = list(self.data.avertissements), []
        if msgs:
            QMessageBox.warning(self, "YACM", "\n\n".join(msgs))
