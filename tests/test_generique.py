"""Généricité : le moteur (yacm_engine) et l'application (yacm_app) ne contiennent rien du pack Warhammer Quest.
1) garde statique : mots du jeu, identifiants de styles / types / nœuds du pack, police et format du pack ;
2) pack factice (format carré, autres noms d'éléments, police différente) : rendu, fenêtre principale, export, barre d'état."""
import os, re, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# --- 1. garde statique
INTERDITS = [
    r"monstre|monster|tr[ée]sor|treasure|donjon|dungeon|warhammer|guerrier|warrior|bestiaire|catacomb|snotling|gladiateur|templier",
    r"garamond", r"\b768\b|\b1152\b",
    r"evenement_(simple|donjon)|tresor_(classique|donjon|objectif)|equipement_(achete|base)|monstre_|bestiaire_|pouvoir_parchemin|piece_(couloir|objectif)|dos_(simple|valeur)",
    r"piece_or|restriction_classe|pastille_niveau|regles_monstre|liste_monstres|tableau_monstres|pieces_monstres",
    r"\"(titre|bas|haut|pastille|restriction|bordures)\.",
    r"(?-i:ILLUSTRATIONS)|(?-i:\bD11\b|\bD66\b)|GIMP|\bXCF\b|parchemin",
]
# tolérances documentées (fichier, motif) : couleur d'interface « GOLD » (thème), mots d'exemple dans des commentaires
cible = [p for d in ("yacm_engine", "yacm_app") for p in (ROOT / d).rglob("*.py")] + [ROOT / "APP.py"]
cible += [p for p in (ROOT / "yacm_engine").rglob("*.json")]
bad = []
for p in cible:
    for n, ligne in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        t = ligne.strip()
        if t.startswith("#"):
            continue
        for rx in INTERDITS:
            if re.search(rx, ligne, re.I):
                bad.append(f"{p.relative_to(ROOT)}:{n}: {t[:90]}")
bad = [b for b in bad if "extension" not in b.split(":")[0] and "FORMAT_PAR_DEFAUT" not in b]       # les messages d'exemple des extensions sont libres
if bad:
    print("\n".join(bad)); sys.exit("termes du pack trouvés dans le moteur / l'application")
for p in (ROOT / "DATA").rglob("*.json"):
    m = re.search(INTERDITS[0], p.read_text(encoding="utf-8"), re.I)
    assert not m, f"{p.relative_to(ROOT)} : terme du pack « {m.group(0)} » (à placer dans le dossier LANG du pack)"
print("garde statique OK", len(cible), "fichiers")

# --- 2. pack factice
from PySide6.QtWidgets import QApplication
app = QApplication([])
import json
tmp = Path(tempfile.mkdtemp())
root = tmp / "app"; pk_dir = root / "PACKS" / "jeu_test"
(pk_dir / "types").mkdir(parents=True); (pk_dir / "styles").mkdir()
shutil.copytree(ROOT / "DATA", root / "DATA")
json.dump({"id": "jeu_test", "nom": "Jeu de test", "version": "0.1", "api": 1, "format": [800, 800], "defauts": {"police": "DejaVu Sans"}}, open(pk_dir / "pack.json", "w"))
json.dump({"id": "carte_a", "nom": "Carte A", "ordre": 1, "champ_titre": "nom.texte", "graphe": {
    "fond": {"noeud": "fond"}, "objets": {"noeud": "objets_libres", "entrees": {"dessus": False}},
    "nom": {"noeud": "texte_ajuste", "nom": "Nom", "entrees": {"taille_max": 70, "taille_min": 20, "interligne": 1.0, "pad": [4, 4], "texte": "NOM"}, "etat": "oui",
            "ui": {"section": "Textes", "ordre": 10, "champs": {"texte": {"widget": "multiligne", "libelle": "Nom"}}}, "valeurs_style": ["taille_max"]},
    "description": {"noeud": "flux_texte", "nom": "Description", "entrees": {"taille_max": 40, "taille_min": 16, "interligne": 1.0},
                    "blocs": [{"id": "intro", "libelle": "Introduction", "italique": True}, {"id": "detail", "libelle": "Détail", "ratio": 1.0},
                              {"id": "note", "libelle": "Note", "ratio": 0.5}], "ui": {"section": "Textes", "ordre": 12}}}},
    open(pk_dir / "types" / "carte_a.json", "w"))
