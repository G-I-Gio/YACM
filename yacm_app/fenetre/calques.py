"""Liste des calques et panneau de propriétés."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem
from yacm_engine.i18n import tr
from yacm_engine import ordre


class CalquesMixin:
    """Liste des calques et panneau de propriétés."""

    # ================================================================== sélection / calques
    def select(self, key, rebuild_layers=True):
        if key and "#" in key:                                    # poignée d'un bloc d'un conteneur (« instance#bloc ») : on sélectionne le conteneur, le bloc est mis en évidence
            instance, bloc = key.split("#", 1)
            self.select(instance, rebuild_layers)
            self.preview.sel = key
            self.preview.update()
            for fw in self.panels.fws:
                if getattr(fw.ctx, "id", None) == instance and hasattr(fw, "focus_bloc"):
                    fw.focus_bloc(bloc)
            return
        self.sel = key
        self.preview.sel = key
        self.preview.update()
        if rebuild_layers:
            self.refresh_layers()
        self.refresh_props()

    def _calque_nom(self, key: str) -> str:
        return self._layer_name(key)

    def _layer_tokens(self) -> list[str]:
        """Calques listés, du fond vers le dessus (ordre réel de dessin) : objets libres et tous les calques du modèle
        qui dessinent (fond et bordures compris) et sont actifs."""
        t = self.data.type_of(self.card.get("type"))
        seq, _ = ordre.sequence(self.data.pack, self.card, t)
        ids = {o["id"] for o in self.objs()}
        out = []
        for tok in seq:
            if tok.startswith(ordre.OBJ):
                if tok[len(ordre.OBJ):] in ids:
                    out.append(tok)
                continue
            inst = (t.get("graphe") or {}).get(tok) or {}
            node = self.data.pack.node_of(inst)
            if node is None or node.spec.get("dessine", True) is False:
                continue
            if self.data.calque_visible(self.card, tok):
                out.append(tok)
        return out

    def _layer_name(self, key: str) -> str:
        cal = self.data.calques(self.card.get("type")).get(key)
        if cal:
            return tr(cal["nom"])
        inst = (self.data.type_of(self.card.get("type")).get("graphe") or {}).get(key) or {}
        node = self.data.pack.node_of(inst)
        return tr(inst.get("calque_nom") or inst.get("nom") or (node.nom if node else key))

    def refresh_layers(self):
        self.layers.blockSignals(True)
        self.layers.clear()
        lock = lambda k: "🔒 " if self.is_locked(k) else "    "
        for k in reversed(self._layer_tokens()):          # du dessus vers le dessous
            if k.startswith(ordre.OBJ):
                o = self.obj(k[len(ordre.OBJ):])
                ico = "🖼" if o["kind"] == "image" else "🅣"
                it = QListWidgetItem(f"{lock(k)}{ico}  {o.get('nom') or o['id']}" + ("" if o.get("visible", True) else tr("   (masqué)")))
            else:
                it = QListWidgetItem(f"{lock(k)}▭  {self._layer_name(k)}")
            it.setData(Qt.UserRole, k)
            self.layers.addItem(it)
        for i in range(self.layers.count()):
            if self.layers.item(i).data(Qt.UserRole) == self.sel:
                self.layers.setCurrentRow(i)
        self.b_reset_ordre.setVisible(bool(self.card.get("ordre")) and ordre.sequence(
            self.data.pack, self.card, self.data.type_of(self.card.get("type")))[1])
        self.layers.blockSignals(False)

    def _layer_clicked(self, cur, _prev):
        if cur is not None and cur.data(Qt.UserRole) != self.sel:
            self.select(cur.data(Qt.UserRole), rebuild_layers=False)

    def _edit_requested(self, key):
        self.tabs.setCurrentIndex(2 if key.startswith("obj:") else 0)

    def refresh_props(self):
        self._pl = True
        key = self.sel
        g = self.geom_of(key) if key else None
        fixe = g is None and bool(key) and key in self._layer_tokens()      # calque sans position (fond, bordure…) : verrou et ordre seulement
        self.sec_props.setEnabled(g is not None or fixe)
        if fixe:
            locked = self.is_locked(key)
            self.lbl_sel.setText(f"<b>{self._layer_name(key)}</b>")
            self.chk_lock.setChecked(locked)
            for sp in (self.sp_x, self.sp_y, self.sp_w, self.sp_h, self.sp_rot):
                sp.setEnabled(False)
            for w_ in (self.grp_obj, self.grp_txt, self.chk_visible, self.b_reset_pos, self.b_change_img):
                w_.setVisible(False)
            self.b_rm90.setEnabled(False)
            self.b_rp90.setEnabled(False)
            for b in (self.b_dup, self.b_del):
                b.setEnabled(False)
            self.b_up.setEnabled(True)
            self.b_down.setEnabled(True)
            self._pl = False
            return
        if g is None:
            self.sel = None
            self.lbl_sel.setText(tr("Cliquez un élément sur la carte ou dans la liste."))
            for w in (self.grp_obj, self.grp_txt, self.chk_visible, self.b_reset_pos):
                w.setVisible(False)
            self._pl = False
            for b in (self.b_dup, self.b_del, self.b_up, self.b_down):
                b.setEnabled(False)
            return
        cx, cy, w, h, rot = g
        o = self.sel_obj()
        locked = self.is_locked(key)
        self.lbl_sel.setText(f"<b>{o.get('nom') or o['id']}</b>" if o else f"<b>{tr(self._calque_nom(key))}</b>")
        self.chk_lock.setChecked(locked)
        for sp, v in ((self.sp_x, cx - w / 2), (self.sp_y, cy - h / 2), (self.sp_w, w), (self.sp_h, h), (self.sp_rot, rot)):
            sp.blockSignals(True)
            sp.setValue(round(v))
            sp.blockSignals(False)
            sp.setEnabled(not locked)
        is_img = bool(o and o["kind"] == "image")
        fixed = bool(not o and not self.data.calques(self.card.get("type")).get(key, {}).get("redimensionnable", True))
        self.sp_h.setEnabled(not locked and not is_img and not fixed)
        self.sp_w.setEnabled(not locked and not fixed)
        rotatable = self._rotatable(key)
        self.sp_rot.setEnabled(not locked and rotatable)
        self.b_rm90.setEnabled(not locked and rotatable)
        self.b_rp90.setEnabled(not locked and rotatable)
        self.b_reset_pos.setVisible(o is None)
        self.chk_visible.setVisible(o is not None)
        self.grp_obj.setVisible(o is not None)
        self.grp_txt.setVisible(bool(o and o["kind"] == "texte"))
        self.b_change_img.setVisible(is_img)
        for b in (self.b_dup, self.b_del):
            b.setEnabled(o is not None)
        self.b_up.setEnabled(True)
        self.b_down.setEnabled(True)
        if o:
            self.chk_visible.setChecked(o.get("visible", True))
            self.chk_dessus.setChecked(o.get("dessus", o["kind"] == "texte"))
            self.chk_contour.setChecked(o.get("contour", False))
            self.sp_marge.setValue(int(o.get("marge", 16)))
            i = self.cb_contour_mode.findData(o.get("contour_mode", "auto"))
            self.cb_contour_mode.setCurrentIndex(max(0, i))
            self.cb_contour_mode.setEnabled(self.chk_contour.isChecked())
            if o["kind"] == "texte":
                self.o_text.set_markup(o.get("markup", ""))
                self.o_font.set_family(o.get("police") or self.data.pack.police_defaut)
                self.o_auto.setChecked(not o.get("taille"))
                self.o_size.setEnabled(bool(o.get("taille")))
                self.o_size.setValue(int(o.get("taille") or 40))
                self.o_paint.set_value(o.get("couleur"))
                self.o_align.setCurrentIndex(max(0, self.o_align.findData(o.get("align", "center"))))
                self.o_evite.setChecked(bool(o.get("evite")))
                cad = o.get("cadre") or {}
                self.o_cadre.setChecked(bool(cad.get("actif")))
                self.o_cadre_ep.setValue(int(cad.get("epaisseur", 3)))
                self.o_fond.setChecked(bool(cad.get("fond")))
                self.o_rayon.setValue(int(cad.get("rayon", 0)))
        self._pl = False
