"""Évaluation du graphe d'un type de carte (voir SPEC_V4_WORKFLOW.md, sections 4 à 6).

Type  : {"id", "nom", "format"?, "graphe": {instance: {"noeud", "etat"?, "etats"?, "entrees"?, "nom"?, "role"?, "ui"?}}, "pile"?}
Carte : {"format": 4, "pack", "type", "valeurs": {"instance.entrée": valeur}, "etats": {clé: état}, "objets": […], …}

Valeur d'une entrée : carte (`valeurs`) > graphe (`entrees`) > défaut du nœud. Un lien vers la sortie d'un nœud évalué
plus tôt s'écrit {"lien": ["instance", "sortie"]}. Un jeton « $defauts.x » / « $images.x » est résolu par le pack.
"""
from __future__ import annotations

import contextlib
import traceback

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter

from .draw import Report, build_mask, seuils_mise_en_page
from .i18n import tr
from .langues import traduire_valeur
from .nodes import CodeNotAllowed
from .valeurs_typees import corrige
from .carte_saine import assainir

NANQUE = object()                                    # « aucune valeur » (distinct de None, qui est une valeur)



def pile_of(t: dict) -> list[str]:
    """Ordre de dessin (du fond vers le dessus) : `pile` du type, sinon ordre de déclaration du graphe."""
    graphe = t.get("graphe", {})
    return [i for i in (t.get("pile") or list(graphe)) if i in graphe]


class Root:
    """État partagé par toutes les instances pendant le rendu d'une carte."""

    _traduction = None                                    # table des textes de carte, lue à la demande

    def __init__(self, card, pack, t, p, rep, W, H, scale):
        self.card, self.pack, self.t, self.p, self.rep = card, pack, t, p, rep
        self.W, self.H, self.scale = W, H, scale
        self.sorties: dict[str, dict] = {}
        rep.sorties = self.sorties          # sorties de chaque instance (le rapport les garde pour l'interface : valeur d'un champ lié)
        self._mask, self._objs, self.ordre_actif = None, None, False

    @property
    def traduction(self) -> dict[str, str]:
        """Textes de carte de la langue de la carte (vide : français ou langue non fournie)."""
        if self._traduction is None:
            self._traduction = self.pack.table_carte(self.card.get("langue"))
        return self._traduction

    def objs(self):
        if self._objs is None:
            self._objs = [o for o in self.card.get("objets", []) if o.get("visible", True)]
        return self._objs

    def mask(self):
        """(ArtMask | None, marge) des objets « contour » — calculé à la demande."""
        if self._mask is None:
            self._mask = build_mask(self.objs(), self.pack, self.W, self.H)
        return self._mask