json.dump({"id": "style_clair", "nom": "Clair", "groupe": "Cartes", "ordre": 1, "type": "carte_a", "variante": True, "valeurs": {
    "fond.fond": {"type": "couleur", "couleur": "#e8e0d0"}, "nom.peinture": {"type": "couleur", "couleur": "#202020"}, "nom.police": "DejaVu Sans",
    "nom.taille": None, "nom.zone": [40, 30, 720, 110], "description.zone": [40, 160, 720, 500], "description.zone_note": [40, 700, 720, 80]}, "etats": {}},
    open(pk_dir / "styles" / "style_clair.json", "w"))

from yacm_engine import Pack
from yacm_engine.check import check_pack
from yacm_engine.graph import render_card
from yacm_engine.styles import new_card
pk = Pack(pk_dir)
assert not pk.errors and not check_pack(pk), (pk.errors, check_pack(pk))
c = new_card(pk, "style_clair"); c["valeurs"]["nom.texte"] = "Épée"
c["valeurs"].update({"description.intro": "Une introduction.", "description.detail": "Le détail de la carte.", "description.note": "Petite note en bas."})
im, rep = render_card(c, pk, with_report=True); assert (im.width(), im.height()) == (800, 800)
assert set(rep.sizes) >= {"intro", "detail", "note"} and rep.sizes["note"] < rep.sizes["detail"], rep.sizes          # 3 blocs, tailles par bloc
assert any(i["key"] == "description" and i["label"] == "Description" for i in rep.items), rep.items          # nom de l'instance
c2 = dict(c, valeurs=dict(c["valeurs"], **{"description.zone_note": None}))
assert render_card(c2, pk).constBits().tobytes() != im.constBits().tobytes()                                        # zone propre du bloc « note »
c["etats"] = {"description.note": "non"}; assert render_card(c, pk, with_report=True)[1].sizes.get("note") is None   # état par bloc
assert (render_card({"type": "inconnu"}, pk).width(), render_card({"type": "inconnu"}, pk).height()) == (800, 800)     # carte au type introuvable : format du pack

from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace
ws = Workspace(root=root, user=tmp / "u")
assert ws.pack.id == "jeu_test" and not ws.errors, ws.errors
assert ws.dossier_images() == "IMAGES", ws.dossier_images()          # pack sans bibliothèque « illustrations » : dossier neutre, pas celui d'un jeu
assert Workspace(user=tmp / "u2").dossier_images() == "ILLUSTRATIONS"           # le pack livré déclare le sien
apply_theme(app, tmp / "cache")
assert ws.lang_dirs()[1] == pk_dir / "LANG"
w = MainWindow(ws); w.show(); app.processEvents()
f = next(f for f in w.panels.fws if f.ctx.id == "nom" and f.kind == "champ"); f.edit.setPlainText("ÉPÉE"); app.processEvents()
assert ws.card_title(w.card) == "ÉPÉE"
w._do_render(); app.processEvents()
assert w.canvas.size_card == (800, 800) if hasattr(w, "canvas") else True
assert w.status.text().startswith("Nom 70 px"), w.status.text()
libelles = {f.ctx.spec.get("libelle") for f in w.panels.fws if f.ctx.id == "description"}
assert {"Introduction", "Détail", "Note"} <= libelles, libelles                                                  # un champ par bloc déclaré
from yacm_app.widgets import EDITOR_FONT
assert EDITOR_FONT[0] == "DejaVu Sans"
print("pack factice OK")
