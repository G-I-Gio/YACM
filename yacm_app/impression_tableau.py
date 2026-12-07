"""Tableau des cartes de la fenêtre « Export impression » : miniature, nom, dos, inclusion, quantité (une ligne par carte)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QSpinBox, QWidget

from yacm_engine.i18n import tr

from . import dos_impression as di


def remplir_tableau(dlg, ap: dict, quant: dict) -> None:
    """Refait le tableau de `dlg` (ImpressionDialog) : `ap` = appariement proposé (`dos_impression.apparier`), `quant` = quantités enregistrées."""
    dlg.table.setRowCount(0)
    dlg.table.setRowCount(len(dlg.cartes))
    for i, p in enumerate(dlg.cartes):
        lab = QLabel()
        lab.setAlignment(Qt.AlignCenter)
        lab.setPixmap(dlg._miniature(p))
        dlg.table.setCellWidget(i, 0, lab)
        nom = QLabel(dlg._titre(p))
        nom.setContentsMargins(6, 0, 0, 0)
        nom.setToolTip(p.name)
        dlg.table.setCellWidget(i, 1, nom)
        cb = QComboBox()
        cb.addItem(tr("Sans dos"), None)
        cb.addItem(tr("Identique au recto"), di.RECTO)
        for j, dos in enumerate(dlg.dos):
            cb.addItem(dos["nom"], j)
        cb.setCurrentIndex(0 if ap["dos"][i] is None else cb.findData(ap["dos"][i]))
        cb.currentIndexChanged.connect(dlg._reglage)
        dlg.table.setCellWidget(i, 2, cb)
        ck = QCheckBox()
        ck.setChecked(True)
        ck.toggled.connect(dlg._reglage)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(ck, 0, Qt.AlignCenter)
        w.ck = ck
        dlg.table.setCellWidget(i, 3, w)
        sp = QSpinBox()
        sp.setRange(0, di.QUANTITE_MAX)
        sp.setValue(quant.get(p.name, 1))
        sp.valueChanged.connect(dlg._reglage)
        dlg.table.setCellWidget(i, 4, sp)
