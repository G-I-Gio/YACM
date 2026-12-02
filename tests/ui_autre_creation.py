"""Fenêtre « Ajouter un élément au type » : la case « Autre » n'est proposée que pour les listes (textes, images) ; cochée, sa réponse part avec les autres."""
import os, sys, tempfile, shutil
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.dialogs import BibliothequeDialog
from yacm_engine import recettes as rc
from yacm_engine.pack import Pack

u = Path(tempfile.mkdtemp())
try:
    pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
    d = BibliothequeDialog(rc.charger(pk))

    def choisir(rid):
        for i in range(d.arbre.topLevelItemCount()):
            fam = d.arbre.topLevelItem(i)
            for j in range(fam.childCount()):
                if fam.child(j).data(0, 0x0100) == rid:
                    d.arbre.setCurrentItem(fam.child(j))
                    return
        raise AssertionError(rid)

    def case():
        w = d._champs.get("autre")
        return w[1] if w else None

    for rid in ("texte_libre", "texte_fixe", "image_fixe", "rectangle"):
        choisir(rid)
        assert case() is None, f"{rid} : pas de choix « Autre »"
    choisir("texte_predefini")
    c = case()
    assert c is not None and not c.case.isChecked() and "texte" in c.case.text() and c.champ.text() == "Autre…"
    assert [r["libelle"] for r in d._champs["options"][1].rangees] == ["Premier choix", "Deuxième choix"]
    d._valider()
    assert d.reponses["autre"] == "", "case décochée : pas de choix « Autre »"
    choisir("texte_predefini")
    c = case(); c.case.setChecked(True); c.champ.setText("Autre chose")
    d._valider()
    assert d.reponses["autre"] == "Autre chose", d.reponses
    choisir("image_au_choix")
    c = case()
    assert c is not None and "image" in c.case.text() and c.champ.text() == "Autre…"
    choisir("texte_fixe")
    assert "texte" in d._champs and d._champs["texte"][0] == "texte"
    print("OK ui_autre_creation")
finally:
    shutil.rmtree(u, ignore_errors=True)
