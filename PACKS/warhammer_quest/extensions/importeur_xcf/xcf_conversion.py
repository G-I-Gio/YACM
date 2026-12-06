"""Données extraites -> cartes YACM (format 4) et fichiers d'images du projet. Utilise Qt (QImage) pour écrire les PNG."""
from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

from PySide6.QtGui import QImage

from yacm_engine.i18n import tr
from yacm_engine.changement_format import etirer_objet, etirer_zone, etirer_zone_texte, instances_texte
from xcf_extraction import HAUTEUR_CARTE, LARGEUR_CARTE, Extrait, Illustration, nom_exemplaire, normaliser, slug

DOSSIER_ILLUSTRATIONS = "ILLUSTRATIONS"
MARGE_CONTOUR = 8


def _facteurs(pack) -> tuple[float, float]:
    """Étirement du repère des XCF (carte d'origine de 768×1152) vers le format de la carte du pack."""
    return pack.format[0] / LARGEUR_CARTE, pack.format[1] / HAUTEUR_CARTE


def etirer_extrait(pack, ex: Extrait, type_id=None) -> None:
    """Amène en place ce que l'extraction a lu (repère du XCF) au format du pack : zones, illustrations (position, taille), encarts de texte."""
    sx, sy = _facteurs(pack)
    if abs(sx - 1) < 1e-9 and abs(sy - 1) < 1e-9:
        return
    textes = instances_texte(pack, type_id)
    for cle, v in ex.champs.items():
        if cle.endswith(".zone"):
            ex.champs[cle] = (etirer_zone_texte if cle[:-5] in textes else etirer_zone)(v, sx, sy)
    for il in ex.illustrations:                              # le centre suit l'étirement ; l'image garde ses proportions (échelle de l'objet : voir `construire_carte`)
        il.x, il.y = il.x * sx, il.y * sy
    for t in ex.textes_libres:
        etirer_objet(t, sx, sy)


