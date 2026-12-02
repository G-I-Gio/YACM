"""Génère le site HTML de la documentation (`docs/` → `docs_site/`), sans dépendance.

Usage : `python tools/doc_site.py [sortie]`. Le Markdown géré : titres, paragraphes, listes (à puces / numérotées), tableaux, citations,
blocs de code, `code`, **gras**, *italique*, [liens](page.md). Chaque page commence par un en-tête `clé: valeur` entre `---`."""
from __future__ import annotations

import html
import json
import re
import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOCS = RACINE / "docs"
CHAMPS_REQUIS = ("titre", "parcours", "niveau")
CSS = ("body{font:16px/1.55 system-ui,sans-serif;margin:0;display:flex;color:#222;background:#fff}"
       "nav{width:260px;padding:1em;background:#f3f3f6;min-height:100vh;box-sizing:border-box}"
       "nav a{display:block;padding:.15em 0;text-decoration:none;color:#124}nav h3{margin:1em 0 .3em}"
       "main{max-width:50em;padding:1em 2em}code{background:#eee;padding:0 .25em;border-radius:3px}"
       "pre{background:#eee;padding:.7em;overflow:auto}pre code{background:none}"
       "table{border-collapse:collapse}td,th{border:1px solid #bbb;padding:.3em .6em;text-align:left}"
       "#q{width:100%;box-sizing:border-box}#res a{font-size:.9em}"
       "@media(prefers-color-scheme:dark){body{background:#1b1b1f;color:#ddd}nav{background:#25252b}nav a{color:#9bc}"
       "code,pre{background:#2c2c33}td,th{border-color:#555}}")
JS = ("let I=[];fetch(BASE+'search.json').then(r=>r.json()).then(j=>I=j);"
      "q.oninput=()=>{const t=q.value.toLowerCase().trim();res.innerHTML='';if(t.length<2)return;"
      "I.filter(p=>(p.titre+' '+p.texte).toLowerCase().includes(t)).slice(0,10)"
      ".forEach(p=>{const a=document.createElement('a');a.href=BASE+p.url;a.textContent=p.titre;res.append(a)})}")


def lire_page(chemin: Path) -> tuple[dict, str]:
    """(en-tête, corps) d'une page Markdown ; en-tête vide s'il n'y en a pas."""
    texte = chemin.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", texte, re.S)
    if not m:
        titre = re.match(r"# (.*)", texte)
        return ({"titre": titre.group(1)} if titre else {}), texte
    meta = {}
    for ligne in m.group(1).splitlines():
        cle, _, val = ligne.partition(":")
        meta[cle.strip()] = val.strip()
    return meta, m.group(2)


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1" style="max-width:100%">', s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{lien(m.group(2))}">{m.group(1)}</a>', s)


def lien(url: str) -> str:
    """Lien interne `.md` → `.html` (l'ancre est conservée)."""
    if re.match(r"\w+://", url):
        return url
    return re.sub(r"\.md(#|$)", r".html\1", url)


def _tableau(lignes: list[str]) -> str:
    def cellules(l):
        return [c.strip() for c in l.strip().strip("|").split("|")]
    tete, corps = cellules(lignes[0]), [cellules(l) for l in lignes[2:]]
    h = "".join(f"<th>{inline(c)}</th>" for c in tete)
    b = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in corps)
    return f"<table><tr>{h}</tr>{b}</table>"


def _bloc_liste(lignes: list[str], i: int) -> tuple[str, int]:
    ordonnee = bool(re.match(r"\d+\. ", lignes[i]))
    motif = r"\d+\. " if ordonnee else r"[-*] "
    items = []
    while i < len(lignes) and re.match(motif, lignes[i]):
        items.append(re.sub(motif, "", lignes[i], count=1))
        i += 1
        while i < len(lignes) and lignes[i].startswith("  ") and lignes[i].strip():
            items[-1] += " " + lignes[i].strip()
            i += 1
    t = "ol" if ordonnee else "ul"
    return f"<{t}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{t}>", i


def _paragraphe(lignes: list[str], i: int) -> tuple[str, int]:
    bloc = []
    while i < len(lignes) and lignes[i].strip() and not re.match(r"(#|```|>|\||[-*] |\d+\. )", lignes[i]):
        bloc.append(lignes[i].strip())
        i += 1
    return "<p>" + inline(" ".join(bloc)) + "</p>", i


def markdown(corps: str) -> str:
    lignes, out, i = corps.splitlines(), [], 0
    while i < len(lignes):
        l = lignes[i]
        if not l.strip():
            i += 1
        elif l.startswith("```"):
            j = i + 1
            while j < len(lignes) and not lignes[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lignes[i + 1:j])) + "</code></pre>")
            i = j + 1
        elif m := re.match(r"(#{1,4}) (.*)", l):
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
            i += 1
        elif l.startswith("|"):
            j = i
            while j < len(lignes) and lignes[j].startswith("|"):
                j += 1
            out.append(_tableau(lignes[i:j]))
            i = j
        elif l.startswith(">"):
            out.append(f"<blockquote>{inline(l.lstrip('> '))}</blockquote>")
            i += 1
        elif re.match(r"([-*] |\d+\. )", l):
            h, i = _bloc_liste(lignes, i)
            out.append(h)
        else:
            h, i = _paragraphe(lignes, i)
            out.append(h)
    return "\n".join(out)


def pages() -> list[Path]:
    """Toutes les pages du site (les fichiers commençant par `_` sont des modèles)."""
    return sorted(p for p in DOCS.rglob("*.md") if not p.name.startswith("_"))


def _menu(parcours: list[dict], profondeur: int) -> str:
    base = "../" * profondeur
    out = ['<h3><a href="%sindex.html">Accueil</a></h3>' % base]
    for p in parcours:
        liens = "".join(f'<a href="{base}{lien(x)}">{html.escape(lire_page(DOCS / x)[0].get("titre", x))}</a>' for x in p["pages"])
        out.append(f"<h3>{html.escape(p['titre'])}</h3>{liens or '<small>à venir</small>'}")
    return "".join(out)


def generer(sortie: Path) -> int:
    """Écrit le site dans `sortie` ; retourne le nombre de pages."""
    parcours = json.loads((DOCS / "parcours.json").read_text(encoding="utf-8"))
    sortie.mkdir(parents=True, exist_ok=True)
    index = []
    for p in pages():
        rel = p.relative_to(DOCS)
        meta, corps = lire_page(p)
        prof = len(rel.parts) - 1
        base = "../" * prof
        page = (f'<!doctype html><meta charset="utf-8"><title>{html.escape(meta.get("titre", rel.stem))}</title>'
                f'<style>{CSS}</style><nav><input id="q" placeholder="Rechercher…"><div id="res"></div>{_menu(parcours, prof)}</nav>'
                f'<main>{markdown(corps)}</main><script>const BASE={json.dumps(base)};{JS}</script>')
        cible = sortie / rel.with_suffix(".html")
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(page, encoding="utf-8")
        index.append({"url": str(rel.with_suffix(".html")).replace("\\", "/"), "titre": meta.get("titre", rel.stem),
                      "texte": re.sub(r"\s+", " ", corps)})
    if (DOCS / "images").is_dir():
        shutil.copytree(DOCS / "images", sortie / "images", dirs_exist_ok=True)
    (sortie / "search.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    return len(index)


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "docs_site"
    print(f"{generer(dest)} pages écrites dans {dest}")
