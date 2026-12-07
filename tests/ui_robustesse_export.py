"""Robustesse de l'export et des réglages lus dans des fichiers (audit du 07/12/2026) : section `export` de pack.json, deck.json, réglages d'impression
et historique de config.json mal formés (types faux, `Infinity`, `NaN`) ne font jamais échouer l'ouverture des fenêtres ni le calcul des pages."""
import json, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app import deck
from yacm_app.workspace import Workspace
from yacm_app.dialogs.export import ExportDialog
from yacm_app.dialog_impression import ImpressionDialog
from yacm_engine import check, deck_valide, impression as imp, nommage, reglages_impression, section_export

INF, NAN = float("inf"), float("nan")

# 1. section « export » de pack.json : jamais d'exception, valeurs par défaut, avertissements pour l'auteur
for m in ({"export": "x"}, {"export": [1]}, {"export": {"profils": "x", "impression": [], "nommage": 5, "profil_defaut": []}},
          {"export": {"profils": [None, 3, {"id": 5}, {"id": "a", "max_px": INF, "grille": [INF, 2]}], "impression": {"taille_mm": [INF, 5], "dpi": INF,
           "fond_perdu_mm": INF, "bord_blanc_mm": INF, "rayon_coin_mm": NAN, "visuel_rayon_mm": INF}}}):
    pk = NS(manifest=m, format=(750, 1050))
    ids = [p["id"] for p in deck.profils_export(pk)]
    assert ids[:2] == ["libre", "tts"], ids
    assert deck.profil_defaut(pk, {"profil": []}) == "tts"
    p = imp.parametres(pk)
    assert p["dpi"] == 300 and p["fond_perdu_mm"] == imp.FOND_PERDU_MM_DEFAUT and p["bord_blanc_mm"] == 0.0, p
    assert nommage.modele_du_pack(pk) == nommage.MODELE_DEFAUT
    assert section_export.erreurs(m), m
    imp.verifier_taille(imp.plan((750, 1050), p["taille_mm"], p["fond_perdu_mm"], p["dpi"], p["bord_blanc_mm"]))
assert section_export.erreurs({}) == [] and section_export.erreurs({"export": {"profils": []}}) == []
from yacm_engine.pack import Pack
pk_reel = Pack(Path(__file__).resolve().parent.parent / "PACKS" / "warhammer_quest")
assert not any("export" in e for e in check.check_pack(pk_reel))                         # le pack livré n'a aucun avertissement d'export
pk_reel.manifest["export"] = {"profils": "x"}
assert any("export.profils" in e for e in check.check_pack(pk_reel))                    # le contrôleur signale la section mal formée

# 2. plan : taille, format ou résolution nuls = erreur claire, pas de division par zéro
for args in (((750, 1050), (0, 88), 3, 300), ((0, 0), (63, 88), 3, 300), ((750, 1050), (63, 88), 3, 0), ((750, 1050), (INF, 88), 3, 300)):
    try:
        imp.plan(*args); raise SystemExit(f"plan accepté : {args}")
    except ValueError:
        pass

# 3. deck.json : sections « grille » et « export » de mauvais type -> la fenêtre d'export s'ouvre avec les valeurs par défaut
tmp = Path(tempfile.mkdtemp())
ws = Workspace(root=Path(__file__).resolve().parent.parent, user=tmp)
ws.create_project("Essai")
ws.open_project([p for p in (tmp / "PROJETS").iterdir() if p.is_dir()][0].name)
f = ws.project / "deck.json"
for contenu in ({"grille": "x"}, {"grille": {"lignes": "x", "colonnes": None}}, {"grille": {"lignes": INF, "colonnes": -3, "fond": [1]}}, {"export": [1]},
                {"export": {"echelle": "x", "nommage": [], "dossier": 5, "nom_planche": 3, "carte": "oui"}}, {"grille": {"profil": []}}, {"ordre": "x"}):
    f.write_text(json.dumps(contenu), encoding="utf-8")
    d = ws.deck()
    assert 1 <= d["grille"]["lignes"] <= 30 and 1 <= d["grille"]["colonnes"] <= 30 and isinstance(d["grille"]["fond"], str) and isinstance(d["ordre"], list), contenu
    dlg = ExportDialog(ws, [], {}, "x")
    dlg._update()
    dlg.deleteLater(); app.processEvents()
assert deck_valide.normaliser({"grille": {"lignes": 12, "colonnes": 4}}, ws.DECK_DEFAULT)["grille"]["lignes"] == 12          # un deck valide reste tel quel
assert "export" not in deck_valide.normaliser({}, ws.DECK_DEFAULT)

# 4. réglages d'impression de config.json : types faux ou non finis retirés, la fenêtre s'ouvre
assert reglages_impression.nettoyer("x") == {} and reglages_impression.nettoyer({"dpi": "x", "marge_mm": INF, "taille_mm": [1], "coins": 3}) == {}
assert reglages_impression.nettoyer({"dpi": 600, "taille_mm": [63, 88], "bord_blanc_mm": [1, 2, 3, 4], "dos_projet": None}) == \
    {"dpi": 600, "taille_mm": [63, 88], "bord_blanc_mm": [1, 2, 3, 4], "dos_projet": None}
for cfg in ("x", {"dpi": "x", "taille_mm": "ab", "fond_perdu_mm": [], "page_mm": 3, "format": [], "dos_projet": 5, "couleur": 5, "marge_mm": INF},
            {"dpi": INF, "taille_mm": [INF, INF], "fond_perdu_mm": INF, "page_mm": [INF, 5], "calage_mm": [INF, INF]}):
    (tmp / "config.json").write_text(json.dumps({"impression": cfg}), encoding="utf-8")
    dlg = ImpressionDialog(ws)
    dlg._rafraichir_apercu()
    dlg.deleteLater(); app.processEvents()

# 5. historique : entrées mal formées ignorées, ni plantage au démarrage ni à l'ajout
for brut in ("x", [1, None, "a", {"id": 3}, {"type": "projet"}, {"type": "projet", "id": ["x"]}]):
    (tmp / "config.json").write_text(json.dumps({"recents": brut}), encoding="utf-8")
    assert ws.recents() == []
    ws.add_recent("projet", "essai", "Essai")
    assert [r["id"] for r in ws.config()["recents"]] == ["essai"]
print("OK robustesse export")
