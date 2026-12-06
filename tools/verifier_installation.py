"""Test d'installation de YACM : vérifie sur la machine de l'utilisateur que tout fonctionne (lancé par TESTER_INSTALLATION.bat).

Contrôles : versions (application, Python, Qt, système) · packs et polices · rendu de 8 cartes d'un vrai deck comparé à des images de référence
(Qt seul, pas de Pillow) · enregistrement et relecture d'un deck · dossier de données (USERDATA) · espace disque · export PDF.
Chaque contrôle est « OK », « ATTENTION » (différence légère, à signaler) ou « ÉCHEC ». Un rapport texte est écrit dans USERDATA/RAPPORT_INSTALLATION.txt.
Code de sortie : 0 si aucun échec, 1 sinon.   Options : --rapport CHEMIN (autre fichier), --maj-refs (régénère les références ; réservé au développement)."""
import json, os, platform, shutil, sys, tempfile, time, traceback, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECK = ROOT / "exemples" / "installation" / "deck_reel_allege.yacmdeck"
REFS = ROOT / "exemples" / "installation" / "ref_deck_reel"
TAILLE = (192, 303)                                   # taille de comparaison (même rapport que la carte, 780×1230)
STRICT_MOYEN, STRICT_FORTS = 1.5, 0.005                 # tolérance du test de développement (même moteur de rendu que les références)
OK_MOYEN, OK_FORTS = 2.5, 0.025                       # écart moyen par canal (0-255) / part de pixels très différents : en dessous = OK (lissage de texte propre à Windows : jusqu'à 2,2 / 1,8 % mesurés)
ATT_MOYEN, ATT_FORTS = 5.0, 0.05                      # au-dessus = ÉCHEC, entre les deux = ATTENTION
SEUIL_FORT = 48
ESPACE_MIN_MO = 500
FORMAT_PACK = json.loads((ROOT / "PACKS" / "warhammer_quest" / "pack.json").read_text(encoding="utf-8"))["format"]