class Ctx:
    """Contexte d'une instance de nœud, passé à rendu(ctx)."""

    def __init__(self, root: Root, inst_id: str, inst: dict, node):
        self.root, self.inst, self.node, self.id = root, inst, node, inst_id
        self.p, self.rep, self.pack, self.card = root.p, root.rep, root.pack, root.card
        self.W, self.H = root.W, root.H
        self.nom = inst.get("nom") or node.nom
        self.sorties: dict = {}

    # -- valeurs
    def _resolve(self, v):
        if isinstance(v, str) and v.startswith("$"):
            return self.pack.token(v)
        if isinstance(v, dict) and "lien" in v:
            src, out = v["lien"]
            return (self.root.sorties.get(src) or {}).get(out)
        return v

    def resoudre(self, v):
        """Valeur d'un jeton (« $pack... ») ou d'un lien (`{"lien": [instance, sortie]}`) ; toute autre valeur telle quelle."""
        return self._resolve(v)

    def v(self, name: str, defaut=None):
        """Valeur de l'entrée `name` : carte > graphe > défaut du nœud > `defaut`."""
        spec = self.node.entrees.get(name)
        val, ok = corrige(spec.get("type") if spec else None, self._brute(name))
        if ok and val is not NANQUE and not (val is None and spec and spec.get("defaut") is not None):          # None : « pas de valeur » = le défaut du nœud
            return val
        if spec is not None and "defaut" in spec:                           # valeur d'un autre type que l'entrée : défaut du nœud
            return self._resolve(traduire_valeur(spec["defaut"], self.root.traduction) if self.root.traduction else spec["defaut"])
        return defaut

    def _brute(self, name: str):
        """Valeur de l'entrée avant contrôle de type : carte > graphe > défaut du nœud (`NANQUE` si aucun)."""
        addr = f"{self.id}.{name}"
        vals = self.card.get("valeurs") or {}
        ent = self.inst.get("entrees") or {}
        if isinstance(ent.get(name), dict) and "lien" in ent[name]:          # entrée liée par le type : le lien l'emporte sur une valeur de carte
            return self._resolve(ent[name])
        if addr in vals:
            return vals[addr]
        if name in ent:
            return self._resolve(ent[name])
        spec = self.node.entrees.get(name)
        if spec is not None and "defaut" in spec:
            return self._resolve(traduire_valeur(spec["defaut"], self.root.traduction) if self.root.traduction else spec["defaut"])
        return NANQUE

    def v_de(self, inst_id: str, name: str, defaut=None):
        """Valeur de l'entrée `name` d'une AUTRE instance du graphe (même résolution que `v`), ou `defaut` si l'instance n'existe pas."""
        inst = (self.root.t.get("graphe") or {}).get(inst_id)
        node = self.pack.node_of(inst) if inst else None
        return Ctx(self.root, inst_id, inst, node).v(name, defaut) if node is not None else defaut

    # -- états
    def etat(self, key: str | None = None) -> str:
        key = key or self.id
        st = (self.card.get("etats") or {}).get(key)
        if st is None:
            _, _, sub = key.partition(".")
            if sub:
                st = ((self.inst.get("etats") or {}).get(sub)
                      or (self.node.spec.get("elements") or {}).get(sub, {}).get("defaut"))
            else:
                st = self.inst.get("etat") or self.node.etat_defaut()
        return st if st in ("oui", "option", "non") else "option"

    def visible(self, key: str | None = None) -> bool:
        """« oui » : toujours ; « non » : jamais ; « option » : selon la case `<clé>.actif` de la carte."""
        key = key or self.id
        if "." not in key and key != self.id and key in self.root.t.get("graphe", {}):
            return self._other(key)
        st = self.etat(key)
        if st != "option":
            return st == "oui"
        return bool((self.card.get("valeurs") or {}).get(f"{key}.actif", self.node.actif_defaut()))

    def _other(self, inst_id: str) -> bool:
        inst = self.root.t["graphe"][inst_id]
        node = self.pack.node_of(inst)
        if node is None:
            return False
        return Ctx(self.root, inst_id, inst, node).visible()

    # -- services
    def mask(self):
        return self.root.mask()

    def objs(self):
        return self.root.objs()

    def image(self, rel):
        return self.pack.image(rel)

    def rotation(self) -> float:
        """Angle (degrés) de l'élément, entrée `rotation` de l'instance (0 si le nœud n'en déclare pas)."""
        try:
            return float(self.v("rotation") or 0.0)
        except (TypeError, ValueError):
            return 0.0

    @contextlib.contextmanager
    def tourne(self, cx: float, cy: float):
        """Dessine dans le bloc avec le repère pivoté de `rotation()` autour de (cx, cy) ; sans effet si l'angle est nul."""
        a = self.rotation()
        if not a:
            yield
            return
        self.p.save()
        self.p.translate(cx, cy)
        self.p.rotate(a)
        self.p.translate(-cx, -cy)
        try:
            yield
        finally:
            self.p.restore()

    def seuils(self) -> dict:
        """Seuils de mise en page de la carte (proportionnels à sa largeur, ou fixés par le pack)."""
        return seuils_mise_en_page(self.W, self.pack.defauts.get("mise_en_page"))

    def table(self, name: str) -> dict:
        return self.pack.table(name)

    def module(self, noeud: str, fichier: str = "lib.py"):
        """Module Python d'un autre nœud (aides communes à plusieurs nœuds d'un pack) ; None s'il n'existe pas."""
        n = self.pack.nodes.get(noeud)
        return n._load_py(fichier) if n else None


MARGE_NIVEAUX = ("pack", "type", "style", "carte")


def _marge_valide(m) -> dict:
    """Réglage de marge nettoyé : `px` et `rayon` (arrondi des coins du dessin, en px de la carte ; nombres ≥ 0) et `couleur` (« auto » ou « #rrggbb »).
    Les clés absentes ou invalides sont ignorées."""
    out = {}
    if isinstance(m, dict):
        for cle in ("px", "rayon"):
            if isinstance(m.get(cle), (int, float)) and not isinstance(m[cle], bool) and m[cle] >= 0:
                out[cle] = float(m[cle])
        c = m.get("couleur")
        if c == "auto" or (isinstance(c, str) and len(c) == 7 and c.startswith("#")):
            out["couleur"] = c
    return out