def png_octets(il: Illustration) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    img = QImage(il.rgba, il.w, il.h, il.w * 4, QImage.Format_RGBA8888).copy()
    if abs(il.echelle - 1.0) > 1e-6:                        # XCF 1024×1536 : pixels copiés dans le deck à l'échelle de la carte d'origine (768×1152)
        from PySide6.QtCore import Qt
        img = img.scaled(max(1, round(il.w * il.echelle)), max(1, round(il.h * il.echelle)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def ecrire_illustration(il: Illustration, ressources: Path, base: str) -> str:
    """Écrit le PNG dans `<ressources>/images/ILLUSTRATIONS/` sans jamais écraser un autre fichier ; renvoie le chemin relatif du pack."""
    dossier = Path(ressources) / "images" / DOSSIER_ILLUSTRATIONS
    dossier.mkdir(parents=True, exist_ok=True)
    data = png_octets(il)
    n = 1
    while True:
        f = dossier / (f"{base}.png" if n == 1 else f"{base}_{n}.png")
        if not f.exists():
            f.write_bytes(data)
            break
        if f.read_bytes() == data:
            break                                           # déjà là, identique : on réutilise
        n += 1
    return f"{DOSSIER_ILLUSTRATIONS}/{f.name}"


def _json_du_pack(pack, sous_dossier: str):
    """Contenu des fichiers JSON d'un dossier du pack (livré puis personnel)."""
    for base in (getattr(pack, "dir", None), getattr(pack, "user", None)):
        if base is None or not (Path(base) / sous_dossier).is_dir():
            continue
        for f in sorted((Path(base) / sous_dossier).glob("*.json")):
            try:
                yield json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue


def mention_du_pack(pack, texte: str) -> str:
    """Mention du pied telle que le pack la propose (retours à la ligne compris) si elle correspond au texte du XCF, sinon le texte."""
    cible = normaliser(texte)
    for liste in _json_du_pack(pack, "mentions"):
        for m in liste.get("mentions", []):
            if normaliser(m) == cible:
                return m
    return texte


def degrade_du_pack(pack, nom: str) -> dict | None:
    for d in _json_du_pack(pack, "degrades"):
        if normaliser(d.get("nom", "")) == normaliser(nom):
            return {"type": "degrade", "nom": d["nom"], "stops": copy.deepcopy(d["stops"])}
    return None


def marge_contour_auto(ws, carte: dict, de=8, a=48, pas=4) -> float | None:
    """Plus petite marge de contour (de..a) qui évite qu'une ligne de texte « saute » sous l'illustration.
    La mise en page ne fait pas couler le texte d'un côté quand l'illustration, prise en entier, laisse au moins 120 px de CHAQUE côté
    (`ArtMask.au_milieu`) : les lignes passent alors dessous. Une marge plus large réduit l'espace libre sous ce seuil. Une image collée à un bord
    n'est jamais « au milieu » (même si elle est étroite par endroits) : rien à régler. Renvoie None si aucune marge ne règle le cas
    (on garde alors la marge de départ)."""
    from yacm_engine.draw import build_mask
    objets = [o for o in carte["objets"] if o.get("contour")]
    zone = carte["valeurs"].get("flux.zone") or etirer_zone([14, 140, 740, 770], *_facteurs(ws.pack))
    gauche, droite, haut, bas = zone[0], zone[0] + zone[2], zone[1], zone[1] + zone[3] + 150
    pas_ligne = 30

    def trous(marge):
        for o in objets:
            o["marge"] = marge
        masque, m = build_mask(objets, ws.pack, *ws.pack.format)
        if masque is None:
            return 0
        n = 0
        for y in range(int(haut), int(bas), pas_ligne // 2):
            mn, mx = masque.extent(y, y + pas_ligne, m)
            if mn is not None and masque.au_milieu(gauche, droite, m):      # même règle que la mise en page : silhouette entière
                n += 1
        return n

    if not objets:
        return None
    depart = trous(de)
    if depart == 0:
        return de
    for marge in range(de + pas, a + 1, pas):
        if trous(marge) == 0:
            return marge
    for o in objets:
        o["marge"] = de
    return None


def famille_installee(pack, nom: str) -> str | None:
    """Nom exact de la police `nom` si elle est fournie par le pack (ou son dossier utilisateur) ou installée sur le système, sinon None."""
    from PySide6.QtGui import QFontDatabase
    voulu = normaliser(nom).replace(" ", "")
    for fam in list(pack.font_sources()) + list(QFontDatabase.families()):
        if normaliser(fam).replace(" ", "") == voulu:
            return fam
    return None


def verifier_police(ws, ex: Extrait) -> None:
    """Police du titre lue dans le XCF : adoptée si elle est disponible et diffère de celle du style, signalée sinon. Idempotent."""
    nom = ex.police_titre
    if not nom or "titre.police" in ex.champs:
        return
    style = ws.new_card(ex.variante)["valeurs"].get("titre.police") or ws.pack.defauts.get("police") or ""
    if normaliser(nom).replace(" ", "") == normaliser(style).replace(" ", ""):
        return
    fam = famille_installee(ws.pack, nom)
    if fam is not None:
        ex.champs["titre.police"] = fam
    else:
        msg = f"Police du titre « {nom} » absente du pack : police du style conservée (ajoutez-la dans le dossier polices)."
        if msg not in ex.avertissements:
            ex.avertissements.append(msg)


def _boite_opaque(img) -> tuple[int, int, int, int] | None:
    """Rectangle (x0, y0, x1, y1) de la partie non transparente d'une image (QImage), ou None (même critère que l'extraction : alpha > 0)."""
    from PySide6.QtGui import QImage
    im = img.convertToFormat(QImage.Format_RGBA8888)
    w, h = im.width(), im.height()
    alpha = bytes(im.constBits())[3::4] if im.bytesPerLine() == w * 4 else b"".join(bytes(im.constScanLine(y))[3:w * 4:4] for y in range(h))
    haut = bas = None
    gauche, droite = w, 0
    for y in range(h):
        ligne = alpha[y * w:(y + 1) * w]
        if not any(ligne):
            continue
        haut = y if haut is None else haut
        bas = y
        gauche = min(gauche, next(i for i, a in enumerate(ligne) if a))
        droite = max(droite, w - next(i for i, a in enumerate(reversed(ligne)) if a))
    return None if haut is None else (gauche, haut, droite, bas + 1)


def _meme_illustration(pack, carte: dict, il, tol: int = 16) -> bool:
    """L'illustration du XCF (repère d'origine, non étirée) est-elle l'image libre du style (même taille visible, même position de son centre) ?
    L'image du style est ramenée à ce repère : le rognage à la carte se fait comme à la lecture du XCF."""
    sx, sy = _facteurs(pack)
    for o in carte.get("objets", []):
        if o.get("kind") != "image":
            continue
        img = pack.image(o.get("fichier"))
        boite = _boite_opaque(img) if img is not None else None
        if not boite:
            continue
        e, ox, oy = o.get("echelle", 1.0) / sx, o["x"] / sx, o["y"] / sy
        x0, y0 = ox + (boite[0] - img.width() / 2) * e, oy + (boite[1] - img.height() / 2) * e
        x1, y1 = ox + (boite[2] - img.width() / 2) * e, oy + (boite[3] - img.height() / 2) * e
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, LARGEUR_CARTE), min(y1, HAUTEUR_CARTE)       # l'illustration importée est limitée à la carte
        if (abs((x1 - x0) - il.w * il.echelle) <= tol and abs((y1 - y0) - il.h * il.echelle) <= tol
                and abs((x0 + x1) / 2 - il.x) <= tol and abs((y0 + y1) / 2 - il.y) <= tol):
            return True
    return False


def _meme_fond(pack, chemin: str | None, il, tol: int = 6) -> bool:
    """Le décor aplati du XCF est-il l'image de fond du style (écart moyen par canal inférieur à `tol`) ?"""
    img = pack.image(chemin) if chemin else None
    if img is None or (img.width(), img.height()) != (il.w, il.h):
        return False
    from PySide6.QtGui import QImage
    conv = img.convertToFormat(QImage.Format_RGBA8888)
    a = bytes(conv.constBits())
    b = il.rgba
    pas = 97                                                 # échantillon de pixels : assez fin pour un décor, rapide
    ecart = sum(abs(a[i] - b[i]) for i in range(0, min(len(a), len(b)), pas))
    return ecart / max(1, len(range(0, min(len(a), len(b)), pas))) <= tol


def _aplatir(calques: list) -> Illustration:
    from PySide6.QtGui import QColor, QImage, QPainter
    W, H = 768, 1152
    img = QImage(W, H, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    for x, y, w, h, b in calques:
        p.drawImage(x, y, QImage(b, w, h, w * 4, QImage.Format_RGBA8888).copy())
    p.end()
    conv = img.convertToFormat(QImage.Format_RGBA8888)            # gardé dans une variable : un temporaire libéré avant la copie plante sous Windows
    rgba = bytes(conv.constBits())[:W * H * 4]
    del p, img
    return Illustration("fond", W / 2, H / 2, W, H, rgba, "fond")


def _importer_fond(ws, carte: dict, ex: Extrait, ressources: Path) -> None:
    """Fond du XCF : gardé tel quel si c'est celui du style, sinon écrit dans `images/FONDS/` et branché sur `image_fond`."""
    fond = _aplatir(ex.fond)
    if _meme_fond(ws.pack, carte["valeurs"].get("image_fond.image"), fond):
        return
    dossier = Path(ressources) / "images" / "FONDS"
    dossier.mkdir(parents=True, exist_ok=True)
    data = png_octets(fond)
    base = "fond_" + slug(Path(ex.fichier).stem)
    n = 1
    while True:
        f = dossier / (f"{base}.png" if n == 1 else f"{base}_{n}.png")
        if not f.exists():
            f.write_bytes(data)
            break
        if f.read_bytes() == data:
            break
        n += 1
    carte["valeurs"]["image_fond.image"] = f"FONDS/{f.name}"
    carte["valeurs"]["image_fond.actif"] = True
    ex.avertissements.append(tr("Décor différent de celui du style : importé comme image de fond de la carte."))


def _poser_illustrations(ws, carte: dict, ex: Extrait, origine: Extrait, ressources: Path, contour: bool) -> None:
    """Illustrations du XCF -> objets image de la carte (centre étiré au format du pack, image à l'échelle du pack) ; celle du style est gardée si c'est la même."""
    if ex.remplace_objets and ex.illustrations:
        if _meme_illustration(ws.pack, carte, origine.illustrations[0]):
            ex.illustrations = origine.illustrations = []    # c'est celle du style (même taille, même place) : on la garde, elle reste verrouillée et remplaçable
        else:
            carte["objets"] = [o for o in carte["objets"] if o.get("kind") != "image"]
            ex.avertissements.append(tr("Illustration différente de celle du style : importée à la place, position conservée."))
    base = slug(ex.titre)
    for k, il in enumerate(ex.illustrations, 1):
        nom = base if len(ex.illustrations) == 1 else slug(f"{base}_{il.nom}")
        fichier = ecrire_illustration(il, ressources, nom)
        carte["objets"].append({"id": f"o{k}", "kind": "image", "nom": nom, "fichier": fichier, "contour": contour, "marge": MARGE_CONTOUR,
                                "verrou": False, "x": int(round(il.x)), "y": int(round(il.y)), "echelle": round(_facteurs(ws.pack)[0], 4), "rot": 0,
                                "dessus": False, "visible": True})


def construire_carte(ws, ex: Extrait, ressources: Path, contour: bool = True) -> dict:
    """Carte YACM prête à être enregistrée (les images sont écrites dans `ressources`)."""
    carte = ws.new_card(ex.variante)
    verifier_police(ws, ex)
    origine = ex
    ex = dataclasses.replace(ex, champs=copy.deepcopy(ex.champs), textes_libres=copy.deepcopy(ex.textes_libres),      # l'extraction reste dans le repère du XCF ;
                             illustrations=[dataclasses.replace(il) for il in ex.illustrations])                       # la carte est au format du pack (avertissements partagés)
    etirer_extrait(ws.pack, ex, carte.get("type"))
    champs = copy.deepcopy(ex.champs)
    if ex.divergences and ex.choix_jets == "calcule":        # jets importés différents de la table : l'utilisateur préfère les valeurs calculées
        for d in ex.divergences:
            m = champs["monstres.monstres"][d["monstre"]]
            m["toucher_auto"], m["toucher"] = True, [""] * 10
    couleur = champs.pop("bas.couleur", None)
    numero = champs.pop("bas.numero", None)
    if numero is not None:                                   # « ÉVÈNEMENT 11 - Livre… » : on garde le texte du style, avec le numéro du XCF
        import re as _re
        modele = str(carte["valeurs"].get("bas.texte") or "")
        champs["bas.texte"] = _re.sub(r"\d+", numero, modele, count=1) if _re.search(r"\d+", modele) else f"{modele} {numero}".strip()
    for cle, etat in (ex.etats or {}).items():
        carte.setdefault("etats", {})[cle] = etat
    if "bas.texte" in champs:
        champs["bas.texte"] = mention_du_pack(ws.pack, champs["bas.texte"])
    if couleur:                                              # couleur de la mention : celle du style, sauf si le XCF en choisit une autre
        actuelle = (carte["valeurs"].get("bas.peinture") or {}).get("nom", "")
        if normaliser(actuelle) != normaliser(couleur):
            deg = degrade_du_pack(ws.pack, couleur)
            if deg is not None:
                champs["bas.peinture"] = deg
            else:
                ex.avertissements.append(tr("Couleur du pied « {c} » absente du pack : couleur du style conservée.", c=couleur))
    for cle in ("titre.zone", "titre.contour"):             # identique au style : rien à stocker dans la carte
        if cle in champs and champs[cle] == carte["valeurs"].get(cle):
            del champs[cle]
    for cle, val in champs.items():
        carte["valeurs"][cle] = copy.deepcopy(val)
    if ex.fond is not None:
        _importer_fond(ws, carte, ex, ressources)
    carte["import"] = {"fichier": ex.fichier, "empreinte": ex.empreinte}      # origine de la carte : sert à repérer un fichier déjà importé
    if ex.profil in ("piece", "passage", "dos_tresor", "dos_valeur", "dos_simple"):
        contour = False                                      # l'illustration est sous le texte (pièce, dos) ou sous le cadre (passage de niveau) : rien à contourner
    _poser_illustrations(ws, carte, ex, origine, ressources, contour)
    for t in ex.textes_libres:                               # encarts de texte libres (ex. « Placez la porte… » tourné)
        o = ws.make_text_object(carte)
        o.update(copy.deepcopy(t))
        o["couleur"] = {"type": "couleur", "couleur": t.get("couleur") or "#000000"}
        carte["objets"].append(o)
    if contour and any(o.get("contour") for o in carte["objets"]):
        couches = list(ws.pack.layers)                       # les images viennent d'être écrites : elles doivent être visibles du pack
        if Path(ressources) not in couches:
            ws.pack.set_layers([Path(ressources)] + couches)
        try:
            marge = marge_contour_auto(ws, carte)
        finally:
            ws.pack.set_layers(couches)
        if marge is not None and marge != MARGE_CONTOUR:
            ex.avertissements.append(tr("Marge de contour portée à {m} px pour éviter un trou dans le texte.", m=int(marge)))
    return carte


def cartes_importees(ws) -> dict[str, list[str]]:
    """Fichiers XCF déjà importés dans le deck ouvert : {empreinte du fichier: [noms des cartes]} (lu dans la clé « import » de chaque carte)."""
    from yacm_engine import fichiers
    out: dict[str, list[str]] = {}
    if ws.project is None:
        return out
    for f in fichiers.cartes_dans(ws.project):
        try:
            carte = (fichiers.read(f).get("carte") or {})
        except Exception:
            continue
        emp = (carte.get("import") or {}).get("empreinte")
        if emp:
            out.setdefault(emp, []).append(f.stem)
    return out


def importer(ws, extraits: list[Extrait], contour: bool = True, progression=None, exemplaires: bool = True) -> list[Path]:
    """Crée une carte par extrait dans le deck ouvert. Les cartes existantes ne sont jamais touchées (noms uniques).
    `exemplaires` : une carte par numéro du nom de fichier (« 12-65.xcf » : cartes 12 et 65). `progression(i, n, titre)` est appelée avant chaque carte (i de 0 à n) ; si elle renvoie False, l'import s'arrête (les cartes déjà créées restent)."""
    if ws.project is None:
        raise ValueError("Aucun deck ouvert.")
    ressources = ws.project / "ressources"
    ressources.mkdir(exist_ok=True)
    ws.apply_layers()                                        # la couche « ressources » du deck devient visible pour le pack
    crees, pris, fait = [], set(), 0
    for i, ex in enumerate(extraits):
        if progression is not None and progression(i, len(extraits), ex.titre) is False:
            break
        carte = construire_carte(ws, ex, ressources, contour)
        numeros = ex.numeros if exemplaires and len(ex.numeros) > 1 else [None]      # « 1-2-3-4.xcf » : une carte identique par numéro
        for n in numeros:
            nom = (nom_exemplaire(ex.fichier, n) if n else None) or slug(ex.titre) + (f"_{n}" if n else "")      # « 52-53-54_PART_3 » : 52_PART_3, 53_PART_3…
            chemin = ws.unique_card_path(nom, pris)
            pris.add(chemin.name)
            ws.save_card(copy.deepcopy(carte), chemin)
            crees.append(chemin)
        fait = i + 1
    if progression is not None:
        progression(fait, len(extraits), "")
    return crees