# --------------------------------------------------------------------------- comparaison d'images (Qt seul)
def reduire(q):
    """Image Qt réduite à la taille de comparaison (même méthode partout : références et mesures)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    return q.scaled(TAILLE[0], TAILLE[1], Qt.IgnoreAspectRatio, Qt.SmoothTransformation).convertToFormat(QImage.Format_RGB32)


def ecart(a, b):
    """(écart moyen par canal 0-255, part de pixels dont un canal diffère de plus de SEUIL_FORT) entre deux images de même taille."""
    from PySide6.QtGui import QImage
    a, b = a.convertToFormat(QImage.Format_RGB32), b.convertToFormat(QImage.Format_RGB32)
    assert a.size() == b.size(), (a.size(), b.size())
    n = a.width() * a.height()
    da, db = bytes(a.constBits())[: n * 4], bytes(b.constBits())[: n * 4]     # RGB32 : 4 octets par pixel, pas de remplissage de ligne
    somme = forts = 0
    for i in range(0, n * 4, 4):
        m = 0
        for k in (0, 1, 2):
            d = abs(da[i + k] - db[i + k])
            somme += d
            if d > m:
                m = d
        if m > SEUIL_FORT:
            forts += 1
    return somme / (n * 3), forts / n


def verdict_ecart(moy, forts):
    if moy <= OK_MOYEN and forts <= OK_FORTS:
        return "OK"
    return "ATTENTION" if moy <= ATT_MOYEN and forts <= ATT_FORTS else "ÉCHEC"


def rendre_deck(deck=DECK):
    """Rend chaque carte du deck (pack du dépôt + ressources embarquées). Produit (nom, image de la carte, avertissements) ; les cartes faites pour un ancien format du pack sont étirées (voir changement_format)."""
    from yacm_engine import changement_format
    from yacm_engine.pack import Pack
    from yacm_engine.graph import render_card
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(deck) as z:
        z.extractall(tmp)
        c = json.load(open(Path(tmp) / "contenu.json", encoding="utf-8"))
        pk = Pack(ROOT / "PACKS" / c["pack"]["id"])
        changement_format.adapter(c, pk)
        pk.set_layers([Path(tmp) / "pack"])
        for nom, carte in sorted(c["cartes"].items()):
            img, rep = render_card(carte, pk, with_report=True)
            yield nom, img, list(rep.warnings)


# --------------------------------------------------------------------------- rapport
class Rapport:
    def __init__(self):
        self.lignes = []
        self.compte = {"OK": 0, "ATTENTION": 0, "ÉCHEC": 0}

    def ecrire(self, texte=""):
        self.lignes.append(texte)
        print(texte, flush=True)

    def point(self, etat, titre, detail=""):
        self.compte[etat] += 1
        self.ecrire(f"[{etat:^9}] {titre}" + (f" — {detail}" if detail else ""))

    def controle(self, titre, fonction):
        """Exécute un contrôle ; une exception devient un échec lisible (jamais un plantage du script)."""
        try:
            r = fonction()
            etat, detail = r if isinstance(r, tuple) else ("OK", r or "")
        except Exception as exc:                          # noqa: BLE001 — le but est justement de tout attraper et de le dire
            etat, detail = "ÉCHEC", f"{type(exc).__name__}: {exc}"
            self.lignes.append(traceback.format_exc())
        self.point(etat, titre, detail)


# --------------------------------------------------------------------------- contrôles
def c_versions(rap):
    from yacm_app.version import version
    import PySide6
    from PySide6 import QtCore
    rap.ecrire(f"Application : {version()}   |   Python {platform.python_version()} ({platform.architecture()[0]})   |   PySide6 {PySide6.__version__} (Qt {QtCore.qVersion()})")
    rap.ecrire(f"Système : {platform.platform()}   |   dossier : {ROOT}")
    if sys.version_info < (3, 10):
        return "ÉCHEC", f"Python {platform.python_version()} trop ancien (3.10 minimum)"
    return f"Python {platform.python_version()}, Qt {QtCore.qVersion()}"


def c_packs(rap):
    from yacm_engine.pack import Pack
    from yacm_engine.check import check_pack
    dossiers = sorted(p for p in (ROOT / "PACKS").iterdir() if (p / "pack.json").exists())
    if not dossiers:
        return "ÉCHEC", "aucun pack trouvé dans PACKS"
    problemes = []
    for d in dossiers:
        problemes += [f"{d.name} : {m}" for m in check_pack(Pack(d))]
    if problemes:
        return "ÉCHEC", f"{len(problemes)} problème(s), le premier : {problemes[0]}"
    return f"{len(dossiers)} pack(s) valide(s) : " + ", ".join(d.name for d in dossiers)


def c_polices(rap):
    from yacm_engine.draw import families
    f = families()
    manque = [n for n in ("Arial", "Arial Black") if n not in f]
    if "Arial" in manque:
        return "ATTENTION", "police Arial absente : textes et chiffres différeront (installer Arial)"
    if manque:
        return "ATTENTION", "police Arial Black absente : les pastilles (or, niveaux) seront dessinées en Arial"
    return "Arial et Arial Black présentes"


def c_rendu(rap, maj=False):
    """Rend les cartes du deck de test et mesure l'écart avec les références."""
    from yacm_engine.draw import families
    if "Arial Black" not in families() and not maj:
        return "ATTENTION", "comparaison ignorée : police Arial Black absente (les références l'utilisent)"
    if maj:
        REFS.mkdir(parents=True, exist_ok=True)
    pire, pire_nom, etat, n = (0.0, 0.0), "", "OK", 0
    ordre = {"OK": 0, "ATTENTION": 1, "ÉCHEC": 2}
    for i, (nom, img, avert) in enumerate(rendre_deck()):
        if avert:
            return "ÉCHEC", f"{nom} : avertissements de rendu : {avert[0]}"
        if [img.width(), img.height()] != FORMAT_PACK:
            return "ÉCHEC", f"{nom} : taille {img.width()}×{img.height()} au lieu de {FORMAT_PACK[0]}×{FORMAT_PACK[1]}"
        petite, ref = reduire(img), REFS / f"{i:02d}.png"
        if maj:
            petite.save(str(ref), "PNG"); rap.ecrire(f"  référence écrite : {ref.name} ({nom})"); n += 1; continue
        from PySide6.QtGui import QImage
        r = QImage(str(ref))
        if r.isNull():
            return "ÉCHEC", f"référence absente ou illisible : {ref.name}"
        moy, forts = ecart(petite, r)
        try:                                              # rendu de cette machine, gardé pour comparaison (USERDATA/RAPPORT_IMAGES)
            dossier = dossier_donnees() / "RAPPORT_IMAGES"
            dossier.mkdir(parents=True, exist_ok=True)
            petite.save(str(dossier / f"{i:02d}_rendu.png"), "PNG")
        except OSError:
            pass
        v = verdict_ecart(moy, forts)
        rap.ecrire(f"  carte {i + 1} ({nom}) : écart moyen {moy:.2f}, pixels très différents {forts:.2%} → {v}")
        if ordre[v] > ordre[etat]:
            etat = v
        if (moy, forts) > pire:
            pire, pire_nom = (moy, forts), nom
        n += 1
    if n != 8:
        return "ÉCHEC", f"{n} carte(s) rendue(s) au lieu de 8"
    if maj:
        return "références régénérées"
    return etat, f"8 cartes ; pire écart : {pire[0]:.2f} / {pire[1]:.2%} ({pire_nom})"


