"""Fenêtre « Profils d'impression » : dupliquer, renommer, supprimer, exporter et importer des `.yacmprofil`, refus expliqués, fichiers hostiles."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox
app = QApplication([])
from yacm_app.dialogs import ProfilsPdfDialog
from yacm_app.workspace import Workspace
QMessageBox.information = staticmethod(lambda *a, **k: 0)
QMessageBox.warning = staticmethod(lambda *a, **k: 0)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
d = ProfilsPdfDialog(ws); d.show(); app.processEvents()


def choisir(pid):
    for i in range(d.liste.count()):
        if d.liste.item(i).data(0x100) == pid:
            d.liste.setCurrentRow(i); return
    raise AssertionError(pid)


# profil du pack : verrouillé, duplicable, exportable ; renommer et supprimer refusés avec une raison
choisir("wq_papier")
assert not d.boutons["renommer"].isEnabled() and not d.boutons["supprimer"].isEnabled()
assert d.boutons["dupliquer"].isEnabled() and d.boutons["exporter"].isEnabled()
assert "dupliquez" in d.raison.text(), d.raison.text()
d.agir("dupliquer")
mes = [p for p in ws.profils_pdf().values() if p["_origine"] == "USERDATA"]
assert len(mes) == 1 and mes[0]["nom"].endswith("(copie)"), mes
pid = mes[0]["id"]
# renommer et supprimer : possibles sur le mien
choisir(pid)
assert d.boutons["renommer"].isEnabled() and d.boutons["supprimer"].isEnabled()
QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon profil", True))
d.agir("renommer")
assert ws.profils_pdf()[pid]["nom"] == "Mon profil" and ws.profils_pdf()[pid]["sections"] == mes[0]["sections"]
# export puis import : aller-retour sans identifiant ni chemin dans le fichier
sortie = tmp / "mon.yacmprofil"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
choisir(pid); d.agir("exporter")
brut = json.loads(sortie.read_text(encoding="utf-8"))
assert set(brut) == {"format", "genre", "nom", "ordre", "sections"} and brut["nom"] == "Mon profil", brut
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([str(sortie)], ""))
d.agir("importer")
assert len([p for p in ws.profils_pdf().values() if p["_origine"] == "USERDATA"]) == 2
# export de plusieurs profils cochés : un fichier chacun dans le dossier choisi
dossier = tmp / "sortie"; dossier.mkdir()
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(dossier))
d.tout_cocher(True); d.agir("exporter")
assert len(list(dossier.glob("*.yacmprofil"))) == len(ws.profils_pdf())
d.tout_cocher(False)
# suppression des miens seulement (case cochée sur un profil du pack : ignorée)
d.tout_cocher(True); d.agir("supprimer"); d.tout_cocher(False)
assert [p["_origine"] for p in ws.profils_pdf().values()] == ["DATA"], list(ws.profils_pdf().values())
# fichiers hostiles : refusés avec un message, rien n'est ajouté, pas d'exception
hostiles = {"cassé.yacmprofil": "{pas du json", "gros.yacmprofil": '{"x": "' + "a" * 300_000 + '"}', "vide.yacmprofil": "{}", "liste.yacmprofil": "[1, 2]",
            "nan.yacmprofil": '{"nom": "x", "sections": {"carte": {"dpi": Infinity, "taille_mm": [NaN, 90]}}}',
            "autre.yacmprofil": '{"genre": "png", "nom": "x", "sections": {"carte": {"dpi": 300}}}',
            "id.yacmprofil": '{"id": "../../evil", "nom": "y", "sections": {"carte": {"dpi": 300}}}'}
for nom, texte in hostiles.items():
    (tmp / nom).write_text(texte, encoding="utf-8")
avant = len(ws.profils_pdf())
for nom in hostiles:
    try:
        ws.importer_profil_pdf(tmp / nom)
    except ValueError:
        pass
nouveaux = [p for p in ws.profils_pdf().values() if p["_origine"] == "USERDATA"]
assert len(nouveaux) == 1 and nouveaux[0]["nom"] == "y" and nouveaux[0]["sections"] == {"carte": {"dpi": 300}}, nouveaux     # seul le dernier est valable
assert ".." not in nouveaux[0]["id"] and all(p.parent == ws._dossier_profils() for p in ws._dossier_profils().glob("*.json"))
assert not (tmp.parent / "evil.json").exists()
# un pack qui interdit l'ajout : importer et dupliquer refusés, expliqués
ws.pack.manifest.setdefault("export", {})["pdf"] = {"profil_defaut": "wq_papier", "ajouter": False}
d.remplir(); choisir("wq_papier")
assert not d.boutons["importer"].isEnabled() and not d.boutons["dupliquer"].isEnabled() and "n'autorise pas" in d.raison.text(), d.raison.text()
try:
    ws.importer_profil_pdf(sortie); raise AssertionError("import permis")
except PermissionError:
    pass
d.close(); d.deleteLater(); app.processEvents()
print("OK profils gestion lot 4")
