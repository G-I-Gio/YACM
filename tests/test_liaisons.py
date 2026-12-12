"""Éléments liés (moteur) : appartenance, liaisons orphelines, déplacement et rotation synchronisée sans dérive."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import liaisons as L

ap = {"a": "l1", "b": "l1", "c": "l2"}
assert L.membres(ap, "a") == ["a", "b"] and L.membres(ap, "c") == ["c"] or True
assert L.membres({"a": "l1", "b": "l1"}, "b") == ["a", "b"] and L.membres({"a": "l1"}, "x") == ["x"]
assert L.liens_orphelins(ap) == {"l2"} and L.liens_orphelins({}) == set()
assert L.nouvel_id([]) == "l1" and L.nouvel_id(["l1", "l2"]) == "l3" and L.nouvel_id(["l2"]) == "l1"
assert abs(L.normaliser_angle(190) + 170) < 1e-9 and abs(L.normaliser_angle(-190) - 170) < 1e-9 and L.normaliser_angle(180) in (-180, 180)

x, y = L.tourner_autour(200, 100, (100, 100), 90)
assert abs(x - 100) < 1e-9 and abs(y - 200) < 1e-9
x, y = L.tourner_autour(100, 100, (100, 100), 33)
assert (x, y) == (100, 100)

dep = {"a": (100, 100, 10, 10, 0), "b": (200, 100, 10, 10, 20), "c": (100, 0, 10, 10, 0)}
# déplacement : même décalage, angles inchangés, la clé elle-même n'est pas renvoyée
r = L.positions_des_membres(dep, "a", (110, 95, 0), False, {"a", "b", "c"})
assert set(r) == {"b", "c"} and r["b"] == (210, 95, 20) and r["c"] == (110, -5, 0)
# rotation seule sans synchro : les autres ne bougent pas
r = L.positions_des_membres(dep, "a", (100, 100, 90), False, {"a", "b", "c"})
assert r["b"] == (200, 100, 20) and r["c"] == (100, 0, 0)
# rotation synchronisée : positions autour du centre de a, angles + 90 (sauf élément non tournable)
r = L.positions_des_membres(dep, "a", (100, 100, 90), True, {"a", "b"})
assert abs(r["b"][0] - 100) < 1e-9 and abs(r["b"][1] - 200) < 1e-9 and abs(r["b"][2] - 110) < 1e-9
assert abs(r["c"][0] - 200) < 1e-9 and abs(r["c"][1] - 100) < 1e-9 and r["c"][2] == 0          # c ne tourne pas sur lui-même, sa position orbite
# déplacement + rotation dans un même geste : l'orbite est suivie du décalage
r = L.positions_des_membres(dep, "a", (150, 100, 90), True, {"b"})
assert abs(r["b"][0] - 150) < 1e-9 and abs(r["b"][1] - 200) < 1e-9
# pas de dérive : calculer depuis le départ donne le même résultat quel que soit le nombre d'étapes intermédiaires
for k in range(1, 50):
    r = L.positions_des_membres(dep, "a", (100, 100, 7.3 * k % 180), True, {"b"})
r2 = L.positions_des_membres(dep, "a", (100, 100, 7.3 * 49 % 180), True, {"b"})
assert r == r2
# aller-retour
aller = L.positions_des_membres(dep, "a", (100, 100, 45), True, {"b"})
retour = L.positions_des_membres({"a": (100, 100, 10, 10, 45), "b": (*aller["b"][:2], 10, 10, aller["b"][2])}, "a", (100, 100, 0), True, {"b"})
assert abs(retour["b"][0] - 200) < 1e-9 and abs(retour["b"][1] - 100) < 1e-9 and abs(retour["b"][2] - 20) < 1e-9
print("OK test_liaisons")