def c_roundtrip(rap):
    """Enregistre un deck puis le relit : le contenu doit être identique."""
    from yacm_engine import fichiers
    from yacm_engine.pack import Pack
    from yacm_engine import styles as sty
    pk = Pack(ROOT / "PACKS" / "warhammer_quest")
    carte = sty.new_card(pk, "evenement_donjon")
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "essai.yacmdeck"
        fichiers.write_deck(f, {"nom": "essai", "ordre": ["a"]}, {"a": carte}, pk)
        lu = fichiers.read(f)
        if lu["cartes"]["a"] != json.loads(json.dumps(carte)):
            return "ÉCHEC", "la carte relue diffère de la carte enregistrée"
        c = Path(tmp) / "essai.yacmcard"
        fichiers.write_card(c, carte, pk)
        if fichiers.read(c)["carte"] != json.loads(json.dumps(carte)):
            return "ÉCHEC", "la carte seule relue diffère"
    return "deck et carte enregistrés puis relus à l'identique"


def dossier_donnees():
    return Path(os.environ.get("YACM_USERDATA") or (ROOT / "USERDATA"))


def c_donnees(rap):
    d = dossier_donnees()
    d.mkdir(parents=True, exist_ok=True)
    t = d / f"_essai_{os.getpid()}.tmp"
    t.write_text("é", encoding="utf-8")
    ok = t.read_text(encoding="utf-8") == "é"
    t.unlink()
    if not ok:
        return "ÉCHEC", f"lecture incohérente dans {d}"
    return f"dossier inscriptible : {d}"


def c_disque(rap):
    d = dossier_donnees()
    libre = shutil.disk_usage(d if d.exists() else ROOT).free // (1024 * 1024)
    if libre < ESPACE_MIN_MO:
        return "ATTENTION", f"{libre} Mo libres seulement (au moins {ESPACE_MIN_MO} Mo conseillés pour les exports)"
    return f"{libre // 1024} Go libres" if libre >= 2048 else f"{libre} Mo libres"


def c_pdf(rap):
    """Exporte un PDF d'une page (une carte sur une feuille A4) et vérifie son en-tête et sa taille."""
    from PySide6.QtGui import QImage, QColor
    from yacm_engine import impression as imp, mise_en_page as mp
    pc = imp.plan((768, 1152), (63, 88), 1.5, 100)
    def image(cle):
        im = QImage(*pc["total"], QImage.Format_RGB32); im.fill(QColor("#a03030")); return im
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "essai.pdf"
        r = mp.ecrire_pdf(f, [("a", None)], image, pc, "feuille", (210, 297), 5)
        data = f.read_bytes()
        if not data.startswith(b"%PDF") or len(data) < 2000:
            return "ÉCHEC", f"PDF invalide ({len(data)} octets)"
    return f"PDF écrit ({r['pages']} page, {len(data) // 1024} Ko)"


# --------------------------------------------------------------------------- principal
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    for flux in (sys.stdout, sys.stderr):                 # console Windows : ne jamais planter sur un accent
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except Exception:                                 # noqa: BLE001
            pass
    if sys.platform != "win32" and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")      # Windows : plateforme native (la « offscreen » ne voit pas les polices du système)
    sys.path.insert(0, str(ROOT))
    rap = Rapport()
    rap.ecrire("YACM — test d'installation  (" + time.strftime("%Y-%m-%d %H:%M") + ")")
    rap.ecrire("-" * 70)
    maj = "--maj-refs" in argv
    try:
        from PySide6.QtWidgets import QApplication
        rap.app = QApplication.instance() or QApplication([])     # garde l'application Qt vivante
    except Exception as exc:                              # noqa: BLE001
        rap.point("ÉCHEC", "PySide6", f"{type(exc).__name__}: {exc} — installer les dépendances (pip install -r requirements.txt)")
        return finir(rap, argv)
    rap.controle("Versions", lambda: c_versions(rap))
    rap.controle("Packs", lambda: c_packs(rap))
    rap.controle("Polices", lambda: c_polices(rap))
    rap.controle("Rendu des cartes", lambda: c_rendu(rap, maj))
    rap.controle("Enregistrement / relecture", lambda: c_roundtrip(rap))
    rap.controle("Dossier de données", lambda: c_donnees(rap))
    rap.controle("Espace disque", lambda: c_disque(rap))
    rap.controle("Export PDF", lambda: c_pdf(rap))
    return finir(rap, argv)


def finir(rap, argv):
    c = rap.compte
    rap.ecrire("-" * 70)
    if c["ÉCHEC"]:
        rap.ecrire(f"RÉSULTAT : {c['ÉCHEC']} échec(s), {c['ATTENTION']} attention(s). Envoyez le fichier de rapport (chemin ci-dessous) au développeur.")
    elif c["ATTENTION"]:
        rap.ecrire(f"RÉSULTAT : fonctionne, avec {c['ATTENTION']} point(s) d'attention (voir plus haut).")
    else:
        rap.ecrire("RÉSULTAT : tout est en ordre.")
    chemin = Path(argv[argv.index("--rapport") + 1]) if "--rapport" in argv else dossier_donnees() / "RAPPORT_INSTALLATION.txt"
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text("\n".join(rap.lignes) + "\n", encoding="utf-8")
        print(f"Rapport : {chemin}")
    except OSError as exc:
        print(f"Rapport non écrit ({exc})")
    return 1 if c["ÉCHEC"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
