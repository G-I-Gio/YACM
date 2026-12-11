"""Marge de style (P6.I5) : le dessin est rendu réduit et centré dans un cadre de la couleur du style ; l'aperçu convertit les coordonnées."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card, marge_du_style, marge_heritee

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors

# 1. les deux styles d'événement ont une marge de 10 px ; les autres cartes n'en ont pas
for sid, couleur in (("evenement_simple", "#3f3124"), ("evenement_donjon", "#000000")):
    c = sty.new_card(pk, sid)
    img, rep = render_card(c, pk, with_report=True)
    assert (img.width(), img.height()) == (780, 1230)
    dx, dy, k = rep.marge
    assert abs(dx - 10) < 0.01 and abs(k - 760 / 780) < 1e-6 and abs(dy - (1230 - 1230 * k) / 2) < 0.01, rep.marge
    assert img.pixelColor(2, 2).name() == couleur and img.pixelColor(777, 1227).name() == couleur and img.pixelColor(384, 5).name() == couleur
    assert img.pixelColor(384, 600).name() != couleur, "le dessin occupe le centre"
    half = render_card(c, pk, scale=0.5)
    assert (half.width(), half.height()) == (390, 615) and half.pixelColor(1, 1).name() == couleur
assert render_card(sty.new_card(pk, "monstre_parchemin"), pk, with_report=True)[1].marge is not None, "défaut du pack (10 px)"
pk.manifest["defauts"]["marge"] = {"px": 0}
assert render_card(sty.new_card(pk, "monstre_parchemin"), pk, with_report=True)[1].marge is None, "0 px au niveau du pack : aucune marge"
pk.manifest["defauts"]["marge"] = {"px": 10, "couleur": "auto"}

# 2. couleur automatique : elle suit le cadre (ici teinté) ; couleur choisie : celle demandée
c = sty.new_card(pk, "evenement_simple")
c["valeurs"]["bordures.teinte"] = {"type": "couleur", "couleur": "#2b4f7a"}
assert render_card(c, pk).pixelColor(2, 2).name() == "#2b4f7a", "auto : suit la teinte du cadre"
c["marge"] = {"couleur": "#ff0000"}
assert render_card(c, pk).pixelColor(2, 2).name() == "#ff0000" and render_card(c, pk, with_report=True)[1].marge is not None

# 3. cascade pack › type › style › carte : chaque niveau ne remplace que les clés qu'il donne
c = sty.new_card(pk, "evenement_donjon")
assert marge_heritee(c, pk) == {"px": 10.0, "couleur": "auto", "rayon": 0.0}
pk.manifest["defauts"]["marge"] = {"px": 4, "couleur": "#112233"}
sty_donjon = pk.styles["evenement_donjon"]; sauve = sty_donjon.pop("marge")
assert marge_heritee(c, pk) == {"px": 4.0, "couleur": "#112233", "rayon": 0.0}, "pack seul"
pk.types["evenement"]["marge"] = {"px": 6}
assert marge_heritee(c, pk) == {"px": 6.0, "couleur": "#112233", "rayon": 0.0}, "le type remplace seulement px"
sty_donjon["marge"] = {"couleur": "auto"}
assert marge_heritee(c, pk) == {"px": 6.0, "couleur": "auto", "rayon": 0.0}, "le style remplace seulement la couleur"
c["marge"] = {"px": 12}
assert marge_heritee(c, pk, "carte") == {"px": 12.0, "couleur": "auto", "rayon": 0.0} and marge_heritee(c, pk) == {"px": 6.0, "couleur": "auto", "rayon": 0.0}
assert abs(render_card(c, pk, with_report=True)[1].marge[2] - (780 - 24) / 780) < 1e-6
c["marge"] = {"px": 0}
assert render_card(c, pk, with_report=True)[1].marge is None, "0 px : pas de marge"
del c["marge"]
for k in ("marge",):
    pk.manifest["defauts"].pop(k); pk.types["evenement"].pop(k)
sty_donjon["marge"] = sauve
# valeurs invalides : ignorées
for mauvais in ({"px": -3}, {"px": 500}, "x", {"px": True}, {"couleur": "rouge"}):
    pk.styles["evenement_simple"]["marge"] = mauvais
    cs = sty.new_card(pk, "evenement_simple")
    assert marge_du_style(cs, pk, 780, 1230) is None, mauvais
pk.styles["evenement_simple"]["marge"] = {"px": 10, "couleur": "auto"}

# 4. aperçu : les coordonnées de dessin tiennent compte de la marge (un clic au centre reste au centre)
from yacm_app.widgets import Preview
w = Preview(); w.resize(600, 900); w.size_card = (780, 1230)
s, ox, oy = w._geom()
centre = QPointF(ox + 390 * s, oy + 615 * s)
w.marge = None
assert abs(w._to_card(centre).x() - 390) < 0.01
dy = (1230 - 1230 * 760 / 780) / 2
w.marge = (10.0, dy, 760 / 780)
p = w._to_card(centre)
assert abs(p.x() - 390) < 0.01 and abs(p.y() - 615) < 0.01, p
coin = QPointF(ox + 10 * s, oy + dy * s)                       # début du dessin dans la carte = (0, 0) en coordonnées de dessin
q = w._to_card(coin)
assert abs(q.x()) < 0.01 and abs(q.y()) < 0.01, q
print("marge OK")
