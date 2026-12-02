"""Workspace : packs installés / importés, fichiers .yacmcard/.yacmdeck, pack embarqué (installé, absent, autre version)."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_app.workspace import Workspace  # noqa: E402
from yacm_engine import fichiers  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
infos = ws.pack_infos()
assert [i["id"] for i in infos] == ["warhammer_quest"] and not infos[0]["erreurs"], infos
print("fiche :", {k: infos[0][k] for k in ("nom", "version", "types", "styles", "format")})

# carte enregistrée en zip dans un deck ; copie avec pack minimal
ws.open_project(ws.create_project("D1").name)
c = ws.new_card("evenement_donjon")
ws.set_card_title(c, "HELLO")
ws.save_card(c, ws.project / "a.yacmcard")
assert fichiers.est_conteneur(ws.project / "a.yacmcard")
assert ws.card_title(ws.load_card(ws.project / "a.yacmcard")) == "HELLO"
ws.write_copy(c, tmp / "copie_min.yacmcard", "minimal")
ws.write_copy(c, tmp / "copie_none.yacmcard", "aucun")
print("statut (installé) :", ws.check_file(tmp / "copie_min.yacmcard")["statut"])

# deck en fichier, aller-retour
ws.export_deck_file(tmp / "d1.yacmdeck", "complet")
ws2 = Workspace(user=tmp / "u2")
chk = ws2.check_file(tmp / "d1.yacmdeck")
assert chk["statut"] == "installe" and chk["niveau"] == "complet" and chk["code"], chk
folder = ws2.import_deck_file(tmp / "d1.yacmdeck")
ws2.open_project(folder.name)
assert [ws2.card_title(ws2.load_card(f)) for f in ws2.card_files()] == ["HELLO"]

# pack absent mais embarqué : on utilise l'embarqué, puis on l'installe
fake = tmp / "fake_root"
shutil.copytree(ROOT / "PACKS", fake / "PACKS")
shutil.rmtree(fake / "PACKS" / "warhammer_quest")
(fake / "DATA").mkdir()
ws3 = Workspace(root=fake, user=tmp / "u3")
assert ws3.pack is None
chk = ws3.check_file(tmp / "copie_min.yacmcard")
assert chk["statut"] == "embarque" and chk["code"], chk
ws3.use_file_pack(tmp / "copie_min.yacmcard", "embarque")
assert ws3.pack.id == "warhammer_quest" and ws3.embedded_from is not None and set(ws3.types) == {"evenement"}
card = ws3.load_card(tmp / "copie_min.yacmcard")
assert ws3.card_title(card) == "HELLO"
pid = ws3.install_embedded()
assert pid == "warhammer_quest" and ws3.embedded_from is None and (tmp / "u3" / "PACKS" / pid / "pack.json").exists()
print("installé depuis le fichier :", pid, "— types :", list(ws3.types))

# pack absent, rien d'embarqué
ws4 = Workspace(root=fake, user=tmp / "u4")
assert ws4.check_file(tmp / "copie_none.yacmcard")["statut"] == "absent"

# autre version installée
other = tmp / "u5" / "PACKS" / "warhammer_quest"
shutil.copytree(ROOT / "PACKS" / "warhammer_quest", other)
m = json.loads((other / "pack.json").read_text(encoding="utf-8"))
m["version"] = "9.9.9"
(other / "pack.json").write_text(json.dumps(m), encoding="utf-8")
ws5 = Workspace(user=tmp / "u5")
assert ws5.check_file(tmp / "copie_min.yacmcard")["statut"] == "autre_version"
assert ws5.check_file(tmp / "copie_none.yacmcard")["statut"] == "version_seule"

# import d'un pack tiers (dossier et zip), refus des doublons
third = tmp / "tiers"
shutil.copytree(ROOT / "PACKS" / "warhammer_quest", third)
m = json.loads((third / "pack.json").read_text(encoding="utf-8"))
m.update(id="autre_jeu", nom="Autre jeu")
(third / "pack.json").write_text(json.dumps(m), encoding="utf-8")
assert ws.install_pack(third) == "autre_jeu"
try:
    ws.install_pack(third)
    raise SystemExit("doublon accepté")
except FileExistsError:
    pass
shutil.make_archive(str(tmp / "tiers"), "zip", third)
assert ws.install_pack(tmp / "tiers.zip", replace=True) == "autre_jeu"
assert {i["id"] for i in ws.pack_infos()} == {"warhammer_quest", "autre_jeu"}
# migration de l'ancien dossier d'ajouts
old = tmp / "u6" / "PACKS" / "warhammer_quest" / "images" / "ILLUSTRATIONS"
old.mkdir(parents=True)
(old / "x.png").write_bytes(b"")
ws6 = Workspace(user=tmp / "u6")
assert (tmp / "u6" / "DONNEES" / "warhammer_quest" / "images" / "ILLUSTRATIONS" / "x.png").exists()
print("OK")
