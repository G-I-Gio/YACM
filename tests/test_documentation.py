"""Documentation : en-têtes complets, liens internes valides, pages courtes, site généré, parcours cohérent."""
import json
import re
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import doc_site  # noqa: E402

ECHECS = []


def verifie(cond, msg):
    if not cond:
        ECHECS.append(msg)


pages = doc_site.pages()
verifie(len(pages) >= 3, "pages trouvées")
for p in pages:
    rel = p.relative_to(doc_site.DOCS)
    meta, corps = doc_site.lire_page(p)
    if "archives" in rel.parts and rel.name != "INDEX.md":
        continue  # archives : conservées telles quelles
    for c in doc_site.CHAMPS_REQUIS:
        verifie(meta.get(c), f"{rel} : en-tête « {c} » manquant")
    if "archives" not in rel.parts:
        verifie(len(corps.splitlines()) <= 120, f"{rel} : plus de 120 lignes")
        verifie(corps.lstrip().startswith("# "), f"{rel} : doit commencer par un titre")
    for url in re.findall(r"\]\(([^)#]+\.md)(?:#[^)]*)?\)", corps):
        verifie((p.parent / url).resolve().is_file(), f"{rel} : lien cassé vers {url}")

for p in pages:
    if "archives" in p.parts:
        continue
    for img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", doc_site.lire_page(p)[1]):
        verifie((p.parent / img).resolve().is_file(), f"{p.name} : image absente {img}")

parcours = json.loads((doc_site.DOCS / "parcours.json").read_text(encoding="utf-8"))
listees = {x for pc in parcours for x in pc["pages"]}
for x in listees:
    verifie((doc_site.DOCS / x).is_file(), f"parcours.json : page absente {x}")
for p in pages:
    rel = str(p.relative_to(doc_site.DOCS)).replace("\\", "/")
    if rel.startswith("archives/") and rel != "archives/INDEX.md":
        continue
    verifie(rel == "index.md" or rel in listees, f"{rel} : absente de parcours.json")

with tempfile.TemporaryDirectory() as t:
    n = doc_site.generer(Path(t))
    verifie(n == len(pages), "toutes les pages sont générées")
    h = (Path(t) / "glossaire.html").read_text(encoding="utf-8")
    verifie("<ul>" in h and "<strong>Carte</strong>" in h, "glossaire converti")
    verifie((Path(t) / "archives" / "INDEX.html").is_file(), "archives générées")
    verifie("<table>" in (Path(t) / "archives" / "INDEX.html").read_text(encoding="utf-8"), "tableau converti")
    verifie(json.loads((Path(t) / "search.json").read_text(encoding="utf-8")), "index de recherche")
    verifie(doc_site.lien("a.md#x") == "a.html#x" and doc_site.lien("https://x.y/a.md") == "https://x.y/a.md", "liens")

# --- libellés cités : chaque mot en gras / chemin de menu des pages d'usage doit exister dans l'application
EXEMPTES = {"···", "▲ ▼", "son propre instantané", "Autres systèmes", "Windows", "Autres", "Carte", "Ouvrir", "Dupliquer", "Supprimer",
            "La langue de l'interface", "La langue des cartes", "PDF pour l'imprimeur", "Feuilles A4 à imprimer chez soi", "Feuilles à plier",
            "totale et indépendante", "L'interface de l'application", "Vos propres traductions", "Images avec lettrage", "Mesurer",
            "étendre", "Écrivez toujours `pile`", "Images et polices", "Charger", "Vérifier", "désactivées par défaut",
            "Ctrl+S", "Entrée", "Tab", "Maj+Tab"}
corpus = ""
for dossier, motif in (("yacm_app", "*.py"), ("yacm_engine", "*.py"), ("PACKS", "*.json"), ("PACKS", "*.py"), ("yacm_engine", "*.json")):
    for f in (RACINE / dossier).rglob(motif):
        corpus += f.read_text(encoding="utf-8", errors="ignore") + "\n"
corpus = re.sub(r"\s+", " ", corpus + (RACINE / "APP.py").read_text(encoding="utf-8"))
for p in pages:
    rel = p.relative_to(doc_site.DOCS)
    meta, corps = doc_site.lire_page(p)
    if meta.get("parcours") not in ("utiliser", "demarrer", "creer", "reference") or rel.name in ("glossaire.md", "bienvenue.md", "pack-json.md", "types-styles-elements.md"):
        continue
    termes = re.findall(r"\*\*([^*]+)\*\*", corps)
    for chemin in re.findall(r"\*([^*]+›[^*]+)\*", corps):
        termes += [x.strip() for x in chemin.split("›")]
    for t in termes:
        t = re.sub(r"\s+", " ", t.strip().rstrip(".")).removeprefix("+ ")
        if t in EXEMPTES or t.rstrip("…") in corpus or t in corpus:
            continue
        verifie(False, f"{rel} : libellé « {t} » introuvable dans l'application")

if ECHECS:
    print("ÉCHECS :\n- " + "\n- ".join(ECHECS))
    sys.exit(1)
print("OK test_documentation")
