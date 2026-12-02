"""Partage d'un type personnel : export `.yacmtype`, import (identifiant conservé si libre, ressources, refus des archives douteuses)."""
import os, shutil, sys, tempfile, zipfile, json
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage
from yacm_engine.pack import Pack
from yacm_engine import types_perso as tp
from yacm_engine.graph import render_card
from yacm_engine.check import check_pack
from yacm_engine.styles import new_card

PACK = ROOT / "PACKS" / "warhammer_quest"
u1, u2, tmp = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
try:
    pk = Pack(PACK, user=u1)
    nid = tp.dupliquer(pk, "equipement", "Mon type", "mon_type")
    a = tmp / "a.png"; QImage(30, 30, QImage.Format_ARGB32).save(str(a))
    tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème", "options": [str(a)]})
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "C"})
    tp.ajouter_element(pk, nid, "ligne_table", {"nom": "L", "element": "c", "table": {"colonnes": ["x"], "lignes": [{"cle": "1", "valeurs": ["9"]}]}, "saisie": "libre"})
    fic = tp.exporter(pk, nid, tmp / "partage")
    assert fic.suffix == ".yacmtype" and zipfile.is_zipfile(fic)
    with zipfile.ZipFile(fic) as z:
        noms = z.namelist()
    assert "yacm_type.json" in noms and "type/type.json" in noms and not any("versions_types" in n for n in noms)

    # --- import sur une autre installation : identifiant neuf, mêmes éléments, ressources, rendu
    pk2 = Pack(PACK, user=u2)
    n2 = tp.importer(pk2, fic)
    assert n2 == nid and n2 in pk2.types_perso and pk2.types_perso[n2]["etat"] == "ok"
    g = pk2.types[n2]["graphe"]
    assert {"embleme", "c", "l_tab", "l"} <= set(g) and pk2.types[n2]["perso"]["importe"]["pack"] == pk.id
    assert pk2.types[n2]["graphe"]["l_tab"]["entrees"]["table"]["lignes"][0]["valeurs"] == ["9"]
    assert any(n2 in sid for sid in pk2.styles) and all(st["type"] == n2 for st in pk2.styles.values() if st["id"].startswith(n2)), "styles renumérotés"
    assert not check_pack(pk2), check_pack(pk2)
    sid = next(s for s, st in pk2.styles.items() if st.get("type") == n2 and st.get("variante"))
    img, _ = render_card(new_card(pk2, sid), pk2, scale=0.3, with_report=True)
    assert not img.isNull()
    n3 = tp.importer(pk2, fic)
    assert n3 not in (nid, n2) and n3.startswith("mon_type_"), "un second import (identifiant pris) ne remplace rien"
    # supprimé puis réimporté : même identifiant, donc les cartes d'un deck qui le citent s'ouvrent encore
    tp.supprimer(pk2, n2); pk2.reload()
    assert n2 not in pk2.types_perso
    assert tp.importer(pk2, fic) == n2 and n2 in pk2.types, "réimport : même identifiant"

    # --- archives refusées
    def zip_de(nom, contenus):
        f = tmp / nom
        with zipfile.ZipFile(f, "w") as z:
            for k, v in contenus.items():
                z.writestr(k, v)
        return f
    man = json.dumps({"format": 1, "pack": "x"})
    ok_t = json.dumps({"id": "t_abcdef", "nom": "T", "graphe": {}})
    for nom, c, mot in (("trav", {"yacm_type.json": man, "type/type.json": ok_t, "type/../evil.json": "{}"}, "non autorisé"),
                        ("exe", {"yacm_type.json": man, "type/type.json": ok_t, "type/x.exe": "x"}, "non autorisé"),
                        ("sans", {"type/type.json": ok_t}, "pas un type"),
                        ("fmt", {"yacm_type.json": json.dumps({"format": 99}), "type/type.json": ok_t}, "format"),
                        ("id", {"yacm_type.json": man, "type/type.json": json.dumps({"id": "../x", "graphe": {}})}, "invalide")):
        try:
            tp.importer(pk2, zip_de(nom + ".yacmtype", c))
            raise AssertionError(nom)
        except ValueError as e:
            assert mot in str(e), (nom, e)
    (tmp / "faux.yacmtype").write_text("pas un zip")
    try:
        tp.importer(pk2, tmp / "faux.yacmtype"); raise AssertionError
    except ValueError:
        pass
    assert not [d for d in (u2 / "types_perso").iterdir() if d.name.startswith(".import")], "pas de reste d'import"

    # --- import interrompu : le dossier orphelin n'est pas un type, et il est nettoyé au prochain import
    orphelin = u2 / "types_perso" / ".import_zzz"
    orphelin.mkdir(parents=True)
    pk2.reload()
    assert ".import_zzz" not in pk2.types_perso and not any("import_zzz" in e for e in pk2.errors)
    os.utime(orphelin, (0, 0))
    tp.importer(pk2, fic)
    assert not orphelin.exists(), "un orphelin ancien est nettoyé"
    récent = u2 / "types_perso" / ".import_recent"
    récent.mkdir()
    tp.importer(pk2, fic)
    assert récent.exists(), "un import peut-être en cours n'est pas touché"

    # --- un type réservé à un autre pack est refusé et ne laisse rien
    with zipfile.ZipFile(fic) as z:
        t = json.loads(z.read("type/type.json"))
    t["perso"]["compatible"] = {"mode": "pack", "packs": ["autre_pack"]}
    f2 = tmp / "autre.yacmtype"
    with zipfile.ZipFile(fic) as zi, zipfile.ZipFile(f2, "w") as zo:
        for i in zi.infolist():
            zo.writestr(i.filename, json.dumps(t) if i.filename == "type/type.json" else zi.read(i.filename))
    avant = set(pk2.types_perso)
    try:
        tp.importer(pk2, f2); raise AssertionError
    except ValueError as e:
        assert "ne peut pas servir" in str(e), e
    assert set(pk2.types_perso) == avant
    print("OK test_partage_type")
finally:
    for d in (u1, u2, tmp):
        shutil.rmtree(d, ignore_errors=True)