def marge_heritee(card: dict, pack, jusqu_a: str = "style") -> dict:
    """Marge qui s'applique à une carte avant son propre réglage : pack (`defauts.marge`), puis type (`marge` du type), puis style (`marge` du style).
    Chaque niveau ne remplace que les clés qu'il donne. Renvoie {"px", "couleur", "rayon"} (défauts : 0 px, « auto », 0 = coins droits)."""
    t = pack.types.get(card.get("type")) or {}
    ids = [card.get("variante"), (card.get("style_origine") or {}).get("id")]            # la variante, puis le style appliqué par-dessus (style perso)
    styles = [pack.styles.get(i) or {} for n, i in enumerate(ids) if i and i not in ids[:n]]
    out = {"px": 0.0, "couleur": "auto", "rayon": 0.0}
    for n in MARGE_NIVEAUX:
        if n == "style":
            for st in styles:
                out.update(_marge_valide(st.get("marge")))
        else:
            out.update(_marge_valide({"pack": (pack.defauts or {}).get("marge"), "type": t.get("marge"), "carte": card.get("marge")}[n]))
        if n == jusqu_a:
            break
    return out


def marge_du_style(card: dict, pack, W: float, H: float):
    """Marge de la carte (pack › type › style › carte) : le dessin est rendu réduit, centré, dans un cadre de la couleur choisie (« auto » :
    calculée sur le tour du dessin, comme le fond perdu de l'export). Renvoie (décalage x, décalage y, échelle, couleur ou None si auto, rayon des coins), ou None.
    L'échelle est la même sur les deux axes : le dessin n'est pas déformé."""
    m = marge_heritee(card, pack, "carte")
    if m["px"] <= 0 or 2 * m["px"] >= min(W, H):
        return None
    k = min((W - 2 * m["px"]) / W, (H - 2 * m["px"]) / H)
    return ((W - W * k) / 2, (H - H * k) / 2, k, None if m["couleur"] == "auto" else m["couleur"], m["rayon"])


