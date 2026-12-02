"""XCF -> données de carte (sans Qt, sans application) : reconnaissance du gabarit, textes, illustrations.

Chaque gabarit est un « profil » : une fonction `reconnaitre(doc)` (score de 0 à 1) et une fonction `extraire(doc)` qui renvoie un `Extrait`.
Ajouter un gabarit = ajouter un profil à `PROFILS`.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from yacm_engine.i18n import tr
from xcf_lecture import Calque, Document, Segment

DECALAGE_BORD = 10          # le XCF est la carte (768×1152) entourée de 10 px de fond perdu : 788×1172


@dataclass
class Illustration:
    nom: str
    x: float                # centre, en pixels de carte (768×1152)
    y: float
    w: int
    h: int
    rgba: bytes
    calque: str = ""
    echelle: float = 1.0    # facteur à appliquer aux pixels (w, h) pour obtenir l'image de la carte (0,75 pour un XCF de 1024×1536)


@dataclass
class Extrait:
    profil: str                                   # « evenement », …
    fichier: str
    titre: str
    champs: dict = field(default_factory=dict)    # clé de valeur YACM -> valeur (texte, booléen…)
    illustrations: list[Illustration] = field(default_factory=list)
    variante: str | None = None                   # id de style conseillé
    avertissements: list[str] = field(default_factory=list)
    etats: dict = field(default_factory=dict)         # états des options du style (« oui » / « non » / « option »)
    divergences: list = field(default_factory=list)   # fiches de monstre : jets pour toucher importés différents de ceux du Combat (voir `controler_jets`)
    police_titre: str | None = None                   # famille de police du titre dans le XCF (« CasablancaAntique »), si elle est lisible
    choix_jets: str = "importe"                       # « importe » (par défaut) ou « calcule » : valeurs gardées en cas de divergence
    textes_libres: list = field(default_factory=list) # encarts de texte libres (objets « texte » de la carte) : nom, markup, x, y, l, h, rot, taille…
    numeros: list = field(default_factory=list)       # numéros de cartes identiques donnés par le nom du fichier (« 1-2-3-4.xcf » ou « 12-65.xcf ») : un exemplaire chacun
    critiques: list = field(default_factory=list)     # avertissements graves : donnée obligatoire introuvable ; la carte est à vérifier (décochée par défaut dans la fenêtre)
    empreinte: str = ""                               # SHA-1 du fichier XCF : sert à repérer un fichier déjà importé dans le deck
    fond: list | None = None                          # calques du décor (x, y, w, h, rgba) du dos classique, à aplatir (dos de trésor classique) : comparé au fond du style, importé s'il diffère
    remplace_objets: bool = False                     # les illustrations importées remplacent les images libres fournies par le style (ex. le coffre d'un dos de trésor)


# --------------------------------------------------------------------------- textes
_FIN_DE_PHRASE = ".!?:…"


def nettoyer_corps(texte: str) -> str:
    """Supprime les retours à la ligne manuels (faits pour contourner l'illustration dans GIMP). Un saut est gardé après une ligne vide
    (paragraphe) et après une phrase terminée (. ! ? : …), car l'auteur y revient à la ligne pour une raison, pas pour la mise en page."""
    lignes = [l.strip() for l in texte.replace("\r", "").replace("\t", " ").split("\n")]
    out = ""
    for k, l in enumerate(lignes):
        if k == 0:
            out = l
            continue
        prec = lignes[k - 1]
        if not l or not prec:
            out += "\n" + l
        elif prec[-1:] in _FIN_DE_PHRASE or prec.endswith("</u>") or l.startswith("<u>"):          # phrase finie, intertitre souligné seul sur sa ligne, ou ligne qui commence par un intitulé souligné (« Cible : », « Durée : »)
            out += "\n" + l
        else:
            out += " " + l
    return re.sub(r"[ \t]{2,}", " ", out).strip("\n ")


_BALISE_LITTERALE = re.compile(r"<(/?[biu])>")
_ENTITE_LITTERALE = re.compile(r"&(?=(?:lt|gt|amp);)")


def echapper_texte(t: str) -> str:
    """Un texte du XCF qui contient lui-même « <b> » ou « &lt; » ne doit pas être pris pour une balise YACM : il est protégé (le moteur décode
    `&lt;`, `&gt;` et `&amp;`). Les autres « < », « > » et « & » sont laissés tels quels."""
    return _BALISE_LITTERALE.sub(r"&lt;\1>", _ENTITE_LITTERALE.sub("&amp;", t))


def vers_balises(segments: list[Segment], base_gras: bool, base_italique: bool, nettoyer=True) -> str:
    """Segments de texte GIMP -> texte YACM avec <b> <i> <u> (qui INVERSENT le style de base du bloc). Les balises sont toujours bien
    imbriquées : quand le style change, on referme celles qui sont ouvertes à partir de la première qui ne convient plus, puis on rouvre."""
    sortie, ouvertes = [], []
    for s in segments:
        voulues = [b for b, actif in zip("biu", (s.gras != base_gras, s.italique != base_italique, s.souligne)) if actif]
        if voulues != ouvertes:
            k = 0
            while k < min(len(ouvertes), len(voulues)) and ouvertes[k] == voulues[k]:
                k += 1
            sortie.extend(f"</{b}>" for b in reversed(ouvertes[k:]))
            sortie.extend(f"<{b}>" for b in voulues[k:])
            ouvertes = voulues
        sortie.append(echapper_texte(s.texte))
    sortie.extend(f"</{b}>" for b in reversed(ouvertes))
    txt = "".join(sortie)
    return nettoyer_corps(txt) if nettoyer else txt


def normaliser(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def slug(s: str) -> str:
    """Nom de fichier sûr tiré d'un titre : même algorithme que l'application (longueur limitée, noms réservés de Windows évités)."""
    from yacm_engine.fichiers import nom_sur
    return nom_sur(s, "carte")


# --------------------------------------------------------------------------- profil Événement
def _dans(doc: Document, groupe: str) -> list[Calque]:
    return [c for c in doc.calques if groupe in c.parents]


def _reconnaitre_evenement(doc: Document) -> float:
    noms = {c.nom for c in doc.calques}
    score = 0.0
    if "MODIFIABLE" in noms:
        score += .3
    if "REGLES" in noms:
        score += .3
    if any(normaliser(c.nom).startswith("tirez immediatement") for c in doc.calques):
        score += .3
    if any(c.est_texte and "EVENEMENT" in c.texte.upper().replace("É", "E").replace("È", "E") and "TRESOR" in c.texte.upper().replace("É", "E")
           for c in doc.calques):
        score += .1
    return score


BAS_PAR_DEFAUT = "pas de carte tresor a l issue de cet evenement"
COULEUR_CADRE_DEFAUT = "#3f3124"          # brun du cadre du style « Événement — Simple »


def couleur_cadre(doc: Document) -> str | None:
    """Couleur du cadre (calque « Arrière-plan » : pixel opaque tout en haut à gauche), « #rrggbb » ; None si elle est introuvable."""
    c = next((c for c in doc.calques if c.nom == "Arrière-plan" and not c.groupe and not c.parents), None)
    px = doc.pixels(c) if c is not None else None
    if px is None:
        return None
    w, h, rgba = px
    if not w or not h or rgba[3] < 250:
        return None
    return "#%02x%02x%02x" % (rgba[0], rgba[1], rgba[2])


def _extraire_evenement(doc: Document, jets=None) -> Extrait:
    mod = [c for c in doc.calques if c.parents[:1] == ("MODIFIABLE",) and len(c.parents) == 1]
    titre = next((c for c in mod if c.nom == "TITRE"), None)
    regles = next((c for c in mod if c.nom == "REGLES"), None)
    tirez = next((c for c in mod if normaliser(c.nom).startswith("tirez immediatement")), None)
    avert = []
    if titre is None or not titre.texte.strip():
        avert.append(tr("Titre introuvable (calque TITRE vide ou absent)."))
    if regles is None:
        avert.append(tr("Calque REGLES introuvable : le texte de la carte est vide."))
    ex = Extrait("evenement", doc.nom, (titre.texte.strip() if titre else "").replace("\n", " "), avertissements=avert)
    ex.champs["titre.texte"] = ex.titre
    ex.champs["flux.regles"] = vers_balises(regles.segments, base_gras=True, base_italique=False) if regles and regles.segments else ""
    ex.champs["haut.actif"] = bool(tirez and tirez.visible_effectif)
    if tirez and tirez.est_texte and normaliser(tirez.texte) != normaliser("Tirez immédiatement une carte Évènement"):
        ex.champs["haut.texte"] = tirez.texte.strip()
    # mention du pied : calque texte visible du bloc « BASE… », dans le tiers inférieur de la carte
    bas = next((c for c in doc.calques if c.est_texte and c.visible_effectif and any("BASE" in p for p in c.parents)
                and c.y + c.h / 2 > doc.hauteur * 0.85), None)
    if bas is not None and normaliser(bas.texte) != BAS_PAR_DEFAUT:
        ex.champs["bas.texte"] = " ".join(l.strip() for l in bas.texte.strip().split("\n") if l.strip())
    # fond : le style « Simple » est le parchemin ; le marbre n'existe pas encore pour les événements
    fond = {c.nom: c.visible_effectif for c in _dans(doc, "FOND")}
    if fond.get("FOND_MARBRE_2"):
        ex.avertissements.append(tr("Fond marbre détecté : le style « Événements — Simple » (parchemin) est utilisé."))
    ex.variante = "evenement_simple"
    cadre = couleur_cadre(doc)
    if cadre and cadre != COULEUR_CADRE_DEFAUT:
        ex.champs["bordures.teinte"] = {"type": "couleur", "couleur": cadre}
    # illustrations : calques image visibles directement dans MODIFIABLE (pas de texte, pas de groupe)
    cands = []
    for c in mod:
        if c.groupe or c.est_texte or not c.visible_effectif:
            continue
        px = doc.pixels(c)
        if px is None or not any(px[2][3::4]):
            continue
        cands.append(c)
    for c in non_recouverts(doc, cands, ex.avertissements):
        w, h, rgba = doc.pixels(c)
        ex.illustrations.append(Illustration(c.nom, c.x + w / 2 - DECALAGE_BORD, c.y + h / 2 - DECALAGE_BORD, w, h, rgba, c.nom))
    if len(ex.illustrations) > 1:
        ex.avertissements.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    return ex


# --------------------------------------------------------------------------- calques recouverts
SEUIL_RECOUVREMENT = 0.98        # part des pixels visibles d'un calque recouverts par des pixels opaques placés au-dessus
_OPAQUE = bytes(1 if a >= 250 else 0 for a in range(256))
_VISIBLE = bytes(1 if a else 0 for a in range(256))


def _recouvert(doc: Document, c: Calque, au_dessus: list) -> Calque | None:
    """Premier calque de `au_dessus` à partir duquel `c` est recouvert à `SEUIL_RECOUVREMENT` ou plus par les pixels opaques des calques
    placés au-dessus (renvoie le dernier calque examiné), ou None. Les calques de `au_dessus` doivent être visibles, du plus haut au plus bas."""
    px = doc.pixels(c)
    if px is None or not au_dessus:
        return None
    w, h, rgba = px
    visible = rgba[3::4].translate(_VISIBLE)
    total = visible.count(1)
    if total == 0:
        return None
    couvert = bytearray(w * h)
    dernier = None
    for u in au_dessus:
        pu = doc.pixels(u)
        if pu is None:
            continue
        uw, uh, urgba = pu
        x0, x1, y0, y1 = max(c.x, u.x), min(c.x + w, u.x + uw), max(c.y, u.y), min(c.y + h, u.y + uh)
        if x1 <= x0 or y1 <= y0:
            continue
        dernier = u
        n = x1 - x0
        for y in range(y0, y1):
            a = (y - u.y) * uw + (x0 - u.x)
            ligne = urgba[a * 4 + 3:(a + n) * 4:4].translate(_OPAQUE)
            o = (y - c.y) * w + (x0 - c.x)
            couvert[o:o + n] = (int.from_bytes(couvert[o:o + n], "big") | int.from_bytes(ligne, "big")).to_bytes(n, "big")
    commun = (int.from_bytes(visible, "big") & int.from_bytes(couvert, "big"))
    if bin(commun).count("1") >= SEUIL_RECOUVREMENT * total:
        return dernier
    return None


def non_recouverts(doc: Document, candidats: list, avert: list) -> list:
    """Calques image visibles qui ne sont pas (presque) entièrement cachés par ceux qui les surmontent. Un calque caché est un reste de
    montage : il est ignoré et signalé. `candidats` : dans l'ordre de la pile (du plus haut au plus bas), comme `doc.calques`."""
    gardes = []
    for k, c in enumerate(candidats):
        par = _recouvert(doc, c, gardes)
        if par is not None:
            avert.append(tr("Calque « {c} » ignoré : entièrement recouvert par « {p} ».", c=c.nom, p=par.nom))
        else:
            gardes.append(c)
    return gardes


# --------------------------------------------------------------------------- illustrations : rognage à la carte et à la partie opaque
LARGEUR_CARTE, HAUTEUR_CARTE = 768, 1152


def facteur_xcf(doc: Document) -> float:
    """Échelle du XCF par rapport à la carte : 0,75 pour un canevas de 1024×1536 (sans fond perdu), sinon 1 (carte 768×1152 + fond perdu)."""
    if abs(doc.largeur * 0.75 - LARGEUR_CARTE) <= 2 and abs(doc.hauteur * 0.75 - HAUTEUR_CARTE) <= 2:
        return 0.75
    return 1.0


def illustration_rognee(doc: Document, c: Calque) -> Illustration | None:
    """Illustration d'un calque image : limitée à la carte (un calque GIMP peut dépasser du canevas) puis réduite à sa partie non transparente.
    Les coordonnées sont celles du centre, en pixels de carte ; `echelle` donne la réduction à appliquer aux pixels (XCF 1024×1536)."""
    px = doc.pixels(c)
    if px is None:
        return None
    w, h, rgba = px
    f = facteur_xcf(doc)
    larg, haut_c = round(LARGEUR_CARTE / f), round(HAUTEUR_CARTE / f)       # taille de la carte dans le repère du XCF
    bord_x, bord_y = (doc.largeur - larg) // 2, (doc.hauteur - haut_c) // 2
    gx0, gy0 = max(c.x, bord_x), max(c.y, bord_y)
    gx1, gy1 = min(c.x + w, bord_x + larg), min(c.y + h, bord_y + haut_c)
    if gx1 <= gx0 or gy1 <= gy0:
        return None
    haut = bas = None
    gauche, droite = gx1, gx0
    for y in range(gy0, gy1):
        ligne = rgba[((y - c.y) * w + (gx0 - c.x)) * 4:((y - c.y) * w + (gx1 - c.x)) * 4]
        alpha = ligne[3::4]
        if not any(alpha):
            continue
        haut = y if haut is None else haut
        bas = y
        premier = next(i for i, a in enumerate(alpha) if a)
        dernier = len(alpha) - 1 - next(i for i, a in enumerate(reversed(alpha)) if a)
        gauche, droite = min(gauche, gx0 + premier), max(droite, gx0 + dernier + 1)
    if haut is None:
        return None
    nw, nh = droite - gauche, bas + 1 - haut
    out = bytearray()
    for y in range(haut, bas + 1):
        out += rgba[((y - c.y) * w + (gauche - c.x)) * 4:((y - c.y) * w + (droite - c.x)) * 4]
    return Illustration(c.nom, (gauche + nw / 2 - bord_x) * f, (haut + nh / 2 - bord_y) * f, nw, nh, bytes(out), c.nom, echelle=f)


# --------------------------------------------------------------------------- profil « fiche » : Trésor (classique, donjon, objectif) et Équipement acheté
CLASSES = {"B": "Barbare", "E": "Elfe", "N": "Nain", "S": "Sorcier"}
STYLES_PAR_HAUT = {                       # calque visible de « TEXTE HAUT » (nom) ou texte -> style du pack
    "classique": "tresor_classique", "donjon": "tresor_donjon", "objectif": "tresor_objectif",
    "equipement acheté": "equipement_achete", "equipement achete": "equipement_achete", "equipement base": "equipement_base",
}
STYLES_PAR_TEXTE = {
    "carte de tresor": "tresor_classique", "carte de tresor salle du donjon": "tresor_donjon",
    "carte de tresor salle d objectif": "tresor_objectif", "equipement achete": "equipement_achete",
    "equipement de base": "equipement_base",
}
COULEURS_BAS = {"VERT": "Vert", "ROUGE": "Rouge", "BLEU": "Bleu", "VIOLET": "Violet"}


def _groupe_modifiable(doc: Document):
    """Nom du groupe de contenu visible (MODIFIABLE, MODIFIABLE_CLASSIQUE…)."""
    for c in doc.calques:
        if c.groupe and c.nom.startswith("MODIFIABLE") and len(c.chemin) == 1 and c.visible:
            return c.nom
    return None


def _reconnaitre_fiche(doc: Document) -> float:
    noms = {c.nom for c in doc.calques}
    if not any(n.startswith("TEXTE HAUT") for n in noms) or _groupe_modifiable(doc) is None:
        return 0.0
    score = .4 + (.3 if any(c.nom == "TITRE" or c.nom.startswith("TITRE #") for c in doc.calques) else 0)
    if any(c.nom.startswith("VALEUR") for c in doc.calques):
        score += .15
    if any(n.startswith("TEXTE BAS") for n in noms):
        score += .15
    return score


def _classes_de(texte: str) -> dict:
    """« B-E-N-S Uniquement », « Barbare uniquement »… -> valeur de `restriction.restriction`."""
    t = " ".join(texte.split())
    m = re.fullmatch(r"([A-Za-z](?:\s*[-,/]\s*[A-Za-z])*)\s+([Uu]niquement)", t)
    if m and all(k.upper() in CLASSES for k in re.findall(r"[A-Za-z]", m.group(1))):
        return {"mode": "classes", "classes": [k.upper() for k in re.findall(r"[A-Za-z]", m.group(1))], "affichage": "initiales",
                "suffixe": " " + m.group(2), "libre": ""}
    m = re.fullmatch(r"(.+?)\s+([Uu]niquement)", t)
    if m:
        trouvees = []
        for morceau in re.split(r"\s*[-,/]\s*|\s+et\s+", m.group(1)):
            for cid, nom in CLASSES.items():
                if normaliser(morceau) == normaliser(nom) and cid not in trouvees:
                    trouvees.append(cid)
        if trouvees and len(trouvees) == len(re.split(r"\s*[-,/]\s*|\s+et\s+", m.group(1))):
            return {"mode": "classes", "classes": trouvees, "affichage": "noms", "suffixe": " " + m.group(2), "libre": ""}
    return {"mode": "libre", "classes": [], "affichage": "initiales", "suffixe": " Uniquement", "libre": texte.strip()}


def _corps(c: Calque) -> tuple[str, str]:
    """Texte du corps -> (ambiance, règles). L'ambiance est le passage italique du début."""
    segs = c.segments or []
    k = 0
    while k < len(segs) and (segs[k].italique or not segs[k].texte.strip()):
        k += 1
    if k == 0:
        return "", vers_balises(segs, True, False)
    lore, regles = segs[:k], segs[k:]
    return vers_balises(lore, True, True), vers_balises(regles, True, False) if regles else ""


def _extraire_fiche(doc: Document, jets=None) -> Extrait:
    mod = _groupe_modifiable(doc)
    dans = [c for c in doc.calques if c.parents[:1] == (mod,) and len(c.parents) == 1]
    avert = []
    titre = next((c for c in dans if c.nom.startswith("TITRE") and c.est_texte), None)
    valeur = next((c for c in dans if c.nom.startswith("VALEUR") and c.est_texte and c.visible_effectif), None)
    info = next((c for c in dans if c.nom.startswith("TEXTE_INFO") and c.est_texte and c.visible_effectif), None)
    pied = next((c for c in dans if c.est_texte and c.visible_effectif and c is not titre and c is not valeur and c is not info
                 and c.y + c.h / 2 > doc.hauteur * 0.9), None)          # ex. « GLADIATEUR » (équipement de base) : mention du pied
    corps = [c for c in dans if c.est_texte and c.visible_effectif and c not in (titre, valeur, info, pied)]
    corps = max(corps, key=lambda c: len(c.texte), default=None)
    haut = next((c for c in doc.calques if c.est_texte and c.visible_effectif and "TEXTE HAUT" in c.parents), None)
    style = None
    if haut is not None:
        cle = normaliser(haut.nom.replace("_", " "))
        style = STYLES_PAR_HAUT.get(cle) or STYLES_PAR_TEXTE.get(normaliser(haut.texte))
    if style is None:
        style = "tresor_classique"
        avert.append(tr("Type de carte non reconnu (calque « TEXTE HAUT ») : style « Trésor — Classique » par défaut."))
    ex = Extrait("tresor" if style.startswith("tresor") else "equipement", doc.nom, "", avertissements=avert, variante=style)
    lignes = [" ".join(l.split()) for l in (titre.texte if titre else "").split("\n")]
    ex.titre = " ".join(l for l in lignes if l)                       # titre « à plat » (nom de fichier, tableau)
    if not ex.titre:
        avert.append(tr("Titre introuvable."))
    ex.champs["titre.texte"] = "\n".join(l for l in lignes if l)      # retours à la ligne voulus par l'auteur conservés
    if valeur is not None:
        nombres = [l.strip() for l in valeur.texte.split("\n") if l.strip() and normaliser(l) not in ("vaut", "or")]
        ex.champs["pastille.valeur"] = "/".join(nombres)
        ex.champs["pastille.actif"] = bool(nombres)
    else:
        ex.champs["pastille.actif"] = False
    if info is not None:
        ex.champs["restriction.restriction"] = _classes_de(info.texte)
        ex.champs["restriction.actif"] = True
    else:
        ex.champs["restriction.actif"] = False
    if corps is not None:
        ex.champs["flux.lore"], ex.champs["flux.regles"] = _corps(corps)
    else:
        avert.append(tr("Aucun texte de corps visible (calque masqué ?) : la carte n'a que son titre et son illustration."))
    bas = next((c for c in doc.calques if c.est_texte and c.visible_effectif and any(p.startswith("TEXTE BAS") for p in c.parents)), None) or pied
    if bas is not None:
        ex.champs["bas.texte"] = " ".join(l.strip() for l in bas.texte.strip().split("\n") if l.strip())      # la coupure des lignes est automatique
        groupe = next((p for p in bas.parents if p.startswith("TEXTE BAS_")), "")
        couleur = COULEURS_BAS.get(groupe.split("_", 1)[-1]) if groupe else None
        if couleur:
            ex.champs["bas.couleur"] = couleur                       # le convertisseur la compare à celle du style
    cands = [c for c in dans if not (c.groupe or c.est_texte or not c.visible_effectif or normaliser(c.nom).startswith(("fond info", "copie de fond info")))]
    for c in non_recouverts(doc, [c for c in cands if doc.pixels(c) is not None], avert):
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
    if len(ex.illustrations) > 1:
        ex.avertissements.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    return ex


# --------------------------------------------------------------------------- profil « événement de donjon » (D66) : bandeau « E … E », corps unique
def _reconnaitre_evenement_donjon(doc: Document) -> float:
    noms = {c.nom for c in doc.calques}
    if "BANDEAU_SUPERIEUR" not in noms or "CORPS_TEXTE" not in noms or "MONO MONSTRE" in noms:
        return 0.0
    score = .5 + (.3 if "TITRE" in noms else 0)
    if any(normaliser(c.nom).startswith("evenement") for c in doc.calques):
        score += .2
    return score


def _extraire_evenement_donjon(doc: Document, jets=None) -> Extrait:
    mod = [c for c in doc.calques if c.parents[:1] == ("MODIFIABLE",) and len(c.parents) == 1]
    titre = next((c for c in mod if c.nom == "TITRE"), None)
    corps = next((c for c in mod if c.nom == "CORPS_TEXTE"), None)
    avert = []
    ex = Extrait("evenement", doc.nom, " ".join((titre.texte if titre else "").split()), avertissements=avert, variante="evenement_donjon")
    if not ex.titre:
        avert.append(tr("Titre introuvable (calque TITRE)."))
    ex.champs["titre.texte"] = ex.titre
    # corps : en gras non italique dans le XCF ; le bloc « règles » du style est gras non italique (le bloc « ambiance » est italique)
    segs = corps.segments if corps is not None and corps.segments else []
    if not segs:
        avert.append(tr("Corps du texte introuvable."))
    italique = bool(segs) and all(sg.italique for sg in segs if sg.texte.strip())
    texte = vers_balises(segs, True, italique)
    ex.champs["flux.lore" if italique else "flux.regles"] = texte
    ex.champs["flux.regles" if italique else "flux.lore"] = ""
    ex.etats = {"flux.lore": "oui" if italique else "non", "flux.regles": "non" if italique else "oui"}
    # pied : « ÉVÈNEMENT 11 - Livre Jeu de Rôle » (calque image dont seul le nom garde le texte, parfois tronqué)
    pied = next((c for c in mod if normaliser(c.nom).startswith("evenement")), None)
    if pied is not None:
        m = re.match(r"\s*(\S+)\s+(\d+)(.*)", pied.nom)
        if m and not pied.nom.rstrip().endswith("..."):
            ex.champs["bas.texte"] = pied.nom.strip()
        elif m:
            ex.champs["bas.numero"] = m.group(2)                      # le convertisseur remplace le numéro du texte par défaut du style
    cands = [c for c in mod if not (c.groupe or c.est_texte or not c.visible_effectif or c is pied) and doc.pixels(c) is not None]
    for c in non_recouverts(doc, cands, avert):
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
    if len(ex.illustrations) > 1:
        avert.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    return ex


# --------------------------------------------------------------------------- profil « monstre » : présentation de monstre, événement avec monstre
STATS_MONSTRE = ["pv", "mouvement", "combat", "tir", "force", "endurance", "initiative", "attaques", "armure", "dommages"]


def _groupes_monstres(doc: Document) -> list[Calque]:
    """Groupes de monstre visibles : « MONO MONSTRE », sinon les « MONSTRE 1 / 2 » visibles de « MULTI MONSTRE »."""
    mono = next((c for c in doc.calques if c.groupe and c.nom == "MONO MONSTRE" and c.visible_effectif), None)
    if mono is not None:
        return [mono]
    return [c for c in doc.calques if c.groupe and c.nom in ("MONSTRE 1", "MONSTRE 2") and "MULTI MONSTRE" in c.parents and c.visible_effectif]


def _niveau_bestiaire(doc: Document) -> int | None:
    """Niveau d'une carte de bestiaire : le calque (groupe) visible dont le nom est le numéro, sous NIVEAU › RENCONTRE_MONSTRES. None = pas de niveau."""
    for c in doc.calques:
        if c.groupe and c.nom.strip().isdigit() and "NIVEAU" in c.parents and "RENCONTRE_MONSTRES" in c.parents and c.visible_effectif:
            n = int(c.nom.strip())
            if 1 <= n <= 10:
                return n
    return None


def _reconnaitre_monstre(doc: Document) -> float:
    return 0.0 if _niveau_bestiaire(doc) is not None else _score_monstre(doc)


def _reconnaitre_bestiaire(doc: Document) -> float:
    return _score_monstre(doc) if _niveau_bestiaire(doc) is not None else 0.0


def _score_monstre(doc: Document) -> float:
    if not _groupes_monstres(doc):
        return 0.0
    noms = {c.nom for c in doc.calques}
    score = .4
    if "MODIFIABLE" in noms:
        score += .15
    if "REGLES" in noms:
        score += .15
    if any(c.nom.startswith("VALEUR") for c in doc.calques):
        score += .15
    if any(c.nom == "TITRE" for c in doc.calques):
        score += .15
    return score


def _jets_de(texte: str) -> list[str] | None:
    """« 2 3 3 4 4 4 4 4 5 5 » ou « 4455666666 » -> 10 jets ; None si ce n'en est pas."""
    t = (texte or "").split()
    if len(t) == 1 and len(t[0]) == 10 and t[0].isdigit():
        t = list(t[0])
    return t if len(t) == 10 and all(x.isdigit() for x in t) else None


def jets_du_combat(table: dict, combat) -> list[str] | None:
    """Les 10 jets pour toucher de la table pour un Combat donné (« 3 », « 3+ »…) ; None si le Combat n'y est pas."""
    m = re.match(r"\s*(\d+)", str(combat or ""))
    row = ((table or {}).get("niveaux") or {}).get(str(int(m.group(1)))) if m else None
    return [str(x) for x in row][:10] if row else None


def _monstre_du_groupe(doc: Document, g: Calque, avert: list, multi: bool) -> dict:
    enfants = [c for c in doc.calques if g.nom in c.parents and (c.visible_effectif or not c.est_texte)]
    textes = [c for c in enfants if c.est_texte and c.visible_effectif]
    m = {"nom": "", "stats": {k: "" for k in STATS_MONSTRE}, "or": "", "toucher_auto": True, "toucher": [""] * 10}
    # statistiques : calque « VALEUR … » de dix lignes (dans l'ordre des intitulés)
    st = next((c for c in textes if c.nom.startswith("VALEUR ") and not c.nom.startswith("VALEURS")), None)
    if st is not None:
        lignes = [l.strip() for l in st.texte.replace("\r", "").split("\n")]
        while lignes and not lignes[-1]:
            lignes.pop()
        if len(lignes) != len(STATS_MONSTRE):
            avert.append(tr("{n} statistiques lues au lieu de {m} : à vérifier.", n=len(lignes), m=len(STATS_MONSTRE)))
        for k, v in zip(STATS_MONSTRE, lignes):
            m["stats"][k] = v
    else:
        avert.append(tr("Statistiques du monstre introuvables."))
    # pièces d'or : « VAUT / 100 / OR » -> 100
    orc = next((c for c in textes if normaliser(c.texte).startswith("vaut")), None)
    if orc is not None:
        mots = [l.strip() for l in orc.texte.split("\n") if l.strip() and normaliser(l) not in ("vaut", "or")]
        m["or"] = mots[0] if mots else ""
    # jets pour toucher : le calque texte fait de dix chiffres
    for c in textes:
        j = _jets_de(c.texte)
        if j:
            m["toucher"], m["toucher_auto"] = j, False
            break
    else:
        avert.append(tr("Jets pour toucher introuvables : ils seront calculés d'après le Combat."))
    # nom (fiches à plusieurs monstres) : calque « NOM MONSTRE n » visible
    if multi:
        nm = next((c for c in textes if c.nom.startswith("NOM MONSTRE")), None)
        m["nom"] = " ".join(nm.texte.split()) if nm is not None else ""
    return m


def _extraire_bestiaire(doc: Document, jets=None) -> Extrait:
    """Fiche de bestiaire : une fiche de monstre (même structure de calques) avec le niveau de la carte."""
    ex = _extraire_monstre(doc, jets, "bestiaire")
    niv = _niveau_bestiaire(doc)
    ex.variante = "bestiaire_degrade" if ex.variante == "monstre_degrade" else "bestiaire_parchemin"
    ex.champs["niveau.niveau"] = niv
    return ex


def _extraire_monstre(doc: Document, jets=None, profil: str = "monstre") -> Extrait:
    mod = [c for c in doc.calques if c.parents[:1] == ("MODIFIABLE",) and len(c.parents) == 1]
    titre = next((c for c in mod if c.nom == "TITRE"), None)
    regles = next((c for c in mod if c.nom == "REGLES"), None)
    avert: list = []
    lignes = [" ".join(l.split()) for l in (titre.texte if titre else "").replace("\r", "").split("\n")]
    texte_titre = "\n".join(l for l in lignes if l)
    degrade = any(c.nom == "FOND_DEGRADE_BLEU" and c.visible_effectif for c in doc.calques)
    ex = Extrait(profil, doc.nom, texte_titre.replace("\n", " "), avertissements=avert,
                 variante="monstre_degrade" if degrade else "monstre_parchemin")
    if not texte_titre:
        avert.append(tr("Titre introuvable (calque TITRE)."))
    ex.champs["titre.texte"] = texte_titre
    ex.champs["regles.texte"] = vers_balises(regles.segments, True, False) if regles is not None and regles.segments else ""
    if regles is None:
        avert.append(tr("Calque REGLES introuvable : le texte des règles est vide."))
    groupes = _groupes_monstres(doc)
    multi = groupes[0].nom != "MONO MONSTRE"
    monstres = [_monstre_du_groupe(doc, g, avert, multi) for g in groupes]
    ex.champs["monstres.monstres"] = monstres
    ex.champs["or.actif"] = any(m["or"] for m in monstres)
    if jets:                                                       # contrôle : les jets importés correspondent-ils au niveau de Combat ?
        for k, m in enumerate(monstres):
            calc = jets_du_combat(jets, m["stats"].get("combat"))
            if m["toucher_auto"]:
                continue
            if calc is None:
                avert.append(tr("Combat « {c} » absent de la table des jets : jets importés conservés.", c=m["stats"].get("combat", "")))
            elif calc == m["toucher"]:
                m["toucher_auto"], m["toucher"] = True, [""] * 10              # identiques à la table : on laisse le style les calculer
            else:
                nom = m["nom"] or ex.titre or f"monstre {k + 1}"
                ex.divergences.append({"monstre": k, "nom": nom, "combat": m["stats"].get("combat", ""), "importe": list(m["toucher"]), "calcule": calc})
    for d in ex.divergences:
        avert.append(tr("Jets pour toucher de « {n} » : importés {i} ≠ calculés pour Combat {c} ({k}).", n=d["nom"], i=" ".join(d["importe"]), c=d["combat"], k=" ".join(d["calcule"])))
    # illustrations : calques image visibles du contenu (hors cache, pièce d'or et cadres)
    cands = [c for c in doc.calques if ("MODIFIABLE" in c.parents or c.nom == "MODIFIABLE")
             and not (c.groupe or c.est_texte or not c.visible_effectif or re.match(r"(CACHE|GOLD|NON_MODIFIABLE)", c.nom, re.I))
             and doc.pixels(c) is not None]
    for c in non_recouverts(doc, cands, avert):
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
    if len(ex.illustrations) > 1:
        avert.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    return ex


# --------------------------------------------------------------------------- profil « sort » (carte de pouvoir : famille + niveau, avec ou sans « + »)
FAMILLES_SORT = {"soins": "soins", "attaque": "attaque", "defense": "defense", "special": "special"}


def _niveau_sort(doc: Document) -> tuple[int, bool] | None:
    """(niveau, avec « + ») : calque de texte visible du groupe NIVEAU nommé « 4 » ou « 4+ »."""
    for c in doc.calques:
        if c.groupe is False and c.est_texte and c.parents == ("NIVEAU",) and c.visible_effectif:
            m = re.fullmatch(r"(\d{1,3})\s*(\+?)", c.nom.strip())
            if m and int(m.group(1)) >= 1:
                return int(m.group(1)), bool(m.group(2))
    return None


def _famille_sort(doc: Document) -> str | None:
    for c in doc.calques:
        if c.groupe and c.parents == ("TYPE",) and c.visible_effectif and c.nom.startswith("TYPE "):
            return FAMILLES_SORT.get(normaliser(c.nom[5:]))
    return None


def _reconnaitre_sort(doc: Document) -> float:
    mod = [c for c in doc.calques if c.parents == ("MODIFIABLE",)]
    if not any(c.nom == "LE TITRE" and c.est_texte for c in mod) or _famille_sort(doc) is None:
        return 0.0
    score = .5
    if _niveau_sort(doc) is not None:
        score += .25
    if any(c.groupe and c.nom == "NIVEAU" for c in doc.calques):
        score += .1
    if any(c.nom.startswith("PARCHEMIN") for c in doc.calques):
        score += .15
    return score


def _extraire_sort(doc: Document, jets=None) -> Extrait:
    mod = [c for c in doc.calques if c.parents == ("MODIFIABLE",)]
    avert: list = []
    titre = next((c for c in mod if c.nom == "LE TITRE" and c.est_texte), None)
    corps = max((c for c in mod if c.est_texte and c is not titre and c.visible_effectif), key=lambda c: len(c.texte), default=None)
    lignes = [" ".join(l.split()) for l in (titre.texte if titre else "").replace("\r", "").split("\n")]
    ex = Extrait("sort", doc.nom, " ".join(l for l in lignes if l), avertissements=avert, variante="pouvoir_parchemin")
    if not ex.titre:
        avert.append(tr("Titre introuvable (calque LE TITRE)."))
    ex.champs["titre.texte"] = "\n".join(l for l in lignes if l)
    famille, niveau = _famille_sort(doc), _niveau_sort(doc)
    ex.champs["type.choix"] = famille
    if niveau is None:
        avert.append(tr("Niveau introuvable (groupe NIVEAU) : niveau 1 par défaut."))
        niveau = (1, False)
    ex.champs["niveau.niveau"], ex.champs["niveau.plus"] = niveau
    if corps is not None:
        ex.champs["flux.lore"], ex.champs["flux.regles"] = _corps(corps)
    else:
        avert.append(tr("Aucun texte visible (calque masqué ?) : la carte n'a que son titre."))
    cands = [c for c in mod if not (c.groupe or c.est_texte or not c.visible_effectif) and doc.pixels(c) is not None]
    for c in non_recouverts(doc, cands, avert):             # illustrations éventuelles : calques image visibles du contenu
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
    if len(ex.illustrations) > 1:
        avert.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    return ex


# --------------------------------------------------------------------------- profil « passage de niveau » (Passage de niveau, Relancer sur le même niveau)
GROUPE_PASSAGE = "PASSAGE_DE_NIVEAU"
TITRES_PASSAGE = {"donjon plus profond": "donjon", "relancez sur cette table": "relance"}      # titre connu (texte normalisé) -> choix de la liste du type
NIVEAU_MAX_PASSAGE = 10


def _passage_visible(doc: Document) -> bool:
    return any(c.groupe and c.nom == GROUPE_PASSAGE and c.visible_effectif for c in doc.calques)


def _niveau_passage(doc: Document) -> int | None:
    """Niveau de la pastille : le groupe visible dont le nom est le numéro (1 à 10), sous PASSAGE_DE_NIVEAU."""
    for c in doc.calques:
        m = re.fullmatch(r"(\d+)(?:\s*#\d+)?", c.nom.strip())          # « 4 » ou « 4 #1 » (GIMP numérote les copies)
        if c.groupe and m and GROUPE_PASSAGE in c.parents and c.visible_effectif:
            n = int(m.group(1))
            if 1 <= n <= NIVEAU_MAX_PASSAGE:
                return n
    return None


def _reconnaitre_passage(doc: Document) -> float:
    if not _passage_visible(doc):
        return 0.0
    score = .6
    if _niveau_passage(doc) is not None:
        score += .2
    if any(c.est_texte and c.visible_effectif and c.parents == (GROUPE_PASSAGE,) for c in doc.calques):
        score += .15
    return score


def _textes_passage(doc: Document) -> list[str]:
    """Lignes de texte visibles du bandeau, de haut en bas (calques texte directement sous PASSAGE_DE_NIVEAU, sans la lettre M)."""
    cals = [c for c in doc.calques if c.est_texte and c.visible_effectif and c.parents == (GROUPE_PASSAGE,) and c.nom.strip().upper() != "M_GAUCHE"
            and not c.nom.startswith("M_GAUCHE") and c.texte.strip()]
    lignes: list[str] = []
    for c in sorted(cals, key=lambda c: (c.y, c.x)):
        lignes += [" ".join(l.split()) for l in c.texte.replace("\r", "").split("\n") if l.strip()]
    return lignes


def _alpha_au_centre(doc: Document, c: Calque) -> int:
    """Opacité (0 à 255) du calque au centre de la carte : un cadre à fenêtre y est transparent, une illustration opaque."""
    px = doc.pixels(c)
    if px is None:
        return 0
    w, h, rgba = px
    X, Y = doc.largeur // 2 - c.x, doc.hauteur // 2 - c.y
    return rgba[(Y * w + X) * 4 + 3] if 0 <= X < w and 0 <= Y < h else 0


def _extraire_passage(doc: Document, jets=None) -> Extrait:
    avert: list = []
    niveau = _niveau_passage(doc)
    if niveau is None:
        avert.append(tr("Niveau introuvable (groupe numéroté visible sous PASSAGE_DE_NIVEAU) : niveau 1 par défaut."))
        niveau = 1
    lignes = _textes_passage(doc)
    if not lignes:
        avert.append(tr("Titre introuvable (calque texte visible de PASSAGE_DE_NIVEAU)."))
    titre_txt = lignes[0] if lignes else ""
    reste = " ".join(lignes[1:])
    choix = TITRES_PASSAGE.get(normaliser(titre_txt))
    ex = Extrait("passage", doc.nom, "", avertissements=avert, variante="passage_relance" if choix == "relance" else "passage_niveau")
    ex.champs["niveau.niveau"] = niveau
    if choix:
        ex.champs["titre_sel.choix"] = choix
    else:
        ex.champs["titre_sel.choix"], ex.champs["titre_sel.libre"] = "libre", titre_txt
        if titre_txt:
            avert.append(tr("Titre « {t} » inconnu de la liste : importé comme texte libre.", t=titre_txt[:40]))
    n = normaliser(reste)
    if not n:
        ex.champs["ligne_sel.choix"] = "aucune"
    else:
        modele = "piochez une carte monstre de niveau "
        suivant, meme = min(niveau + 1, NIVEAU_MAX_PASSAGE), niveau
        if n == modele + str(suivant):
            ex.champs["ligne_sel.choix"] = "suivant"
        elif n == modele + str(meme):
            ex.champs["ligne_sel.choix"] = "meme"
        else:
            ex.champs["ligne_sel.choix"], ex.champs["ligne_sel.libre"] = "libre", reste
            avert.append(tr("Ligne « {t} » inconnue de la liste : importée comme texte libre.", t=reste[:40]))
    num = re.match(r"\d+", doc.nom)
    ex.titre = (f"Relance niveau {niveau}" if choix == "relance" else f"Passage de niveau {niveau}") + (f" carte {int(num.group())}" if num else "")
    ex.champs["titre_sel.libre"] = ex.champs.get("titre_sel.libre", "")
    cands = [c for c in doc.calques if c.parents == (GROUPE_PASSAGE,) and not (c.groupe or c.est_texte or not c.visible_effectif)
             and doc.pixels(c) is not None and _alpha_au_centre(doc, c) > 128]
    for c in cands:
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
    if not ex.illustrations:
        avert.append(tr("Aucune illustration visible (calque image opaque au centre de la carte)."))
    elif len(ex.illustrations) > 1:
        avert.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    return ex


# --------------------------------------------------------------------------- profil « pièce de donjon » (couloir, salle de donjon, pièce d'objectif)
STYLES_PIECE = {"COULOIR": "piece_couloir", "DONJON": "piece_donjon", "OBJECTIF": "piece_objectif"}
GROUPES_ILLUSTRATION_PIECE = ("MODIFIABLE", "ILLUSTRATIONS_BASE", "PIECE OBJECTIF", "COULOIRS", "SALLE_DONJON")        # groupes qui portent le dessin de la pièce
PORTE = "placez la porte sur"          # texte vertical (position de la porte), calque masqué sur les pièces d'objectif
# encart du texte vertical de la porte : zone du calque GIMP (x, y, l, h sur 1024×1536) -> objet texte libre tourné de -90°
TAILLE_TEXTE_PORTE = 24


def _style_piece(doc: Document) -> list[str]:
    return [STYLES_PIECE[c.nom] for c in doc.calques if c.groupe and c.parents == ("BANDEAU",) and c.nom in STYLES_PIECE and c.visible_effectif]


def _textes_piece(doc: Document):
    """(titre, corps, porte) : calques texte visibles de MODIFIABLE. Le corps est le texte le plus long ; la porte commence par « Placez la porte »."""
    mod = [c for c in doc.calques if c.parents == ("MODIFIABLE",) and c.est_texte and c.visible_effectif]
    porte = next((c for c in mod if normaliser(c.texte).startswith(PORTE)), None)
    reste = [c for c in mod if c is not porte]
    corps = max(reste, key=lambda c: len(c.texte), default=None)
    titre = next((c for c in reste if c is not corps), None)
    return titre, corps, porte


def _reconnaitre_piece(doc: Document) -> float:
    groupes = {c.nom for c in doc.calques if c.groupe}
    sous = {c.nom for c in doc.calques if c.groupe and c.parents == ("BANDEAU",)}
    if "MODIFIABLE" not in groupes or not set(STYLES_PIECE) <= sous:
        return 0.0
    score = .6
    if _style_piece(doc):
        score += .2
    if any(c.nom == "BANDEAU_SUPERIEUR" for c in doc.calques):
        score += .1
    if any(c.est_texte and normaliser(c.texte).startswith(PORTE) for c in doc.calques):
        score += .1
    return score


_NOM_NUMEROTE = re.compile(r"(\d+(?:-\d+)+)([_ ].*)?")


def numeros_du_nom(nom: str) -> list[str]:
    """« 1-2-3-4.xcf » -> ['1', '2', '3', '4'] ; « 12-65.xcf » -> ['12', '65'] : le nom du fichier donne les numéros des cartes identiques
    (une carte par numéro) ; un suffixe est admis (« 52-53-54_PART_3.xcf » -> 52, 53, 54). [] si le nom ne commence pas par une suite d'au moins deux numéros différents (« 1-1 », « 14 », « 0001_HOMME », « 13_PART_1 »…)."""
    m = _NOM_NUMEROTE.fullmatch(nom.rsplit(".", 1)[0] if "." in nom else nom)
    if not m:
        return []
    uniques = list(dict.fromkeys(str(int(n)) for n in m.group(1).split("-")))
    return uniques if len(uniques) > 1 else []


def suffixe_du_nom(nom: str) -> str:
    """« 52-53-54_PART_3.xcf » -> « _PART_3 » (ce qui suit la suite de numéros, séparateur compris) ; « » sans suffixe ou sans suite de numéros."""
    m = _NOM_NUMEROTE.fullmatch(nom.rsplit(".", 1)[0] if "." in nom else nom)
    return m.group(2) if m and m.group(2) else ""


def nom_exemplaire(nom: str, numero: str) -> str | None:
    """Nom de la carte n° `numero` d'un fichier « 52-53-54_PART_3.xcf » : « 52_PART_3 » (le nom du fichier, un numéro à la fois). None sans suffixe :
    le nom vient alors du titre de la carte (« couloir_1 », « gobelin_52 »)."""
    suf = suffixe_du_nom(nom)
    return slug(f"{numero}{suf}") if suf else None


def _extraire_piece(doc: Document, jets=None) -> Extrait:
    avert: list = []
    styles = _style_piece(doc)
    if not styles:
        avert.append(tr("Type de pièce introuvable (aucun bandeau visible) : « Couloir » par défaut."))
    elif len(styles) > 1:
        avert.append(tr("Plusieurs bandeaux visibles : « {s} » retenu.", s=LIBELLES_STYLES[styles[0]]))
    titre, corps, porte = _textes_piece(doc)
    lignes = [" ".join(l.split()) for l in (titre.texte if titre else "").replace("\r", "").split("\n")]
    ex = Extrait("piece", doc.nom, " ".join(l for l in lignes if l), avertissements=avert, variante=styles[0] if styles else "piece_couloir")
    if not ex.titre:
        avert.append(tr("Titre introuvable (calque texte du titre dans MODIFIABLE)."))
    ex.champs["titre.texte"] = "\n".join(l for l in lignes if l)
    if corps is not None:
        ex.champs["flux.lore"], ex.champs["flux.regles"] = _corps(corps)
    else:
        avert.append(tr("Aucun texte de corps visible : la carte n'a que son titre."))
    f = facteur_xcf(doc)
    cands = [c for c in doc.calques if any(p in GROUPES_ILLUSTRATION_PIECE for p in c.parents)
             and not (c.groupe or c.est_texte or not c.visible_effectif) and doc.pixels(c) is not None]
    for c in non_recouverts(doc, cands, avert):
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
    if not ex.illustrations:
        avert.append(tr("Aucune illustration visible dans le XCF."))
    if len(ex.illustrations) > 1:
        avert.append(tr("{n} illustrations importées (position conservée).", n=len(ex.illustrations)))
    if porte is not None:                                   # texte vertical : encart libre tourné (se déplace, se retourne, se supprime comme les autres)
        ex.textes_libres.append({
            "nom": "Position de la porte", "markup": "\n".join(l.strip() for l in porte.texte.strip().split("\n")),
            "x": round((porte.x + porte.w / 2) * f, 1), "y": round((porte.y + porte.h / 2) * f, 1),
            "l": round(porte.h * f), "h": round(porte.w * f), "rot": -90,
            "taille": round(next((s.taille for s in porte.segments if s.taille), TAILLE_TEXTE_PORTE) * f),
            "gras": True, "couleur": next((s.couleur for s in porte.segments if s.couleur), "#000000")})
    return ex


# --------------------------------------------------------------------------- profils « dos » : dos de trésor (Trésor + salle + valeur D + coffre) et dos de bestiaire / événement (valeur D, partie, niveau)
GROUPES_NUMEROS_DOS = ("NUMEROS_ROUGES", "NUMEROS_BLEUS")


def _visibles(doc: Document, parents: tuple | None = None, dans: str | None = None) -> list[Calque]:
    """Calques texte visibles dont les parents sont exactement `parents`, ou dont un parent s'appelle `dans` (copies « NOM #1 » de GIMP comprises)."""
    out = []
    for c in doc.calques:
        if not (c.est_texte and c.visible_effectif and c.texte.strip()):
            continue
        if parents is not None and tuple(p.split(" #")[0] for p in c.parents) != parents:
            continue
        if dans is not None and not any(p.split(" #")[0] == dans for p in c.parents):
            continue
        out.append(c)
    return out


def _une_ligne(c: Calque) -> str:
    return " ".join(c.texte.replace("\r", "").split())


def _reconnaitre_dos_tresor(doc: Document) -> float:
    if not any(normaliser(_une_ligne(c)) == "tresor" for c in _visibles(doc, ("TEXTE",))):
        return 0.0
    if not any(c.groupe and c.nom in GROUPES_NUMEROS_DOS for c in doc.calques):
        return 0.0
    score = .7
    if any(c.groupe and c.nom == "TEXTE" for c in doc.calques):
        score += .1
    if any(not (c.groupe or c.est_texte) and normaliser(c.nom) == "tresor" and c.visible_effectif for c in doc.calques):
        score += .15
    return score


def _fond_calques(doc: Document) -> list | None:
    """Calques image visibles sans parent, du dessous au dessus, limités à la carte : le décor du dos classique, titre exclu.
    Aucun appel Qt ici (la lecture tourne dans un fil de travail) : l'aplatissement se fait à la création de la carte."""
    if abs(facteur_xcf(doc) - 1.0) > 1e-6:
        return None
    bx, by = (doc.largeur - LARGEUR_CARTE) // 2, (doc.hauteur - HAUTEUR_CARTE) // 2
    out = []
    for c in reversed(doc.calques):
        if c.groupe or c.est_texte or not c.visible_effectif or c.parents:
            continue
        px = doc.pixels(c)
        if px is not None:
            out.append((c.x - bx, c.y - by, px[0], px[1], px[2]))
    return out or None


def _extraire_dos_tresor(doc: Document, jets=None) -> Extrait:
    avert: list = []
    titre = next(iter(_visibles(doc, ("TEXTE",))), None)
    salle = next((c for c in _visibles(doc, dans="TEXTE") if normaliser(_une_ligne(c)).startswith("salle")), None)
    objectif = salle is not None and "OBJECTIF" in salle.parents
    coffre = [c for c in doc.calques if not (c.groupe or c.est_texte or not c.visible_effectif) and doc.pixels(c) is not None
              and normaliser(c.nom) == "tresor"]
    classique = salle is None and not coffre                  # ni salle ni coffre visibles : dos « Classique » (décor en pleine carte)
    variante = "dos_tresor_classique" if classique else "dos_tresor_objectif" if objectif else "dos_tresor_donjon"
    ex = Extrait("dos_tresor", doc.nom, "", avertissements=avert, variante=variante)
    if salle is None and not classique:
        avert.append(tr("Salle introuvable (calque « SALLE… » visible) : style Salle du donjon par défaut."))
    elif salle is not None:
        ex.champs["sous_titre.texte"] = _une_ligne(salle)
    if titre is not None:
        ex.champs["titre.texte"] = _une_ligne(titre)
    if classique:
        if titre is not None:                                 # zone du titre = boîte du calque (décalages de GIMP : x−3, y−4, largeur+7)
            ex.champs["titre.zone"] = [titre.x - 3, titre.y - 4, titre.w + 7, titre.h]
        contour = any(not (c.groupe or c.est_texte) and c.visible_effectif and c.nom.startswith("FOND_") and "TEXTE" in c.parents for c in doc.calques)
        ex.champs["titre.contour"] = {"ep": 10, "peinture": {"type": "couleur", "couleur": "#000000"}} if contour else None
        ex.fond = _fond_calques(doc)
    ligne3 = [c for c in _visibles(doc, dans="DONJON") if c is not salle]
    ex.champs["ligne3.actif"] = bool(ligne3) and not objectif and not classique
    if ligne3 and not objectif and not classique:
        ex.champs["ligne3.texte"] = _une_ligne(ligne3[0])
    valeur = next((c for c in _visibles(doc) if any(p in GROUPES_NUMEROS_DOS or p.split(" #")[0] in GROUPES_NUMEROS_DOS for p in c.parents)), None)
    ex.champs["valeur.actif"] = valeur is not None
    if valeur is not None:
        ex.champs["valeur.texte"] = _une_ligne(valeur)
    elif not classique:
        avert.append(tr("Aucune valeur D visible : dos sans valeur (à activer dans la carte)."))
    ex.titre = _une_ligne(valeur) if valeur is not None else "Dos trésor"
    for c in coffre[:1]:
        il = illustration_rognee(doc, c)
        if il is not None:
            ex.illustrations.append(il)
            ex.remplace_objets = True
    return ex


GROUPES_VALEURS_DOS = ("VALEUR D", "PARTIE", "NIVEAU")


def _titre_dos(doc: Document):
    """Calque texte visible BESTIAIRE ou EVENEMENT au premier niveau (titre d'un dos), ou None."""
    return next((c for c in _visibles(doc, ()) if normaliser(_une_ligne(c)) in ("bestiaire", "evenement")), None)


def _valeurs_dos_visibles(doc: Document) -> bool:
    return any(next(iter(_visibles(doc, dans=g)), None) is not None for g in GROUPES_VALEURS_DOS)


def _reconnaitre_dos_valeur(doc: Document) -> float:
    """Dos avec valeur D / partie / niveau. Gabarit complet : les trois groupes (0,7). Gabarit réduit (ex. événement de donjon en D66) :
    le groupe VALEUR D seul suffit, à condition qu'une valeur soit visible dans l'un des groupes."""
    groupes = {c.nom.split(" #")[0] for c in doc.calques if c.groupe}
    titre = _titre_dos(doc) is not None
    if set(GROUPES_VALEURS_DOS) <= groupes:
        return .7 + (.2 if titre else 0)
    if "VALEUR D" in groupes and _valeurs_dos_visibles(doc):
        return .5 + (.2 if titre else 0)
    return 0.0


def _reconnaitre_dos_simple(doc: Document) -> float:
    """Dos sans valeur : titre BESTIAIRE ou EVENEMENT visible, aucune valeur D / partie / niveau visible, gabarit non complet (sinon dos avec valeur)."""
    groupes = {c.nom.split(" #")[0] for c in doc.calques if c.groupe}
    if _titre_dos(doc) is None or set(GROUPES_VALEURS_DOS) <= groupes or _valeurs_dos_visibles(doc):
        return 0.0
    if any(g.startswith("MODIFIABLE") for g in groupes):
        return 0.0
    return .7


def _extraire_dos_simple(doc: Document, jets=None) -> Extrait:
    avert: list = []
    haut = _visibles(doc, ())
    titre = _titre_dos(doc)
    sous = next((c for c in haut if c is not titre), None)
    donjon = sous is not None and normaliser(_une_ligne(sous)) == "donjon"
    ex = Extrait("dos_simple", doc.nom, "", avertissements=avert, variante="dos_simple_donjon" if donjon else "dos_simple_catacombes")
    ex.champs["titre.texte"] = _une_ligne(titre)
    if sous is not None:
        ex.champs["sous_titre.texte"] = _une_ligne(sous)
    ex.titre = _une_ligne(titre)
    return ex


def _extraire_dos_valeur(doc: Document, jets=None) -> Extrait:
    avert: list = []
    haut = _visibles(doc, ())
    titre = next((c for c in haut if normaliser(_une_ligne(c)) in ("bestiaire", "evenement")), None)
    sous = next((c for c in haut if c is not titre), None)
    donjon = sous is not None and normaliser(_une_ligne(sous)) == "donjon"
    ex = Extrait("dos_valeur", doc.nom, "", avertissements=avert, variante="dos_valeur_donjon" if donjon else "dos_valeur_catacombes")
    if titre is None:
        avert.append(tr("Titre introuvable (BESTIAIRE ou EVENEMENT visible)."))
    else:
        ex.champs["titre.texte"] = _une_ligne(titre)
    if sous is not None:
        ex.champs["sous_titre.texte"] = _une_ligne(sous)
    for cle, groupe in (("valeur", "VALEUR D"), ("partie", "PARTIE"), ("niveau", "NIVEAU")):
        c = next(iter(_visibles(doc, dans=groupe)), None)
        ex.champs[f"{cle}.actif"] = c is not None
        if c is not None:
            ex.champs[f"{cle}.texte"] = _une_ligne(c)
    ex.titre = ex.champs.get("valeur.texte") or (_une_ligne(titre) if titre is not None else "Dos")
    return ex


LIBELLES_STYLES = {
    "evenement_simple": "Événement — Simple", "evenement_donjon": "Événement — Donjon (D66)", "tresor_classique": "Trésor — Classique", "tresor_donjon": "Trésor — Salle du donjon",
    "tresor_objectif": "Trésor — Salle d'objectif", "equipement_achete": "Équipement — Acheté", "equipement_base": "Équipement — Base",
    "monstre_parchemin": "Monstre — Parchemin", "monstre_degrade": "Monstre — Dégradé inférieur",
    "pouvoir_parchemin": "Sort — Parchemin",
    "piece_couloir": "Pièce — Couloir", "piece_donjon": "Pièce — Salle du donjon", "piece_objectif": "Pièce — Salle d'objectif",
    "bestiaire_parchemin": "Bestiaire — Parchemin", "bestiaire_degrade": "Bestiaire — Dégradé inférieur",
    "dos_tresor_donjon": "Dos de trésor — Salle du donjon", "dos_tresor_classique": "Dos de trésor — Classique", "dos_tresor_objectif": "Dos de trésor — Salle d'objectif",
    "dos_valeur_catacombes": "Dos — Catacombes (valeur, partie, niveau)", "dos_valeur_donjon": "Dos — Donjon (valeur, partie, niveau)",
    "dos_simple_catacombes": "Dos — Catacombes (simple)", "dos_simple_donjon": "Dos — Donjon (simple)",
    "passage_niveau": "Bestiaire — Passage de niveau", "passage_relance": "Bestiaire — Relancer sur le même niveau",
}

PROFILS = {
    "evenement": (_reconnaitre_evenement, _extraire_evenement),
    "evenement_donjon": (_reconnaitre_evenement_donjon, _extraire_evenement_donjon),
    "fiche": (_reconnaitre_fiche, _extraire_fiche),               # Trésor et Équipement acheté
    "sort": (_reconnaitre_sort, _extraire_sort),                  # sorts / pouvoirs : famille et niveau
    "bestiaire": (_reconnaitre_bestiaire, _extraire_bestiaire),   # fiche de monstre avec niveau (pastille)
    "monstre": (_reconnaitre_monstre, _extraire_monstre),         # présentation de monstre, événement avec monstre
    "piece": (_reconnaitre_piece, _extraire_piece),               # couloir, salle de donjon, pièce d'objectif
    "passage": (_reconnaitre_passage, _extraire_passage),         # passage de niveau, relancer sur le même niveau
    "dos_tresor": (_reconnaitre_dos_tresor, _extraire_dos_tresor),    # dos de trésor : salle, valeur D, coffre
    "dos_valeur": (_reconnaitre_dos_valeur, _extraire_dos_valeur),    # dos de bestiaire / événement : valeur D, partie, niveau
    "dos_simple": (_reconnaitre_dos_simple, _extraire_dos_simple),    # dos de bestiaire / événement sans valeur
}


def reconnaitre(doc: Document) -> tuple[str | None, float]:
    meilleur, score = None, 0.0
    for pid, (rec, _) in PROFILS.items():
        s = rec(doc)
        if s > score:
            meilleur, score = pid, s
    return (meilleur, score) if score >= .7 else (None, score)      # un simple « MODIFIABLE + REGLES » (0,6) n'est pas assez : ex. événement avec monstre


# --------------------------------------------------------------------------- contrôles communs
PREFIXES_CRITIQUES = ("Titre introuvable", "Calque REGLES introuvable", "Type de carte non reconnu", "Aucun texte de corps visible", "Corps du texte introuvable",
                      "Statistiques du monstre introuvables", "Niveau introuvable", "Aucun texte visible", "Type de pièce introuvable",
                      "Aucune illustration visible", "Plusieurs bandeaux visibles")
TEXTES_SANS_CHAMP = ("tirez immediatement", "placez la porte", BAS_PAR_DEFAUT)      # textes d'origine reconnus par un réglage du style, pas recopiés


def _a_plat(v) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return " ".join(_a_plat(x) for x in v)
    if isinstance(v, dict):
        return " ".join(_a_plat(x) for x in v.values())
    return ""


def textes_ignores(doc: Document, ex: Extrait) -> list[str]:
    """Lignes de texte VISIBLES du contenu (calques texte directement dans « MODIFIABLE… ») qu'on ne retrouve nulle part dans la carte :
    un calque lu mais non importé ne doit jamais passer inaperçu."""
    dest = normaliser(re.sub(r"<[^>]+>", "", _a_plat(ex.champs) + " " + ex.titre + " " + " ".join(t.get("markup", "") for t in ex.textes_libres)))
    perdus = []
    for c in doc.calques:
        if not (c.est_texte and c.visible_effectif and len(c.parents) == 1 and c.parents[0].startswith("MODIFIABLE")):
            continue
        for ligne in c.texte.replace("\r", "").split("\n"):
            n = normaliser(ligne)
            if len(n) > 2 and n not in dest and not n.startswith(TEXTES_SANS_CHAMP[:2]) and n != TEXTES_SANS_CHAMP[2]:
                perdus.append(f"« {ligne.strip()[:40]} » (calque {c.nom[:30]})")
                break
    return perdus


def extraire(doc: Document, profil: str | None = None, jets: dict | None = None) -> Extrait:
    """`jets` : table « jets pour toucher » du pack (contrôle de cohérence des fiches de monstre) ; facultative."""
    pid = profil or reconnaitre(doc)[0]
    if pid is None:
        raise ValueError("Gabarit non reconnu (pris en charge : " + ", ".join(PROFILS) + ").")
    ex = PROFILS[pid][1](doc, jets=jets)
    perdus = textes_ignores(doc, ex)
    if perdus:
        ex.avertissements.append(tr("Texte visible non importé : {t}", t=" ; ".join(perdus[:3]) + (" …" if len(perdus) > 3 else "") + "."))
    ex.critiques = [a for a in ex.avertissements if a.startswith(PREFIXES_CRITIQUES)]
    ex.empreinte = doc.empreinte
    ex.numeros = numeros_du_nom(doc.nom)
    if ex.numeros:
        ex.avertissements.append(tr("{n} exemplaires (cartes {c}).", n=len(ex.numeros), c=", ".join(ex.numeros)))
    if ex.profil == "piece":
        titre = _textes_piece(doc)[0]
    else:
        titre = next((c for c in doc.calques if c.est_texte and c.visible_effectif and c.nom in ("TITRE", "LE TITRE", "TITRE #1")
                      and c.parents[:1] and c.parents[0].startswith("MODIFIABLE")), None)
    ex.police_titre = next((s.police for s in (titre.segments if titre else []) if s.police and s.texte.strip()), None)
    return ex
