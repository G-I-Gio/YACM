"""Extension « Importeur XCF » (pack Warhammer) : lecteur, extraction, conversion — sur des XCF fabriqués par le test (aucun fichier GIMP réel requis).
Si la variable YACM_XCF_REELS pointe un dossier de .xcf, ils sont aussi lus (contrôle de non-régression sur vos fichiers)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "PACKS" / "warhammer_quest" / "extensions" / "importeur_xcf"
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(EXT)); sys.path.insert(0, str(Path(__file__).parent))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import xcf_lecture as L, xcf_extraction as E, xcf_conversion as C
from xcf_fabrique import Calque, fabriquer, rgba_uni, markup, markup_multi
from yacm_app.workspace import Workspace
from yacm_engine.changement_format import etirer_zone, etirer_zone_texte

SX, SY = 780 / 768, 1230 / 1152            # les XCF sont lus dans le repère d'origine (768×1152), puis étirés au format du pack


def Z(zone):
    return etirer_zone(zone, SX, SY)


def ZT(zone):                                  # zone d'un texte court (texte_ajuste)
    return etirer_zone_texte(zone, SX, SY)


W, H = 788, 1172
BAS = markup("PAS DE CARTE TRÉSOR \nA L'ISSUE DE CET ÉVÈNEMENT")
corps = ("Une lourde herse s’abat\nderrière eux, empêchant\ntoute retraite. Lancez\n1D6 :\n\n\t1 - Gaz. Fin.\n\t2 - 3 Piège !\nSuite du texte\nsans fin.")
objet = bytearray()
for y in range(30):
    for x in range(40):
        objet += bytes([200, 10 * (x % 20), y * 5, 255 if (x + y) % 7 else 0])           # contient des pixels transparents et varie (RLE courts + littéraux)
objet = bytes(objet)


def evenement(tirez=True, marbre=False, objet_visible=True, corps_txt=corps, bas=BAS, comp=1):
    return fabriquer(W, H, [
        Calque("MODIFIABLE", groupe=True, w=W, h=H),
        Calque("TITRE", 118, 15, 300, 80, markup=markup("ÉBOULEMENT", taille=80, couleur="#3c2f03"), chemin=(0, 0)),
        Calque("Tirez immédiatement une carte ...", 42, 1021, 700, 47, visible=tirez, markup=markup("Tirez immédiatement une carte Évènement", gras=True), chemin=(0, 1)),
        Calque("REGLES", 19, 118, 750, 500, markup=markup(corps_txt, gras=True, taille=50), chemin=(0, 2)),
        Calque("Copie de Arrière-plan", 420, 128, 40, 30, visible=objet_visible, rgba=objet, chemin=(0, 3)),
        Calque("Copie de Calque copié", 374, 685, 40, 30, visible=False, rgba=objet, chemin=(0, 4)),
        Calque("MONO MONSTRE", groupe=True, visible=False, w=W, h=H, chemin=(0, 5)),
        Calque("NOM MONSTRE 1", 234, 112, 155, 34, markup=markup("CHASSEUR"), chemin=(0, 5, 0)),
        Calque("BASE NON MODIFIABLE", groupe=True, w=W, h=H),
        Calque("PAS DE CARTE TRÉSOR ...", 63, 1084, 663, 99, markup=bas, chemin=(1, 0)),
        Calque("FOND", groupe=True, w=W, h=H, chemin=(1, 1)),
        Calque("FOND_PARCHEMIN_2", 10, 10, 8, 8, visible=not marbre, rgba=rgba_uni(8, 8, (200, 180, 120)), chemin=(1, 1, 0)),
        Calque("FOND_MARBRE_2", 10, 10, 8, 8, visible=marbre, rgba=rgba_uni(8, 8, (90, 90, 90)), chemin=(1, 1, 1)),
        Calque("Arrière-plan", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (0, 0, 0))),
    ], compression=comp)


tmp = Path(tempfile.mkdtemp())

# --- 1. lecteur : arbre, visibilité héritée, textes, pixels
doc = L.Document(evenement(), "t.xcf")
assert (doc.version, doc.largeur, doc.hauteur) == (19, W, H) and len(doc.calques) == 14
par_nom = {c.nom: c for c in doc.calques}
assert par_nom["TITRE"].parents == ("MODIFIABLE",) and par_nom["NOM MONSTRE 1"].parents == ("MODIFIABLE", "MONO MONSTRE")
assert par_nom["NOM MONSTRE 1"].visible and not par_nom["NOM MONSTRE 1"].visible_effectif       # le groupe parent est masqué
assert par_nom["FOND_PARCHEMIN_2"].parents == ("BASE NON MODIFIABLE", "FOND") and par_nom["Arrière-plan"].parents == ()
t = par_nom["TITRE"]
assert t.est_texte and t.texte == "ÉBOULEMENT" and t.segments[0].taille == 80.0 and t.segments[0].couleur == "#3c2f03"
assert par_nom["REGLES"].segments[0].gras and not par_nom["MODIFIABLE"].est_texte
w, h, px = doc.pixels(par_nom["Copie de Arrière-plan"]); assert (w, h) == (40, 30) and px == objet            # RLE aller-retour exact
assert doc.pixels(par_nom["MODIFIABLE"]) is None
d0 = L.Document(evenement(comp=0), "t0.xcf"); assert d0.pixels(d0.calque("Copie de Arrière-plan"))[2] == objet  # sans compression
big = fabriquer(200, 150, [Calque("Grand", 0, 0, 200, 150, rgba=bytes((i * 7) % 256 for i in range(200 * 150 * 4)))])    # plusieurs tuiles 64×64
assert L.Document(big).pixels(L.Document(big).calques[0])[2] == bytes((i * 7) % 256 for i in range(200 * 150 * 4))
for mauvais in (b"", b"pas un xcf du tout" * 5, evenement()[:300], evenement()[:5000]):
    try:
        L.Document(mauvais); assert False, "aurait dû échouer"
    except L.XcfError:
        pass
try:
    L.Document(b"gimp xcf v099\0" + b"\0" * 40); assert False
except L.XcfError as e:
    assert "trop récente" in str(e)

# --- 2. extraction : profil, champs, nettoyage du corps, illustration (centre en coordonnées de carte)
assert E.reconnaitre(doc)[0] == "evenement"
assert E.reconnaitre(L.Document(fabriquer(W, H, [Calque("Rien", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (1, 1, 1)))])))[0] is None
monstre_evt = fabriquer(W, H, [Calque("MODIFIABLE", groupe=True, w=W, h=H), Calque("TITRE", 1, 1, 8, 8, markup=markup("2D6 SNOTLING"), chemin=(0, 0)),
                               Calque("REGLES", 1, 1, 8, 8, markup=markup("Texte"), chemin=(0, 1))])
assert E.reconnaitre(L.Document(monstre_evt))[0] is None                                    # événement + monstre : pas encore pris en charge
ex = E.extraire(doc)
assert ex.titre == "ÉBOULEMENT" and ex.variante == "evenement_simple" and ex.champs["haut.actif"] is True
assert "bas.texte" not in ex.champs and "haut.texte" not in ex.champs and not ex.avertissements
assert ex.champs["flux.regles"] == "Une lourde herse s’abat derrière eux, empêchant toute retraite. Lancez 1D6 :\n\n1 - Gaz. Fin.\n2 - 3 Piège !\nSuite du texte sans fin."
assert len(ex.illustrations) == 1 and (ex.illustrations[0].x, ex.illustrations[0].y) == (420 + 20 - 10, 128 + 15 - 10)
assert E.extraire(L.Document(evenement(tirez=False))).champs["haut.actif"] is False
assert E.extraire(L.Document(evenement(objet_visible=False))).illustrations == []
assert any("marbre" in a for a in E.extraire(L.Document(evenement(marbre=True))).avertissements)
perso = E.extraire(L.Document(evenement(bas=markup("AUTRE MENTION"))))
assert perso.champs["bas.texte"] == "AUTRE MENTION"
assert E.nettoyer_corps("a\nb\n\nc.\nd") == "a b\n\nc.\nd"
assert E.vers_balises([L.Segment("Ambiance ", True, True), L.Segment("règle", True, False)], base_gras=True, base_italique=False) == "<i>Ambiance </i>règle"
assert E.vers_balises([L.Segment("a", False, False)], base_gras=True, base_italique=False) == "<b>a</b>"
assert E.slug("Éboulement massif !") == "eboulement_massif"

# --- 3. conversion : cartes, images, noms uniques, réimport sans doublon d'image
ws = Workspace(user=tmp / "u")
ws.open_project(ws.create_project("Essai").name)
crees = C.importer(ws, [ex])
assert [p.name for p in crees] == ["eboulement.yacmcard"]
carte = ws.load_card(crees[0])
v = carte["valeurs"]
assert v["titre.texte"] == "ÉBOULEMENT" and v["haut.actif"] is True and v["flux.regles"] == ex.champs["flux.regles"]
o = carte["objets"][0]
assert o["fichier"] == "ILLUSTRATIONS/eboulement.png" and (o["x"], o["y"]) == (round(430 * SX), round(133 * SY)) and o["contour"] and not o["dessus"] and carte["variante"] == "evenement_simple"
png = ws.project / "ressources" / "images" / "ILLUSTRATIONS" / "eboulement.png"
from PySide6.QtGui import QImage
img = QImage(str(png)).convertToFormat(QImage.Format_RGBA8888)
assert (img.width(), img.height()) == (40, 30)
octets = img.constBits().tobytes()[:img.sizeInBytes()]
assert all(octets[i:i + 4] == bytes(objet[i:i + 4]) for i in range(0, len(objet), 4) if objet[i + 3] == 255), "pixels opaques conservés à l'identique"
n_alpha = sum(1 for i in range(3, len(objet), 4) if objet[i] == 0)
assert n_alpha > 0 and sum(1 for i in range(img.width() * img.height()) if img.pixelColor(i % 40, i // 40).alpha() == 0) == n_alpha   # la transparence est conservée
crees2 = C.importer(ws, [ex, ex])
assert [p.name for p in crees2] == ["eboulement_2.yacmcard", "eboulement_3.yacmcard"]
assert sorted(p.name for p in png.parent.glob("*.png")) == ["eboulement.png"]                     # image identique : réutilisée
(ws.project / "ressources" / "images" / "ILLUSTRATIONS" / "eboulement.png").write_bytes(b"autre")
C.importer(ws, [ex]); assert (png.parent / "eboulement_2.png").exists() and png.read_bytes() == b"autre"      # jamais d'écrasement
# rendu réel de la carte importée
from yacm_engine.graph import render_card
im = render_card(ws.load_card(crees[0]), ws.pack, scale=1); assert (im.width(), im.height()) == (780, 1230)

# --- 3b. couleur du cadre (calque « Arrière-plan ») -> teinte du cadre ; teinte appliquée au rendu, lettres noires conservées
ex_b = E.extraire(L.Document(evenement()))
assert ex_b.champs.get("bordures.teinte") == {"type": "couleur", "couleur": "#000000"}
from yacm_engine.graph import render_card as _rc
_c = ws.new_card("evenement_simple")
_base = _rc(_c, ws.pack, scale=0.5)
_c["valeurs"]["bordures.teinte"] = {"type": "couleur", "couleur": "#2b4f7a"}
_t = _rc(_c, ws.pack, scale=0.5)
_px = _t.pixelColor(2, _t.height() - 4)
assert abs(_px.red() - 0x2b) <= 2 and abs(_px.green() - 0x4f) <= 2 and abs(_px.blue() - 0x7a) <= 2, _px.name()   # bandeau du bas teinté
assert _base.pixelColor(2, _base.height() - 4).name() == "#3f3124"                 # défaut du style : brun d'origine
_c["valeurs"]["bordures.teinte"] = {"type": "couleur", "couleur": "#3f3124"}
assert _rc(_c, ws.pack, scale=0.5) == _base                                         # la couleur d'origine redonne l'image d'origine

# cadre noir (D66) : le cadre prend la couleur, les lettres « E » (isolées au centre des médaillons) restent noires
_d = ws.new_card("evenement_donjon"); _d["valeurs"]["bordures.teinte"] = {"type": "couleur", "couleur": "#2b4f7a"}
_i = _rc(_d, ws.pack, scale=1)
assert _i.pixelColor(300, 40).name() == "#2b4f7a"                                    # bandeau du haut teinté
_noirs = sum(1 for x in range(0, 80) for y in range(0, 100) if _i.pixelColor(x, y).name() == "#000000")
assert _noirs > 100, _noirs                                                         # lettre « E » du médaillon gauche toujours noire

# --- 4. fenêtre d'import (hors écran) : lecture, erreurs par fichier, case à cocher, import
from types import SimpleNamespace
import xcf_fenetre as F
f1, f2, f3 = tmp / "a.xcf", tmp / "casse.xcf", tmp / "b.xcf"
f1.write_bytes(evenement()); f2.write_bytes(b"gimp xcf v019\0" + b"\0" * 10); f3.write_bytes(fabriquer(W, H, [Calque("Rien", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (1, 1, 1)))]))
ws2 = Workspace(user=tmp / "u2"); ws2.open_project(ws2.create_project("Dlg").name)
ctx = SimpleNamespace(ws=ws2, fenetre=None)
dlg = F.FenetreImport(ctx, parent=None)
dlg.ajouter([f1, f2, f3, f1])
assert [e["chemin"].name for e in dlg.entrees] == ["a.xcf", "b.xcf", "casse.xcf"]                    # tri naturel au sein de chaque ajout
assert len(dlg.entrees) == 3 and dlg.entrees[0]["extrait"] and "non reconnu" in dlg.entrees[1]["erreur"]
assert ("XCF" in dlg.entrees[2]["erreur"] or "corrompu" in dlg.entrees[2]["erreur"]) and dlg.table.rowCount() == 3
assert len(dlg.selection_a_importer()) == 1 and dlg.b_import.isEnabled() and dlg.b_import.text() == "Importer 1 carte"
assert dlg.apercu.pixmap() is not None and not dlg.apercu.pixmap().isNull()                         # aperçu = vrai rendu
assert ws2.layer_dirs() == [ws2.project / "ressources"] if (ws2.project / "ressources").is_dir() else ws2.layer_dirs() == []   # les couches sont restaurées
dlg.table.item(0, 0).setCheckState(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.Unchecked); assert not dlg.b_import.isEnabled()
dlg.table.item(0, 0).setCheckState(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.Checked)
dlg.importer(); assert [p.name for p in dlg.crees] == ["eboulement.yacmcard"] and len(ws2.card_files()) == 1
assert any("Import XCF" in o["label"] for o in ws2.journal.ops)                               # annulable depuis l'historique du deck

# --- 4b. profil « fiche » (Trésor / Équipement acheté) : XCF 768×1152 sans fond perdu
def fiche(haut="CLASSIQUE", haut_txt="CARTE DE TRÉSOR", titre="AMULETTE \nDE POUVOIR", valeur="VAUT\n350\nOR", info="B-E-N-S Uniquement",
          corps=None, bas=("TEXTE BAS_VERT", "UTILISABLE UNE FOIS \nPAR TOUR"), objet_calque=None, corps_visible=True):
    corps = corps or markup_multi([("Une amulette ancienne,\nfinement ciselée. ", True, True), ("\n", True, True),
                                  ("Jetez 1D6 :\nsur un 1,\nelle explose.", True, False)], taille=50)
    obj = objet_calque or Calque("Copie de Calque", 700, 1000, 120, 100, rgba=rgba_uni(120, 100, (9, 9, 9)), chemin=(0, 4))
    cs = [Calque("MODIFIABLE_CLASSIQUE", groupe=True, w=768, h=1152),
          Calque("TITRE #1", 152, 16, 400, 120, markup=markup(titre), chemin=(0, 0)),
          Calque("VALEUR _OR", 2, 933, 144, 127, visible=valeur is not None, markup=markup(valeur or "VAUT\n1\nOR"), chemin=(0, 1)),
          Calque("TEXTE_INFO_TEXTE", 214, 978, 469, 58, visible=info is not None, markup=markup(info or "x"), chemin=(0, 2)),
          Calque("Cette amulette très finement c...", 10, 130, 749, 849, visible=corps_visible, markup=corps, chemin=(0, 3)),
          obj,
          Calque("MODIFIABLE_DONJON_OBJECTIF", groupe=True, visible=False, w=768, h=1152, chemin=(1,)),
          Calque("TEXTE HAUT", groupe=True, w=566, h=34, chemin=(2,)),
          Calque(haut, 101, 4, 566, 34, markup=markup(haut_txt), chemin=(2, 0)),
          Calque("TEXTE BAS_VERT", groupe=True, w=774, h=115, chemin=(3,))]
    if bas:
        cs.append(Calque(bas[0] + "x" if False else bas[0], 11, 1082, 700, 50, markup=markup(bas[1]), chemin=(3, 0)))
    cs += [Calque("BASE NON MODIFIABLE", groupe=True, w=768, h=1152, chemin=(4,))]
    return fabriquer(768, 1152, cs)


# TEXTE BAS_… doit être un GROUPE parent du texte : on le fabrique à la main pour les tests de couleur
def fiche_bas(couleur, texte):
    base = fiche(bas=None)
    return base


d = L.Document(fiche(), "f.xcf")
assert E.reconnaitre(d) == ("fiche", 1.0) and E.reconnaitre(L.Document(evenement()))[0] == "evenement"
fx = E.extraire(d)
assert fx.variante == "tresor_classique" and fx.profil == "tresor" and fx.titre == "AMULETTE DE POUVOIR"
c = fx.champs
assert c["titre.texte"] == "AMULETTE\nDE POUVOIR"                                               # retour à la ligne voulu conservé
assert c["pastille.valeur"] == "350" and c["pastille.actif"] is True
assert c["restriction.restriction"] == {"mode": "classes", "classes": ["B", "E", "N", "S"], "affichage": "initiales", "suffixe": " Uniquement", "libre": ""}
assert c["restriction.actif"] is True
assert c["flux.lore"] == "Une amulette ancienne, finement ciselée." and c["flux.regles"] == "Jetez 1D6 :\nsur un 1, elle explose."
assert c["bas.texte"] == "UTILISABLE UNE FOIS PAR TOUR"
assert len(fx.illustrations) == 1 and (round(fx.illustrations[0].x), round(fx.illustrations[0].y)) == (734, 1050)       # pas de fond perdu ; le calque est rogné à la carte (x 700..768)
# styles reconnus d'après « TEXTE HAUT »
for nom, txt, style, profil in (("DONJON", "CARTE DE TRÉSOR - SALLE DU DONJON", "tresor_donjon", "tresor"),
                                ("OBJECTIF", "CARTE DE TRÉSOR - SALLE D'OBJECTIF", "tresor_objectif", "tresor"),
                                ("EQUIPEMENT_ACHETE", "ÉQUIPEMENT ACHETÉ", "equipement_achete", "equipement"),
                                ("INCONNU", "AUTRE CHOSE", "tresor_classique", "tresor")):
    x = E.extraire(L.Document(fiche(haut=nom, haut_txt=txt))); assert x.variante == style and x.profil == profil, (nom, x.variante)
assert any("non reconnu" in a for a in E.extraire(L.Document(fiche(haut="INCONNU", haut_txt="AUTRE CHOSE"))).avertissements)
# pastille : deux valeurs, valeur à zéro, calque masqué
assert E.extraire(L.Document(fiche(valeur="VAUT\n30\n5\nOR"))).champs["pastille.valeur"] == "30/5"
assert E.extraire(L.Document(fiche(valeur="VAUT\n300/75\nOR"))).champs["pastille.valeur"] == "300/75"
assert E.extraire(L.Document(fiche(valeur=None))).champs["pastille.actif"] is False
# restriction : initiales, noms, texte libre, absente
R = lambda t: E.extraire(L.Document(fiche(info=t))).champs["restriction.restriction"]
assert R("S Uniquement")["classes"] == ["S"] and R("B-N-S uniquement")["suffixe"] == " uniquement"
assert R("Barbare uniquement") == {"mode": "classes", "classes": ["B"], "affichage": "noms", "suffixe": " uniquement", "libre": ""}
assert R("Elfe-Nain uniquement")["classes"] == ["E", "N"] and R("Tout sauf les nains")["mode"] == "libre" and R("Tout sauf les nains")["libre"] == "Tout sauf les nains"
assert E.extraire(L.Document(fiche(info=None))).champs["restriction.actif"] is False
# corps : sans ambiance, tout en règles ; calque masqué = avertissement, pas d'erreur
sans = E.extraire(L.Document(fiche(corps=markup_multi([("Juste des règles.", True, False)])))).champs
assert sans["flux.lore"] == "" and sans["flux.regles"] == "Juste des règles."
masque = E.extraire(L.Document(fiche(corps_visible=False)))
assert "flux.regles" not in masque.champs and any("corps" in a for a in masque.avertissements)
dev = E.extraire(L.Document(fiche(corps=markup_multi([("Ambiance. ", True, True), ("Règle ", True, False), ("importante", False, False)])))).champs
assert dev["flux.regles"] == "Règle <b>importante</b>"                                         # seul l'écart au style de base est balisé
# illustrations : rognées à la carte (calque qui dépasse) puis à la partie opaque
gros = bytearray(rgba_uni(200, 100, (5, 5, 5), 0))
for y in range(30, 60):
    for x in range(40, 90):
        gros[(y * 200 + x) * 4 + 3] = 255                                                       # bloc opaque 50×30 en (40,30)
dep = Calque("Copie de Calque", -30, 1100, 200, 100, rgba=bytes(gros), chemin=(0, 4))           # dépasse à gauche ET en bas
ix = E.extraire(L.Document(fiche(objet_calque=dep))).illustrations
assert len(ix) == 1 and (ix[0].w, ix[0].h) == (50 - 0, 22) and (round(ix[0].x), round(ix[0].y)) == (10 + 25, 1130 + 11), (ix[0].w, ix[0].h, ix[0].x, ix[0].y)
assert E.illustration_rognee(L.Document(fiche()), L.Document(fiche()).calque("TITRE #1")) is None   # un calque texte n'a pas de pixels
# conversion : style, mention du pack, pied, contour automatique
ws3 = Workspace(user=tmp / "u3"); ws3.open_project(ws3.create_project("Fiches").name)
ch = C.importer(ws3, [fx]); ca = ws3.load_card(ch[0])
assert ca["variante"] == "tresor_classique" and ca["type"] == "tresor" and ca["valeurs"]["pastille.valeur"] == "350"
assert ca["valeurs"]["titre.texte"] == "AMULETTE\nDE POUVOIR" and ca["valeurs"]["bas.texte"] == "UTILISABLE UNE FOIS PAR TOUR"
assert ca["valeurs"]["restriction.actif"] is True and "bas.couleur" not in ca["valeurs"]
assert ca["objets"][0]["fichier"] == "ILLUSTRATIONS/amulette_de_pouvoir.png" and (ca["objets"][0]["x"], ca["objets"][0]["y"]) == (round(734 * SX), round(1050 * SY))
assert C.mention_du_pack(ws3.pack, "utilisable une fois par tour") == "UTILISABLE UNE FOIS PAR TOUR" and C.mention_du_pack(ws3.pack, "Mention libre") == "Mention libre"
assert C.degrade_du_pack(ws3.pack, "violet")["nom"] == "Violet" and C.degrade_du_pack(ws3.pack, "inconnu") is None
fx2 = E.extraire(L.Document(fiche())); fx2.champs["bas.couleur"] = "Violet"                   # couleur différente de celle du style (vert)
ca2 = ws3.load_card(C.importer(ws3, [fx2])[0]); assert ca2["valeurs"]["bas.peinture"]["nom"] == "Violet"
fx3 = E.extraire(L.Document(fiche())); fx3.champs["bas.couleur"] = "Turquoise"
C.importer(ws3, [fx3]); assert any("Turquoise" in a for a in fx3.avertissements)
im = render_card(ca, ws3.pack, scale=1); assert (im.width(), im.height()) == (780, 1230)
# marge automatique : un objet étroit près du bord droit (123 px libres) obtient une marge plus large
etroit = Calque("Copie de Calque", 575, 200, 30, 700, rgba=rgba_uni(30, 700, (3, 3, 3)), chemin=(0, 4))
xe = E.extraire(L.Document(fiche(objet_calque=etroit))); cm = C.construire_carte(ws3, xe, ws3.project / "ressources")
assert cm["objets"][0]["marge"] > C.MARGE_CONTOUR and any("Marge de contour" in a for a in xe.avertissements), cm["objets"][0]
xm = E.extraire(L.Document(fiche())); cm2 = C.construire_carte(ws3, xm, ws3.project / "ressources"); assert cm2["objets"][0]["marge"] == C.MARGE_CONTOUR
assert ws3.pack.layers == ws3.layer_dirs()

# --- 4c. équipement de base (nom de classe au pied) et événement de donjon D66
base = E.extraire(L.Document(fiche(haut="EQUIPEMENT_BASE", haut_txt="ÉQUIPEMENT DE BASE", bas=None)))
assert base.variante == "equipement_base" and "bas.texte" not in base.champs                      # sans calque de pied : le style garde sa mention
def fiche_classe(nom):
    cs = [Calque("MODIFIABLE_CLASSIQUE", groupe=True, w=768, h=1152), Calque("TITRE #1", 75, 43, 600, 91, markup=markup("FLÉAU D'ARÈNE"), chemin=(0, 0)),
          Calque(nom, -1, 1056, 771, 91, markup=markup(nom), chemin=(0, 1)),
          Calque("Lorsque le Gladiateur combat…", 10, 130, 749, 900, markup=markup_multi([("Lorsque le Gladiateur combat avec ce fléau, +2 en Force.", True, False)]), chemin=(0, 2)),
          Calque("TEXTE HAUT", groupe=True, w=566, h=34, chemin=(1,)), Calque("EQUIPEMENT_BASE", 220, 4, 329, 34, markup=markup("ÉQUIPEMENT DE BASE"), chemin=(1, 0)),
          Calque("BASE NON MODIFIABLE", groupe=True, w=768, h=1152, chemin=(2,))]
    return L.Document(fabriquer(768, 1152, cs))
fb = E.extraire(fiche_classe("GLADIATEUR"))
assert fb.variante == "equipement_base" and fb.champs["bas.texte"] == "GLADIATEUR" and fb.champs["flux.regles"] == "Lorsque le Gladiateur combat avec ce fléau, +2 en Force."
assert "flux.lore" in fb.champs and fb.champs["flux.lore"] == "" and fb.champs["pastille.actif"] is False and fb.champs["restriction.actif"] is False


def event_d66(corps_markup, pied="ÉVÈNEMENT 11 - Livre Jeu de Rô...", objet_visible=True):
    return L.Document(fabriquer(W, H, [
        Calque("MODIFIABLE", groupe=True, w=W, h=H),
        Calque("CORPS_TEXTE", 10, 127, 772, 952, markup=corps_markup, chemin=(0, 0)),
        Calque("TITRE", 116, 24, 555, 92, markup=markup("ÉBOULEMENT"), chemin=(0, 1)),
        Calque(pied, 18, 1096, 753, 58, chemin=(0, 2)),
        Calque("Copie de Calque copié", 124, 531, 40, 30, visible=objet_visible, rgba=objet, chemin=(0, 3)),
        Calque("BANDEAU_SUPERIEUR", groupe=True, w=W, h=H), Calque("FOND", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (200, 180, 120)), chemin=(2,))]))


ed = event_d66(markup_multi([("Alors que les guerriers entrent,\nle sol tremble. ", True, False), ("Le donjon s'écroule !", True, False)], taille=60))
assert E.reconnaitre(ed) == ("evenement_donjon", 1.0) and E.reconnaitre(evenement_doc := L.Document(evenement()))[0] == "evenement"
assert E.reconnaitre(L.Document(fiche()))[0] == "fiche"
xd = E.extraire(ed)
assert xd.variante == "evenement_donjon" and xd.titre == "ÉBOULEMENT" and xd.champs["flux.regles"] == "Alors que les guerriers entrent, le sol tremble. Le donjon s'écroule !"
assert xd.champs["flux.lore"] == "" and xd.etats == {"flux.lore": "non", "flux.regles": "oui"} and xd.champs["bas.numero"] == "11"
assert len(xd.illustrations) == 1 and (round(xd.illustrations[0].x), round(xd.illustrations[0].y)) == (124 + 20 - 10, 531 + 15 - 10)
xi = E.extraire(event_d66(markup_multi([("Texte d'ambiance.", True, True)])))
assert xi.champs["flux.lore"] == "Texte d'ambiance." and xi.etats["flux.lore"] == "oui"                  # corps italique = bloc d'ambiance
assert "bas.texte" not in xd.champs and E.extraire(event_d66(markup("x"), pied="ÉVÈNEMENT 12 - Livre")).champs["bas.texte"] == "ÉVÈNEMENT 12 - Livre"
ws4 = Workspace(user=tmp / "u4"); ws4.open_project(ws4.create_project("D66").name)
cd = ws4.load_card(C.importer(ws4, [xd])[0])
assert cd["variante"] == "evenement_donjon" and cd["valeurs"]["bas.texte"] == "ÉVÈNEMENT 11 - Livre Jeu de Rôle"
assert cd["etats"]["flux.regles"] == "oui" and cd["etats"]["flux.lore"] == "non" and cd["valeurs"]["flux.regles"].startswith("Alors que")
xd9 = E.extraire(event_d66(markup("x"), pied="ÉVÈNEMENT 24 - Livre Jeu de Rô...")); cd9 = ws4.load_card(C.importer(ws4, [xd9])[0])
assert cd9["valeurs"]["bas.texte"] == "ÉVÈNEMENT 24 - Livre Jeu de Rôle"
assert (render_card(cd, ws4.pack, scale=1).width(), render_card(cd, ws4.pack, scale=1).height()) == (780, 1230)
cb = ws4.load_card(C.importer(ws4, [fb])[0]); assert cb["variante"] == "equipement_base" and cb["valeurs"]["bas.texte"] == "GLADIATEUR"

# --- 4b. monstres (présentation de monstre / événement avec monstre)
import json
JETS = json.loads((ROOT / "PACKS" / "warhammer_quest" / "tables" / "jets_pour_toucher.json").read_text(encoding="utf-8"))
assert E.jets_du_combat(JETS, "2")[:3] == ["3", "4", "4"] and E.jets_du_combat(JETS, "3+")[0] == "2" and E.jets_du_combat(JETS, "x") is None
assert E._jets_de("2 3 3 4 4 4 4 4 5 5") == list("2334444455") and E._jets_de("4455666666") == list("4455666666") and E._jets_de("12") is None


def monstre_doc(jets="3 4 4 4 5 5 6 6 6 6", degrade=False, stats="12\n4\n2\n-\n3\n3\n3\n1\n0\n1D6"):
    cs = [Calque("MODIFIABLE", groupe=True, w=W, h=H),
          Calque("TITRE", 75, 43, 600, 91, markup=markup("HOMME-BÊTE"), chemin=(0, 0)),
          Calque("REGLES", 20, 600, 740, 400, markup=markup_multi([("Lancer de lances (Force 3)", True, False)]), chemin=(0, 1)),
          Calque("MONO MONSTRE", groupe=True, w=W, h=H, chemin=(0, 2)),
          Calque("VALEURS_OR_1M", 600, 300, 80, 90, markup=markup("VAUT\n100\nOR"), chemin=(0, 2, 0)),
          Calque("VALEUR 1 #1", 100, 300, 80, 300, markup=markup(stats), chemin=(0, 2, 1)),
          Calque("VALEURS TOUCHER", 100, 700, 300, 30, markup=markup(jets), chemin=(0, 2, 2)),
          Calque("FOND_DEGRADE_BLEU", 0, 0, 8, 8, visible=degrade, rgba=rgba_uni(8, 8, (0, 0, 200)), chemin=(1,))]
    return L.Document(fabriquer(W, H, cs))


md = monstre_doc()
assert E.reconnaitre(md)[0] == "monstre"
mx = E.extraire(md, "monstre", JETS)
assert mx.variante == "monstre_parchemin" and mx.titre == "HOMME-BÊTE" and not mx.avertissements
m0 = mx.champs["monstres.monstres"][0]
assert m0["stats"]["pv"] == "12" and m0["stats"]["dommages"] == "1D6" and m0["or"] == "100" and m0["toucher_auto"] is True     # jets identiques à la table : calculés
assert E.extraire(monstre_doc(degrade=True), "monstre", JETS).variante == "monstre_degrade"
dv = E.extraire(monstre_doc(jets="2 3 3 4 4 4 4 4 5 5"), "monstre", JETS)
assert len(dv.divergences) == 1 and dv.choix_jets == "importe" and dv.champs["monstres.monstres"][0]["toucher_auto"] is False
assert dv.champs["monstres.monstres"][0]["toucher"] == list("2334444455") and any("Jets pour toucher" in a for a in dv.avertissements)
assert E.extraire(monstre_doc(jets="2 3 3 4 4 4 4 4 5 5"), "monstre").divergences == []                                            # sans table : pas de contrôle
ws5 = Workspace(user=tmp / "u5"); ws5.open_project(ws5.create_project("Monstres").name)
c_imp = C.construire_carte(ws5, dv, ws5.project / "ressources")
assert c_imp["variante"] == "monstre_parchemin" and c_imp["valeurs"]["monstres.monstres"][0]["toucher_auto"] is False
dv2 = E.extraire(monstre_doc(jets="2 3 3 4 4 4 4 4 5 5"), "monstre", JETS); dv2.choix_jets = "calcule"
c_cal = C.construire_carte(ws5, dv2, ws5.project / "ressources")
assert c_cal["valeurs"]["monstres.monstres"][0]["toucher_auto"] is True
assert render_card(c_imp, ws5.pack, scale=1).width() == 780 and render_card(c_cal, ws5.pack, scale=1).width() == 780
from yacm_engine.graph import pile_of
pm = pile_of(ws5.pack.types["monstre"]); assert pm.index("degrade_bas") < pm.index("objets_dessous") < pm.index("cadre_monstre")   # l'illustration passe devant le dégradé
assert E._extraire_monstre  # profil enregistré
assert "monstre" in E.PROFILS
nc = E.nettoyer_corps if hasattr(E, "nettoyer_corps") else None
if nc: assert nc("<u>Règle</u>\nTexte suite") == "<u>Règle</u>\nTexte suite"

# --- 4c. progression de l'import : appelée avant chaque carte puis une dernière fois ; False = arrêt (les cartes déjà créées restent)
ws6 = Workspace(user=tmp / "u6"); ws6.open_project(ws6.create_project("Progression").name)
vus6 = []
cr = C.importer(ws6, [mx, dv, dv2], progression=lambda i, n, t: vus6.append((i, n, t)))
assert len(cr) == 3 and vus6 == [(0, 3, "HOMME-BÊTE"), (1, 3, "HOMME-BÊTE"), (2, 3, "HOMME-BÊTE"), (3, 3, "")], vus6
ws7 = Workspace(user=tmp / "u7"); ws7.open_project(ws7.create_project("Annule").name)
cr = C.importer(ws7, [mx, dv, dv2], progression=lambda i, n, t: i < 1)
assert len(cr) == 1 and len(ws7.card_files()) == 1

# --- 4d. bestiaire : une fiche de monstre dont le calque « niveau » visible est un numéro
def bestiaire_doc(niveau="9", degrade=False, jets="3 4 4 4 5 5 6 6 6 6"):
    cs = [Calque("MODIFIABLE", groupe=True, w=W, h=H),
          Calque("TITRE", 75, 43, 600, 91, markup=markup("1 MAÎTRE NÉCROMANCIEN & 2D6 SQUELETTES"), chemin=(0, 0)),
          Calque("REGLES", 20, 600, 740, 400, markup=markup_multi([("Voir fiche du Maître", True, False)]), chemin=(0, 1)),
          Calque("MONO MONSTRE", groupe=True, w=W, h=H, chemin=(0, 2)),
          Calque("VALEURS_OR_1M", 600, 300, 80, 90, markup=markup("VAUT\n100\nOR"), chemin=(0, 2, 0)),
          Calque("VALEUR 1 #1", 100, 300, 80, 300, markup=markup("12\n4\n2\n-\n3\n3\n3\n1\n0\n1D6"), chemin=(0, 2, 1)),
          Calque("VALEURS TOUCHER", 100, 700, 300, 30, markup=markup(jets), chemin=(0, 2, 2)),
          Calque("FOND_DEGRADE_BLEU", 0, 0, 8, 8, visible=degrade, rgba=rgba_uni(8, 8, (0, 0, 200)), chemin=(1,)),
          Calque("TYPE_CARTE", groupe=True, w=W, h=H, chemin=(2,)),
          Calque("RENCONTRE_MONSTRES", groupe=True, w=W, h=H, chemin=(2, 0)),
          Calque("NIVEAU", groupe=True, w=W, h=H, chemin=(2, 0, 0)),
          Calque("10", groupe=True, w=W, h=H, visible=(niveau == "10"), chemin=(2, 0, 0, 0)),
          Calque(niveau if niveau != "10" else "9", groupe=True, w=W, h=H, visible=(niveau != "10"), chemin=(2, 0, 0, 1))]
    return L.Document(fabriquer(W, H, cs))


bd = bestiaire_doc()
assert E.reconnaitre(bd)[0] == "bestiaire" and E.reconnaitre(monstre_doc())[0] == "monstre"        # le niveau visible distingue les deux
bx = E.extraire(bd, "bestiaire", JETS)
assert bx.variante == "bestiaire_parchemin" and bx.profil == "bestiaire" and bx.champs["niveau.niveau"] == 9 and not bx.avertissements, bx.avertissements
assert E.extraire(bestiaire_doc(niveau="10"), "bestiaire", JETS).champs["niveau.niveau"] == 10
assert E.extraire(bestiaire_doc(degrade=True), "bestiaire", JETS).variante == "bestiaire_degrade"
bj = E.extraire(bestiaire_doc(jets="2 3 3 4 4 4 4 4 5 5"), "bestiaire", JETS); assert len(bj.divergences) == 1       # même contrôle des jets que les monstres
cbx = C.construire_carte(ws5, bx, ws5.project / "ressources")
assert cbx["variante"] == "bestiaire_parchemin" and cbx["valeurs"]["niveau.niveau"] == 9 and render_card(cbx, ws5.pack, scale=1).width() == 780
pb = pile_of(ws5.pack.types["bestiaire"]); assert pb.index("degrade_bas") < pb.index("objets_dessous") < pb.index("cadre_monstre")

# --- 4e. sorts : famille (groupe TYPE visible) et niveau (calque visible de NIVEAU), ambiance italique puis règles
def sort_doc(famille="ATTAQUE", niveau="3", titre="LAME\nDE SANG"):
    corps = ("<markup><b><i>L'épée se met à luire.</i></b><b>\nLancez 1D6 pour chaque monstre.\n</b><b><u>Cible :</u></b><b> Tous les monstres\n</b>"
             "<b><u>Durée :</u></b><b> Immédiat</b></markup>")
    cs = [Calque("MODIFIABLE", groupe=True, w=662, h=949, chemin=(0,)), Calque("LE TITRE", 205, 99, 473, 84, markup=markup(titre), chemin=(0, 0)),
          Calque("LE TEXTE", 54, 198, 662, 850, markup=corps, chemin=(0, 1)),
          Calque("NIVEAU", groupe=True, w=126, h=127, chemin=(1,)), Calque("1", 84, 69, 120, 125, visible=(niveau == "1"), markup=markup("1"), chemin=(1, 0)),
          Calque(niveau if niveau != "1" else "2", 84, 69, 120, 125, visible=(niveau != "1"), markup=markup(niveau), chemin=(1, 1)),
          Calque("TYPE", groupe=True, w=768, h=1152, chemin=(2,)),
          Calque("TYPE SOINS", groupe=True, w=768, h=1152, visible=(famille == "SOINS"), chemin=(2, 0)),
          Calque("TYPE " + (famille if famille != "SOINS" else "ATTAQUE"), groupe=True, w=768, h=1152, visible=(famille != "SOINS"), chemin=(2, 1)),
          Calque("PARCHEMIN_SORT.png", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (200, 180, 120)), chemin=(3,))]
    return L.Document(fabriquer(768, 1152, cs))


sd = sort_doc()
assert E.reconnaitre(sd)[0] == "sort" and E.reconnaitre(bd)[0] == "bestiaire" and E.reconnaitre(L.Document(fiche()))[0] == "fiche"
sx = E.extraire(sd, "sort")
assert sx.variante == "pouvoir_parchemin" and sx.titre == "LAME DE SANG" and sx.champs["titre.texte"] == "LAME\nDE SANG"
assert sx.champs["type.choix"] == "attaque" and sx.champs["niveau.niveau"] == 3 and sx.champs["niveau.plus"] is False and not sx.avertissements
assert sx.champs["flux.lore"] == "L'épée se met à luire." and sx.champs["flux.regles"].startswith("Lancez 1D6 pour chaque monstre.")
assert "<u>Cible :</u> Tous les monstres\n<u>Durée :</u> Immédiat" in sx.champs["flux.regles"]          # les intitulés soulignés restent chacun sur leur ligne
assert E.extraire(sort_doc(famille="SOINS", niveau="1"), "sort").champs["type.choix"] == "soins"
for nom, n, plus in (("4+", 4, True), ("13+", 13, True), ("15", 15, False), ("12", 12, False)):                  # niveau avec ou sans « + », sans plafond à 12
    r = E.extraire(sort_doc(niveau=nom), "sort")
    assert (r.champs["niveau.niveau"], r.champs["niveau.plus"]) == (n, plus) and not r.avertissements, (nom, r.champs, r.avertissements)
assert E.reconnaitre(sort_doc(niveau="4+"))[0] == "sort"
csx = C.construire_carte(ws5, sx, ws5.project / "ressources")
assert csx["type"] == "pouvoir" and csx["valeurs"]["type.choix"] == "attaque" and csx["valeurs"]["niveau.niveau"] == 3
assert render_card(csx, ws5.pack, scale=1).width() == 780

# --- 4f. police du titre lue dans le parasite (GIMP 3 : « font135 » -> famille) et tri naturel de la fenêtre
import xcf_fabrique
xcf_fabrique.POLICES["font135"] = "CasablancaAntique"
assert L.famille_police("CasablancaAntique Regular") == "CasablancaAntique" and L.famille_police("Garamond Bold Italic 12") == "Garamond"
sd2 = sort_doc()
sd2 = L.Document(fabriquer(768, 1152, [Calque(c.nom, c.x, c.y, c.w, c.h, c.visible, c.groupe, c.chemin,
                                              markup=('<markup><span font="font135">LAME DE SANG</span></markup>' if c.nom == "LE TITRE" else c.markup), rgba=c.rgba)
                                       for c in ()] or [
    Calque("MODIFIABLE", groupe=True, w=662, h=949, chemin=(0,)),
    Calque("LE TITRE", 205, 99, 473, 84, markup='<markup><span font="font135">LAME DE SANG</span></markup>', chemin=(0, 0)),
    Calque("LE TEXTE", 54, 198, 662, 850, markup=markup("Texte."), chemin=(0, 1)),
    Calque("NIVEAU", groupe=True, w=126, h=127, chemin=(1,)), Calque("1", 84, 69, 120, 125, markup=markup("1"), chemin=(1, 0)),
    Calque("TYPE", groupe=True, w=768, h=1152, chemin=(2,)), Calque("TYPE SOINS", groupe=True, w=768, h=1152, chemin=(2, 0))]))
sp = E.extraire(sd2, "sort")
assert sp.police_titre == "CasablancaAntique", sp.police_titre
assert E.extraire(sd, "sort").police_titre is None                                              # pas de table de polices : police inconnue, rien n'est imposé
assert ws5.pack.defauts and C.famille_installee(ws5.pack, "casablanca antique") == "CasablancaAntique" and C.famille_installee(ws5.pack, "PoliceInconnue") is None
C.verifier_police(ws5, sp); assert "titre.police" not in sp.champs and not sp.avertissements          # c'est la police du style « Sort — Parchemin »
assert ws5.new_card("pouvoir_parchemin")["valeurs"]["titre.police"] == "CasablancaAntique"
sp.police_titre = "Garamond"; C.verifier_police(ws5, sp); assert sp.champs["titre.police"] == "Garamond"      # police différente du style et disponible : adoptée
sp.champs.pop("titre.police"); sp.police_titre = "PoliceInconnue"; C.verifier_police(ws5, sp); C.verifier_police(ws5, sp)
assert "titre.police" not in sp.champs and len([a for a in sp.avertissements if "PoliceInconnue" in a]) == 1   # signalée une seule fois
import xcf_fenetre as FW
noms = ["10-1.xcf", "1-2.xcf", "2-1.xcf", "11-1.xcf", "1-1.xcf", "2-2.xcf", "12-1.xcf"]
assert sorted(noms, key=FW.cle_naturelle) == ["1-1.xcf", "1-2.xcf", "2-1.xcf", "2-2.xcf", "10-1.xcf", "11-1.xcf", "12-1.xcf"]

# --- 4g. pièces de donjon : XCF 1024×1536 sans fond perdu (échelle 0,75), style par bandeau visible, texte vertical, calques recouverts, exemplaires
def piece_doc(style="COULOIR", porte=True, nom="1-2-3-4.xcf"):
    corps = ("<markup><b><i>Vous vous retrouvez face à un tronçon de couloir.</i></b><b>\nLe couloir sera toujours vide.</b></markup>")
    cs = [Calque("MODIFIABLE", groupe=True, w=931, h=1296, chemin=(0,)),
          Calque("COULOIR #1", 179, 38, 667, 158, markup=markup("COULOIR", gras=True), chemin=(0, 0)),
          Calque("Vous vous retrouvez…", 49, 209, 931, 869, markup=corps, chemin=(0, 1)),
          Calque("Placez la porte sur ...", 837, 929, 112, 405, visible=porte, markup=markup("Placez la porte sur\nune des 3 positions", gras=True, taille=24), chemin=(0, 2)),
          Calque("Calque copié #1", 300, 900, 200, 100, rgba=rgba_uni(200, 100, (10, 20, 30)), chemin=(0, 3)),
          Calque("COULOIRS", groupe=True, x=300, y=900, w=200, h=100, chemin=(1,)),
          Calque("COULOIR #1", 350, 920, 100, 50, rgba=rgba_uni(100, 50, (200, 0, 0)), chemin=(1, 0)),
          Calque("BANDEAU", groupe=True, w=1024, h=1536, chemin=(2,))] + [
          Calque(n, groupe=True, w=1024, h=1536, visible=(n == style), chemin=(2, k)) for k, n in enumerate(("COULOIR", "DONJON", "OBJECTIF"))] + [
          Calque("BASE", groupe=True, w=1024, h=1536, chemin=(3,)), Calque("BANDEAU_SUPERIEUR", 39, 38, 8, 8, rgba=rgba_uni(8, 8, (9, 9, 9)), chemin=(3, 0))]
    return L.Document(fabriquer(1024, 1536, cs), nom)


pd = piece_doc()
assert E.reconnaitre(pd)[0] == "piece" and E.reconnaitre(sd)[0] == "sort" and E.reconnaitre(bd)[0] == "bestiaire"
px = E.extraire(pd, "piece")
assert px.variante == "piece_couloir" and px.titre == "COULOIR" and px.numeros == ["1", "2", "3", "4"]
assert E.extraire(piece_doc("DONJON"), "piece").variante == "piece_donjon" and E.extraire(piece_doc("OBJECTIF"), "piece").variante == "piece_objectif"
assert px.champs["flux.lore"] == "Vous vous retrouvez face à un tronçon de couloir." and px.champs["flux.regles"] == "Le couloir sera toujours vide."
assert len(px.illustrations) == 1 and px.illustrations[0].echelle == 0.75 and (px.illustrations[0].x, px.illustrations[0].y) == (300, 712.5)    # centre (400, 950) × 0,75
assert any("COULOIR #1" in a and "recouvert" in a for a in px.avertissements)                                           # le couloir caché sous l'illustration est ignoré
t = px.textes_libres[0]
assert t["rot"] == -90 and (t["l"], t["h"]) == (304, 84) and t["markup"] == "Placez la porte sur\nune des 3 positions" and t["taille"] == 18
assert not E.extraire(piece_doc(porte=False), "piece").textes_libres                                                       # calque masqué : pas d'encart
cpx = C.construire_carte(ws5, px, ws5.project / "ressources")
assert cpx["type"] == "piece" and cpx["variante"] == "piece_couloir" and render_card(cpx, ws5.pack, scale=1).width() == 780
img = [o for o in cpx["objets"] if o["kind"] == "image"][0]
assert img["echelle"] == round(SX, 4) and not img["contour"] and QImage(str(ws5.project / "ressources" / "images" / img["fichier"])).width() == 150       # pixels réduits à l'échelle de la carte d'origine ; l'objet est posé à l'échelle du format du pack
txt = [o for o in cpx["objets"] if o["kind"] == "texte"][0]
assert txt["rot"] == -90 and txt["verrou"] is False and txt["dessus"] is True and txt["markup"].startswith("Placez")
crees = C.importer(ws5, [px])
assert [c.stem for c in crees][:1] == ["couloir_1"] and len(crees) == 4 and {c.stem for c in crees} == {"couloir_1", "couloir_2", "couloir_3", "couloir_4"}
# règle de recouvrement générale : un calque entièrement caché sous un autre est ignoré, un calque partiellement visible est gardé
dc = L.Document(fabriquer(788, 1172, [Calque("MODIFIABLE", groupe=True, w=788, h=1172, chemin=(0,)),
                                      Calque("haut", 100, 300, 200, 200, rgba=rgba_uni(200, 200, (1, 2, 3)), chemin=(0, 0)),
                                      Calque("cache", 150, 350, 50, 50, rgba=rgba_uni(50, 50, (4, 5, 6)), chemin=(0, 1)),
                                      Calque("partiel", 250, 350, 100, 50, rgba=rgba_uni(100, 50, (7, 8, 9)), chemin=(0, 2))]))
av = []
gardes = E.non_recouverts(dc, [c for c in dc.calques if not c.groupe], av)
assert [c.nom for c in gardes] == ["haut", "partiel"] and len(av) == 1 and "cache" in av[0]

# --- 4h. lot fiabilité : numéros du nom de fichier, balises, police du calque, texte ignoré, à vérifier, réimport, noms sûrs
assert E.numeros_du_nom("12-65.xcf") == ["12", "65"] and E.numeros_du_nom("1-2-3-4.xcf") == ["1", "2", "3", "4"] and E.numeros_du_nom("01-02.xcf") == ["1", "2"]
assert E.numeros_du_nom("1-1.xcf") == [] and E.numeros_du_nom("14.xcf") == [] and E.numeros_du_nom("0001_HOMME_BETE.xcf") == [] and E.numeros_du_nom("13_PART_1.xcf") == []
# nom avec suffixe : « 52-53-54_PART_3.xcf » = cartes 52, 53, 54 (noms 52_PART_3, 53_PART_3, 54_PART_3) ; sans suffixe, nom tiré du titre
assert E.numeros_du_nom("52-53-54_PART_3.xcf") == ["52", "53", "54"] and E.numeros_du_nom("12-65 copie.xcf") == ["12", "65"]
assert E.numeros_du_nom("1-1_PART_2.xcf") == [] and E.numeros_du_nom("52_PART_3.xcf") == []
assert E.suffixe_du_nom("52-53-54_PART_3.xcf") == "_PART_3" and E.suffixe_du_nom("12-65.xcf") == "" and E.suffixe_du_nom("13_PART_1.xcf") == ""
assert E.nom_exemplaire("52-53-54_PART_3.xcf", "53") == "53_part_3" and E.nom_exemplaire("12-65.xcf", "12") is None
wsn = Workspace(user=Path(tempfile.mkdtemp())); wsn.secours.liberer(); wsn.create_project("N"); wsn.open_project(next(p.name for p in (wsn.user / "PROJETS").iterdir()))
xn = E.extraire(L.Document(evenement(), "52-53-54_PART_3.xcf"))
assert xn.numeros == ["52", "53", "54"], xn.numeros
assert [p.stem for p in C.importer(wsn, [xn])] == ["52_part_3", "53_part_3", "54_part_3"]
assert [p.stem for p in C.importer(wsn, [xn], exemplaires=False)] == [E.slug(xn.titre)]
from yacm_engine.fichiers import nom_sur
assert nom_sur("CON") == "con_" and nom_sur("com1") == "com1_" and len(nom_sur("X" * 300)) == 60 and nom_sur("") == "carte" and nom_sur("Ça va ?") == "ca_va"
assert E.slug("AUX") == "aux_" and len(E.slug("Y" * 200)) == 60
# balises toujours bien imbriquées, textes qui ressemblent à des balises protégés (le moteur les décode)
from xcf_lecture import Segment
S_ = lambda t, g=True, i=False, u=False: Segment(t, g, i, u, 20, "#000", None)
assert E.vers_balises([S_("A ", True, False), S_("b", False, True), S_("c", False, True, True), S_(" d", True, True, True), S_(" e", True, False)], True, False) \
    == "A <b><i>b<u>c</u></i></b><i><u> d</u></i> e"
from yacm_engine.draw import parse_markup
brut = "PV < 5 & <b>x</b> &lt; ok"
assert E.vers_balises([S_(brut)], True, False) == "PV < 5 & &lt;b>x&lt;/b> &amp;lt; ok"
assert "".join(t for ligne in parse_markup(E.vers_balises([S_(brut)], True, False)) for t, *_ in ligne) == brut           # aller-retour exact
# police définie pour tout le calque (et non dans le balisage)
xcf_fabrique.POLICE_CALQUE = "CasablancaAntique"
sd3 = sort_doc()
assert E.extraire(sd3, "sort").police_titre == "CasablancaAntique"
xcf_fabrique.POLICE_CALQUE = None
# texte visible non importé : signalé ; masqué : rien
def sort_avec_note(visible):
    cs = [Calque("MODIFIABLE", groupe=True, w=662, h=949, chemin=(0,)), Calque("LE TITRE", 205, 99, 473, 84, markup=markup("LAME"), chemin=(0, 0)),
          Calque("LE TEXTE", 54, 198, 662, 850, markup=markup("Lancez 1D6 pour chaque monstre à portée de vue."), chemin=(0, 1)),
          Calque("NOTE", 54, 900, 300, 40, visible=visible, markup=markup("Note oubliée"), chemin=(0, 2)),
          Calque("NIVEAU", groupe=True, w=126, h=127, chemin=(1,)), Calque("3", 84, 69, 120, 125, markup=markup("3"), chemin=(1, 0)),
          Calque("TYPE", groupe=True, w=768, h=1152, chemin=(2,)), Calque("TYPE SOINS", groupe=True, w=768, h=1152, chemin=(2, 0))]
    return L.Document(fabriquer(768, 1152, cs))
assert any("Texte visible non importé" in a and "Note oubliée" in a for a in E.extraire(sort_avec_note(True), "sort").avertissements)
assert not any("non importé" in a for a in E.extraire(sort_avec_note(False), "sort").avertissements)
assert not any("non importé" in a for a in E.extraire(sd, "sort").avertissements) and not E.extraire(sd, "sort").critiques
# carte incomplète : critique (décochée dans la fenêtre)
pc = E.extraire(L.Document(fabriquer(1024, 1536, [Calque("MODIFIABLE", groupe=True, w=931, h=1296, chemin=(0,)),
        Calque("BANDEAU", groupe=True, w=1024, h=1536, chemin=(1,))] + [Calque(n, groupe=True, w=1024, h=1536, visible=False, chemin=(1, k))
                                                                         for k, n in enumerate(("COULOIR", "DONJON", "OBJECTIF"))])), "piece")
assert pc.critiques and any(a.startswith("Titre introuvable") for a in pc.critiques) and any("Type de pièce" in a for a in pc.critiques)
# réimport : l'empreinte du fichier est gardée dans la carte et retrouvée dans le deck
ws6 = Workspace(user=tmp / "u6"); ws6.open_project(ws6.create_project("Reimport").name)
assert C.cartes_importees(ws6) == {}
px6 = E.extraire(piece_doc(nom="14-65.xcf"), "piece")
assert px6.empreinte and px6.numeros == ["14", "65"]
crees6 = C.importer(ws6, [px6])
assert [c.stem for c in crees6] == ["couloir_14", "couloir_65"]
assert C.cartes_importees(ws6) == {px6.empreinte: ["couloir_14", "couloir_65"]}
assert len(C.importer(ws6, [px6], exemplaires=False)) == 1                                                     # sans l'option : une seule carte
assert E.extraire(piece_doc(nom="14-65.xcf"), "piece").empreinte == px6.empreinte                              # même fichier, même empreinte
assert E.extraire(piece_doc("DONJON", nom="14-65.xcf"), "piece").empreinte != px6.empreinte

# --- 4f. passage de niveau : titre connu ou libre, ligne « niveau suivant / même niveau / libre / aucune », niveau de la pastille, illustration (le cadre est écarté)
def passage_doc(textes=("DONJON PLUS PROFOND...\nPiochez une Carte Monstre de\nNiveau 5",), niveau=4, illustration=True, nom="11.xcf", niveau_visible=True):
    cadre = bytearray()
    for y in range(H):                                       # cadre noir : opaque partout sauf la fenêtre (x 10..778, y 148..1162)
        cadre += (bytes([0, 0, 0, 255]) * W) if not 148 <= y < 1162 else (bytes([0, 0, 0, 255]) * 10 + bytes([0, 0, 0, 0]) * 768 + bytes([0, 0, 0, 255]) * 10)
    cs = [Calque("PASSAGE_DE_NIVEAU", groupe=True, w=W, h=H, chemin=(0,))]
    for k, t in enumerate(textes):
        cs.append(Calque("Titre" if k == 0 else f"Texte {k}", 112, 11 + 75 * k, 563, 144, markup=markup(t), chemin=(0, k)))
    k = len(textes)
    cs += [Calque("Copie de NIVEAU", groupe=True, w=W, h=H, chemin=(0, k))]
    for j in (4, niveau):
        cs.append(Calque(f"{j} #1", groupe=True, w=W, h=H, visible=(j == niveau and niveau_visible), chemin=(0, k, 0 if j == 4 else 1)))
    cs += [Calque("M_GAUCHE #1", 10, 24, 101, 101, markup=markup("M"), chemin=(0, k + 1)),
           Calque("Calque #2", 0, 0, W, H, rgba=bytes(cadre), chemin=(0, k + 2))]
    if illustration:
        cs.append(Calque("Calque copié", 0, 148, W, 1014, rgba=rgba_uni(W, 1014, (120, 80, 40)), chemin=(0, k + 3)))
    return L.Document(fabriquer(W, H, cs), nom)


E_PASS = E.extraire(passage_doc(), "passage")
assert E.reconnaitre(passage_doc())[0] == "passage" and E.reconnaitre(sd)[0] == "sort" and E.reconnaitre(L.Document(fiche()))[0] == "fiche"
assert E_PASS.variante == "passage_niveau" and E_PASS.champs["niveau.niveau"] == 4 and E_PASS.champs["titre_sel.choix"] == "donjon"
assert E_PASS.champs["ligne_sel.choix"] == "suivant" and not E_PASS.critiques and E_PASS.titre == "Passage de niveau 4 carte 11"
assert len(E_PASS.illustrations) == 1 and E_PASS.illustrations[0].nom == "Calque copié", "le cadre noir n'est pas une illustration"
assert (E_PASS.illustrations[0].w, E_PASS.illustrations[0].h) == (768, 1014)
rel = E.extraire(passage_doc(("Relancez sur cette table",), niveau=10), "passage")
assert rel.variante == "passage_relance" and rel.champs["titre_sel.choix"] == "relance" and rel.champs["ligne_sel.choix"] == "aucune" and rel.titre.startswith("Relance niveau 10")
assert E.extraire(passage_doc(("DONJON PLUS PROFOND...", "Piochez une Carte Monstre de Niveau 4")), "passage").champs["ligne_sel.choix"] == "meme", "texte réparti sur deux calques"
assert E.extraire(passage_doc(("DONJON PLUS PROFOND...\nPiochez une Carte Monstre de Niveau 10",), niveau=10), "passage").champs["ligne_sel.choix"] == "suivant", "N+1 borné à 10"
lib = E.extraire(passage_doc(("TITRE MAISON\nÀ vous de jouer",)), "passage")
assert lib.champs["titre_sel.choix"] == "libre" and lib.champs["titre_sel.libre"] == "TITRE MAISON" and lib.champs["ligne_sel.choix"] == "libre" and lib.champs["ligne_sel.libre"] == "À vous de jouer"
assert E.extraire(passage_doc(niveau_visible=False), "passage").critiques and E.extraire(passage_doc(illustration=False), "passage").critiques
cp = C.construire_carte(ws5, E_PASS, ws5.project / "ressources")
assert cp["variante"] == "passage_niveau" and cp["valeurs"]["niveau.niveau"] == 4 and len(cp["objets"]) == 1
assert cp["objets"][0]["dessus"] is False and not cp["objets"][0]["contour"] and cp["objets"][0]["x"] == round(384 * SX) and cp["objets"][0]["y"] == round((148 + 507 - 10) * SY)
img = render_card(cp, ws5.pack, scale=1)
assert img.width() == 780 and img.pixelColor(384, 700).red() > 80 and img.pixelColor(384, 100).red() < 150

# --- 4g. dos de trésor (salle, valeur D, coffre) et dos de bestiaire (valeur D, partie, niveau)
def dos_tresor_doc(salle="objectif", valeur="D14", ligne3="OBJETS MAGIQUES", coffre=None, nom="14.xcf"):
    donjon = salle == "donjon"
    cs = [Calque("NUMEROS_ROUGES", groupe=True, w=768, h=1152, visible=bool(valeur) and not donjon, chemin=(0,)),
          Calque(f"{valeur or 'D11'} #1", 76, 277, 616, 406, markup=markup(valeur or "D11", taille=360), chemin=(0, 0)),
          Calque("NUMEROS_BLEUS", groupe=True, w=768, h=1152, visible=bool(valeur) and donjon, chemin=(1,)),
          Calque(valeur or "D11", 76, 277, 616, 406, visible=bool(valeur), markup=markup(valeur or "D11", taille=360), chemin=(1, 0)),
          Calque("TEXTE", groupe=True, w=768, h=1152, chemin=(2,)),
          Calque("TRÉSOR", 23, 7, 723, 215, markup=markup("TRÉSOR", taille=190), chemin=(2, 0)),
          Calque("DONJON", groupe=True, w=768, h=1152, visible=donjon, chemin=(2, 1)),
          Calque("OBJETS MAGIQUES", 71, 272, 626, 80, markup=markup(ligne3), chemin=(2, 1, 0)),
          Calque("ARMES ET ARMURES", 45, 272, 678, 80, visible=False, markup=markup("ARMES ET ARMURES"), chemin=(2, 1, 1)),
          Calque("DONJON #1", 17, 190, 735, 91, markup=markup("SALLE DU DONJON", taille=80), chemin=(2, 1, 2)),
          Calque("OBJECTIF", groupe=True, w=768, h=1152, visible=not donjon, chemin=(2, 2)),
          Calque("SALLE D'OBJECTIF", 34, 190, 698, 91, markup=markup("SALLE D'OBJECTIF", taille=80), chemin=(2, 2, 0))]
    x, y, w, h, rgba = coffre or (88, 405, 592, 889, rgba_uni(592, 889, (200, 150, 20)))
    cs += [Calque("Trésor", x, y, w, h, rgba=rgba), Calque("Arrière-plan", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (0, 0, 0)))]
    return L.Document(fabriquer(768, 1152, cs), nom)


DT = dos_tresor_doc()
assert E.reconnaitre(DT)[0] == "dos_tresor" and E.reconnaitre(passage_doc())[0] == "passage" and E.reconnaitre(L.Document(fiche()))[0] == "fiche"
ex = E.extraire(DT, "dos_tresor")
assert ex.variante == "dos_tresor_objectif" and ex.champs["valeur.texte"] == "D14" and ex.champs["valeur.actif"] and ex.champs["sous_titre.texte"] == "SALLE D'OBJECTIF"
assert ex.champs["titre.texte"] == "TRÉSOR" and ex.champs["ligne3.actif"] is False and ex.titre == "D14" and not ex.critiques and ex.remplace_objets
dj = E.extraire(dos_tresor_doc("donjon", "D11"), "dos_tresor")
assert dj.variante == "dos_tresor_donjon" and dj.champs["ligne3.actif"] and dj.champs["ligne3.texte"] == "OBJETS MAGIQUES" and dj.champs["sous_titre.texte"] == "SALLE DU DONJON"
sv = E.extraire(dos_tresor_doc("donjon", None), "dos_tresor")
assert sv.champs["valeur.actif"] is False and "valeur.texte" not in sv.champs and sv.titre == "Dos trésor" and any("valeur" in a.lower() for a in sv.avertissements)
cd = C.construire_carte(ws5, dj, ws5.project / "ressources")
assert cd["variante"] == "dos_tresor_donjon" and cd["valeurs"]["valeur.texte"] == "D11" and cd["valeurs"]["ligne3.actif"] is True
assert len(cd["objets"]) == 1 and cd["objets"][0]["fichier"].startswith("coffre") or cd["objets"][0]["fichier"].endswith(".png"), cd["objets"]
assert any("différente" in a for a in dj.avertissements), "coffre uni du test ≠ coffre du style : importé à la place"
im = ws5.pack.image("ILLUSTRATIONS/coffre_tresor.png")
from PySide6.QtGui import QImage as _QI
_r = im.convertToFormat(_QI.Format_RGBA8888)
meme = E.extraire(dos_tresor_doc("donjon", "D11", coffre=(88, 405, 592, 889, bytes(_r.constBits()))), "dos_tresor")
cm = C.construire_carte(ws5, meme, ws5.project / "ressources")
assert not meme.illustrations and len(cm["objets"]) == 1 and cm["objets"][0]["fichier"] == "ILLUSTRATIONS/coffre_tresor.png" and cm["objets"][0]["verrou"], "même coffre : celui du style (verrouillé) est gardé"
assert render_card(cm, ws5.pack).width() == 780

# dos de trésor « Classique » : ni salle ni coffre visibles, titre en position milieu, contour (FOND_TRESOR_MILIEU), décor aplati
def dos_classique_doc(decor=None, contour=True, haut=False):
    decor = decor or bytes(ws5.pack.image("FONDS/dos_tresor_classique.png").convertToFormat(_QI.Format_RGBA8888).constBits())
    cs = [Calque("NUMEROS_ROUGES", groupe=True, w=768, h=1152, visible=False, chemin=(0,)),
          Calque("D11 #1", 76, 277, 616, 406, visible=False, markup=markup("D11", taille=360), chemin=(0, 0)),
          Calque("TEXTE", groupe=True, w=768, h=1152, chemin=(1,)),
          Calque("TRÉSOR_HAUT", 23, 7, 723, 215, visible=haut, markup=markup("TRÉSOR", taille=190), chemin=(1, 0)),
          Calque("TRÉSOR_MILIEU", 23, 85, 723, 215, visible=not haut, markup=markup("TRÉSOR", taille=190), chemin=(1, 1)),
          Calque("FOND_TRESOR_MILIEU", 0, 78, 768, 1152, visible=contour, rgba=rgba_uni(768, 1152, (0, 0, 0), alpha=0), chemin=(1, 2)),
          Calque("DONJON", groupe=True, w=768, h=1152, visible=False, chemin=(1, 3)),
          Calque("SALLE DU DONJON", 17, 190, 735, 91, visible=True, markup=markup("SALLE DU DONJON", taille=80), chemin=(1, 3, 0)),
          Calque("Calque", 0, 0, 768, 1152, rgba=decor),
          Calque("Trésor", 88, 405, 592, 889, visible=False, rgba=rgba_uni(592, 889, (200, 150, 20))),
          Calque("Arrière-plan", 0, 0, 768, 1152, rgba=rgba_uni(768, 1152, (0, 0, 0)))]
    return L.Document(fabriquer(768, 1152, cs), "CLASSIQUE.xcf")


DC = dos_classique_doc()
assert E.reconnaitre(DC)[0] == "dos_tresor"
xc = E.extraire(DC, "dos_tresor")
assert xc.variante == "dos_tresor_classique" and not xc.avertissements and not xc.illustrations and not xc.remplace_objets, (xc.variante, xc.avertissements)
assert xc.champs["titre.zone"] == [20, 81, 730, 215] and xc.champs["titre.contour"]["ep"] == 10 and xc.champs["valeur.actif"] is False and "sous_titre.texte" not in xc.champs
cc = C.construire_carte(ws5, xc, ws5.project / "ressources")
assert cc["variante"] == "dos_tresor_classique" and not cc["objets"] and cc["valeurs"]["image_fond.image"] == "FONDS/dos_tresor_classique.png", cc["valeurs"].get("image_fond.image")
assert "titre.zone" not in {k for k in cc["valeurs"] if k == "titre.zone" and cc["valeurs"][k] != ZT([20, 81, 730, 215])}
assert not list((ws5.project / "ressources" / "images" / "FONDS").glob("fond_*")) if (ws5.project / "ressources" / "images" / "FONDS").exists() else True, "fond du style : rien d'écrit"
assert render_card(cc, ws5.pack).size().width() == 780
# titre en position haute + sans contour : zone et contour propres à la carte
xh = E.extraire(dos_classique_doc(contour=False, haut=True), "dos_tresor")
ch = C.construire_carte(ws5, xh, ws5.project / "ressources")
assert ch["valeurs"]["titre.zone"] == ZT([20, 3, 730, 215]) and not ch["valeurs"]["titre.contour"], (ch["valeurs"]["titre.zone"], ch["valeurs"]["titre.contour"])
# décor différent : écrit dans ressources/images/FONDS et branché sur image_fond
xd = E.extraire(dos_classique_doc(decor=rgba_uni(768, 1152, (10, 80, 160))), "dos_tresor")
cdd = C.construire_carte(ws5, xd, ws5.project / "ressources")
fd = cdd["valeurs"]["image_fond.image"]
assert fd.startswith("FONDS/fond_") and cdd["valeurs"]["image_fond.actif"] is True and (ws5.project / "ressources" / "images" / fd).exists(), fd
assert any("Décor différent" in a for a in xd.avertissements)


def dos_valeur_doc(titre="BESTIAIRE", sous="CATACOMBES\nDE LA TERREUR", valeur="D11", partie="PARTIE 3", niveau="NIVEAU 9", nom="BACK.xcf"):
    cs = [Calque("VALEUR D", groupe=True, w=1014, h=1534, chemin=(0,)),
          Calque("D14", 349, 413, 316, 192, visible=False, markup=markup("D14"), chemin=(0, 0)),
          Calque("D11", 349, 413, 316, 192, visible=bool(valeur), markup=markup("D11"), chemin=(0, 1)),
          Calque("PARTIE", groupe=True, w=1014, h=1534, chemin=(1,)),
          Calque("PARTIE 3", 0, 589, 1015, 205, visible=bool(partie), markup=markup(partie or "PARTIE 3"), chemin=(1, 0)),
          Calque("NIVEAU", groupe=True, w=1014, h=1534, chemin=(2,)),
          Calque("NIVEAU 9", 0, 1361, 1014, 169, visible=bool(niveau), markup=markup(niveau or "NIVEAU 9"), chemin=(2, 0)),
          Calque("DONJON", 189, 150, 705, 205, visible=sous == "DONJON", markup=markup("DONJON"), chemin=(3,)),
          Calque("BESTIAIRE", 155, 21, 704, 205, visible=titre == "BESTIAIRE", markup=markup("BESTIAIRE"), chemin=(4,)),
          Calque("EVENEMENT", 65, 21, 704, 205, visible=titre == "EVENEMENT", markup=markup("EVENEMENT"), chemin=(5,)),
          Calque("CATACOMBES DE LA TERREUR", 0, 164, 1013, 293, visible=sous != "DONJON", markup=markup(sous if sous != "DONJON" else "CATACOMBES\nDE LA TERREUR"), chemin=(6,)),
          Calque("Calque", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (0, 0, 0)))]
    return L.Document(fabriquer(1014, 1534, cs), nom)


DV = dos_valeur_doc()
assert E.reconnaitre(DV)[0] == "dos_valeur" and E.reconnaitre(DT)[0] == "dos_tresor"
v = E.extraire(DV, "dos_valeur")
assert v.variante == "dos_valeur_catacombes" and v.champs == {"titre.texte": "BESTIAIRE", "sous_titre.texte": "CATACOMBES DE LA TERREUR", "valeur.actif": True, "valeur.texte": "D11",
                                                               "partie.actif": True, "partie.texte": "PARTIE 3", "niveau.actif": True, "niveau.texte": "NIVEAU 9"}, v.champs
assert v.titre == "D11" and not v.critiques
v2 = E.extraire(dos_valeur_doc("EVENEMENT", "DONJON", None, None, None), "dos_valeur")
assert v2.variante == "dos_valeur_donjon" and v2.champs["titre.texte"] == "EVENEMENT" and v2.champs["sous_titre.texte"] == "DONJON"
assert v2.champs["valeur.actif"] is False and v2.champs["partie.actif"] is False and v2.champs["niveau.actif"] is False and "valeur.texte" not in v2.champs
cv = C.construire_carte(ws5, v, ws5.project / "ressources")
assert cv["type"] == "dos_valeur" and cv["valeurs"]["partie.texte"] == "PARTIE 3" and cv["valeurs"]["niveau.actif"] is True and not cv["objets"]
assert render_card(cv, ws5.pack).size().width() == 780

# dos d'événement de donjon : gabarit réduit (groupe VALEUR D seul, sans PARTIE ni NIVEAU)
def dos_reduit_doc(valeur=None, titre="EVENEMENT", sous="DONJON", nom="BACK_DONJON.xcf"):
    cs = [Calque("VALEUR D", groupe=True, w=1014, h=1534, chemin=(0,)),
          Calque("D66", 349, 328, 316, 192, visible=False, markup=markup("D66"), chemin=(0, 0)),
          Calque("D11", 349, 328, 316, 192, visible=bool(valeur), markup=markup(valeur or "D11"), chemin=(0, 1)),
          Calque("DONJON", 189, 150, 636, 205, visible=sous == "DONJON", markup=markup("DONJON"), chemin=(1,)),
          Calque("EVENEMENT", 65, 21, 885, 205, visible=titre == "EVENEMENT", markup=markup("EVENEMENT"), chemin=(2,)),
          Calque("Calque", 0, 0, 8, 8, rgba=rgba_uni(8, 8, (0, 0, 0)))]
    return L.Document(fabriquer(1014, 1534, cs), nom)


DS = dos_reduit_doc()                                                  # sans numéro : dos simple
assert E.reconnaitre(DS) == ("dos_simple", .7), E.reconnaitre(DS)
ds = E.extraire(DS)
assert ds.variante == "dos_simple_donjon" and ds.champs == {"titre.texte": "EVENEMENT", "sous_titre.texte": "DONJON"} and not ds.avertissements, ds.champs
cds = C.construire_carte(ws5, ds, ws5.project / "ressources")
assert cds["type"] == "dos_simple" and cds["valeurs"]["sous_titre.texte"] == "DONJON" and not cds["objets"]
assert render_card(cds, ws5.pack).size().width() == 780
DD = dos_reduit_doc("D11")                                             # avec numéro : dos avec valeur D (D66)
assert E.reconnaitre(DD) == ("dos_valeur", .7), E.reconnaitre(DD)
dd = E.extraire(DD)
assert dd.variante == "dos_valeur_donjon" and dd.champs["valeur.actif"] is True and dd.champs["valeur.texte"] == "D11" and dd.champs["partie.actif"] is False and dd.champs["niveau.actif"] is False
cdd = C.construire_carte(ws5, dd, ws5.project / "ressources")
assert cdd["type"] == "dos_valeur" and cdd["valeurs"]["valeur.texte"] == "D11" and cdd["valeurs"]["valeur.actif"] is True
assert render_card(cdd, ws5.pack).size().width() == 780
assert E.reconnaitre(dos_valeur_doc("EVENEMENT", "DONJON", None, None, None))[0] == "dos_valeur"      # gabarit complet sans valeur : inchangé
assert E.reconnaitre(dos_reduit_doc(titre="AUTRE"))[0] is None                                        # sans titre de dos : pas reconnu

# --- 5. fichiers réels éventuels
reels = os.environ.get("YACM_XCF_REELS")
if reels:
    for f in sorted(Path(reels).rglob("*.xcf")):
        d = L.lire(f); p, s = E.reconnaitre(d)
        print(f.name, p, round(s, 2), [i.nom for i in E.extraire(d, p).illustrations] if p else "")
print("ok importeur xcf")