def _couleurs_tour(dessin: QImage, w: int, h: int) -> tuple[QColor, QColor]:
    """Couleurs de la marge automatique : médianes des bords haut et bas du dessin (la marge est un dégradé vertical de l'une à l'autre : elle prolonge un fond en dégradé, et reste unie si les deux se ressemblent)."""
    def mediane(y):
        pts = [c for c in (dessin.pixel(x, y) for x in range(0, w, 2)) if (c >> 24) > 200] or [0xff000000]
        return QColor(*(sorted((c >> sh) & 255 for c in pts)[len(pts) // 2] for sh in (16, 8, 0)))
    return mediane(1), mediane(h - 2)


def _rendu_avec_marge(card: dict, pack, scale: float, taille: tuple, marge: tuple, with_report: bool):
    """Carte posée sur sa marge : le dessin est rendu seul, à une taille entière (ses bords tombent sur des pixels : pas de ligne claire due au lissage)."""
    W, H = taille
    k = marge[2]
    wi, hi = max(1, round(W * k * scale)), max(1, round(H * k * scale))
    dessin, rep = render_card(card, pack, scale * k, True, _sans_marge=True, _taille=(wi, hi))
    img = QImage(int(W * scale), int(H * scale), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(marge[3]) if marge[3] else QColor("#000000"))
    q = QPainter(img)
    if not marge[3] and wi > 8 and hi > 8:
        haut, bas = _couleurs_tour(dessin, wi, hi)
        degrade = QLinearGradient(0, 0, 0, img.height())
        degrade.setColorAt(0.0, haut)
        degrade.setColorAt(1.0, bas)
        q.fillRect(QRectF(0, 0, img.width(), img.height()), QBrush(degrade))
    x, y, r = round(marge[0] * scale), round(marge[1] * scale), min(marge[4] * scale, wi / 2, hi / 2)
    if r >= 0.5:                                                        # coins arrondis : le dessin est la brosse d'un rectangle arrondi (seuls les quarts de cercle sont lissés)
        q.setRenderHint(QPainter.Antialiasing)
        q.setPen(Qt.NoPen)
        q.translate(x, y)
        q.setBrush(QBrush(dessin))
        q.drawRoundedRect(QRectF(0, 0, wi, hi), r, r)
    else:
        q.drawImage(x, y, dessin)
    q.end()
    rep.marge = marge[:3]
    return (img, rep) if with_report else img


def _en_langue(card: dict, t: dict, pack, rep) -> tuple[dict, dict]:
    """(carte, type) dont les textes imprimés sont dans la langue de la carte ; un avertissement si le pack ne la fournit pas (rendu en français)."""
    if not pack.fournit(card.get("langue")):
        rep.warnings.append(tr("Le pack ne fournit pas la langue « {l} » : cartes rendues en français", l=card.get("langue")))
    return pack.pour_langue(card, t)


def _peindre(card: dict, pack, t: dict, rep, img, scale: float) -> None:
    """Dessine le graphe de la carte dans `img` ; le peintre est toujours terminé, même si une erreur interrompt le dessin (sinon Qt détruit l'image en cours de peinture et plante)."""
    W, H = pack.format_of(t["id"])
    p = QPainter(img)
    try:
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        p.scale(img.width() / W, img.height() / H)
        root = Root(card, pack, t, p, rep, W, H, scale)
        from . import ordre
        seq, custom = ordre.sequence(pack, card, t)
        root.ordre_actif = custom
        feuilles = _executer_pile(root, t, img, custom)
        root.p = p
        if custom:
            _composer(root, seq, feuilles)
    finally:
        if p.isActive():
            p.end()


def _executer_pile(root: Root, t: dict, img, custom: bool) -> dict:
    """Exécute les nœuds de la pile ; avec un ordre de dessin personnalisé, chacun dessine sur sa propre feuille (renvoyées par instance)."""
    graphe, feuilles = t.get("graphe", {}), {}
    sx, sy = img.width() / root.W, img.height() / root.H
    for iid in pile_of(t):
        inst = graphe[iid]
        node = root.pack.node_of(inst)
        if node is None:
            root.rep.warnings.append(tr("Nœud introuvable : {m}", m=inst["noeud"]))
            continue
        sp = None
        if custom:
            feuilles[iid] = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
            feuilles[iid].fill(Qt.transparent)
            sp = QPainter(feuilles[iid])
            sp.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
            sp.scale(sx, sy)
            root.p = sp
        try:
            _executer_noeud(root, iid, inst, node)
        finally:
            if sp is not None:
                sp.end()
    return feuilles


def _executer_noeud(root: Root, iid: str, inst: dict, node) -> None:
    try:
        c = Ctx(root, iid, inst, node)
        fn = node.rendu()
        if fn:
            out = fn(c)
            root.sorties[iid] = out if isinstance(out, dict) else c.sorties
    except CodeNotAllowed:
        root.rep.warnings.append(tr("Nœud « {m} » : le code du pack n'est pas autorisé (non exécuté)", m=iid))
    except Exception as exc:                      # un nœud défectueux ne doit pas bloquer toute la carte
        traceback.print_exc()
        root.rep.warnings.append(tr("Nœud « {m} » : erreur ({e})", m=iid, e=exc))


def _composer(root: Root, seq: list, feuilles: dict) -> None:
    """Ordre de dessin personnalisé : empile les feuilles des nœuds et les objets libres dans l'ordre choisi."""
    from . import ordre
    from .draw import draw_object
    p, rep = root.p, root.rep
    objets = {str(o["id"]): o for o in root.objs()}
    for tok in seq:
        if tok.startswith(ordre.OBJ):
            o = objets.get(tok[len(ordre.OBJ):])
            if o is not None:
                draw_object(p, o, root.pack, rep, root.objs(), root.W)
        elif tok in feuilles:
            p.save()
            p.resetTransform()
            p.drawImage(0, 0, feuilles[tok])
            p.restore()
    pos = {tok: i for i, tok in enumerate(seq)}      # objet le plus haut en premier lors d'un clic : l'aperçu parcourt `items` à l'envers
    objs_items = sorted((i for i in rep.items if i["key"].startswith(ordre.OBJ)), key=lambda i: pos.get(i["key"], 0))
    it = iter(objs_items)
    rep.items[:] = [next(it) if i["key"].startswith(ordre.OBJ) else i for i in rep.items]


def render_card(card: dict, pack, scale: float = 1.0, with_report: bool = False, _sans_marge: bool = False, _taille=None):
    """Rend une carte avec le graphe de son type, du fond vers le dessus."""
    card = pack.upgrade(assainir(card, pack))
    t = pack.types.get(card.get("type"))
    rep = Report()
    if not t:
        img = QImage(*pack.format, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor("#303030"))
        rep.warnings.append(tr("Type de carte introuvable"))
        return (img, rep) if with_report else img
    W, H = pack.format_of(t["id"])
    marge = None if _sans_marge else marge_du_style(card, pack, W, H)        # (décalage x, décalage y, échelle, couleur ou None si auto, rayon)
    if marge:
        return _rendu_avec_marge(card, pack, scale, (W, H), marge, with_report)
    card, t = _en_langue(card, t, pack, rep)                            # textes imprimés dans la langue de la carte (français : inchangé)
    wpx, hpx = _taille or (int(W * scale), int(H * scale))
    img = QImage(wpx, hpx, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    rep.marge = None
    _peindre(card, pack, t, rep, img, scale)
    return (img, rep) if with_report else img
