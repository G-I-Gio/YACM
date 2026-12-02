"""Extensions dans l'interface : menu dynamique, interrupteur général, autorisation, action, erreur rattrapée, fenêtre de gestion."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox, QDialog
app = QApplication([])
from yacm_app import ui
from yacm_app import extensions_ui as eu
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
marque = tmp / "marque.txt"


def make(ident, body, actions):
    d = ws.user / "EXTENSIONS" / ident
    d.mkdir(parents=True, exist_ok=True)
    (d / "extension.json").write_text(json.dumps({"id": ident, "nom": ident.capitalize(), "version": "1.0", "entree": "main.py", "actions": actions}), encoding="utf-8")
    (d / "main.py").write_text(body, encoding="utf-8")
    ws.extensions.registre.set_extension_activee("globale:" + ident, True)       # case cochée (la case est testée à part)
    return d


def entrees(menu, avec_importeur=False):
    """Entrées du menu ; l'importeur XCF (livré avec le pack) est écarté sauf demande, pour ne tester que les extensions du test."""
    return [(a.text(), a.isEnabled(), a.menu()) for a in menu.actions() if not a.isSeparator() and (avec_importeur or not a.text().startswith("Importeur XCF"))]


# --- 1. interrupteur coupé : menu explicatif + « Gérer »
w.refresh_extensions_menu()
e = entrees(w.ext_menu)
assert [x[0] for x in e] == ["Les extensions sont désactivées", "Gérer les extensions…"] and not e[0][1] and e[1][1]

# --- 2. aucune extension installée, interrupteur activé par la fenêtre de gestion (avec confirmation)
asked = []
QMessageBox.warning = staticmethod(lambda *a, **k: (asked.append(a[1]), QMessageBox.Yes)[1])
dlg = eu.ExtensionsDialog(w)
assert not dlg.chk.isChecked()
dlg.chk.setChecked(True); dlg._toggle(True)
assert ws.extensions.actif and asked and dlg.chk.isChecked()
w.refresh_extensions_menu()
imp = entrees(w.ext_menu, True)
assert [x[0].split("  (")[0] for x in imp] == ["Importeur XCF", "Gérer les extensions…"] and "désactivée" in imp[0][0]   # l'interrupteur général n'active pas l'importeur
assert [a.text() for a in imp[0][2].actions()] == ["Activer…"]
assert [x[0] for x in entrees(w.ext_menu)] == ["Gérer les extensions…"]
# refus de la confirmation : l'interrupteur reste coupé
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.No)
ws.extensions.set_actif(False); dlg.refresh(); dlg._toggle(True)
assert not ws.extensions.actif and not dlg.chk.isChecked()
QMessageBox.warning = staticmethod(lambda *a, **k: (asked.append(a[1]), QMessageBox.Yes)[1])
dlg._toggle(True); assert ws.extensions.actif

# --- 2b. case à cocher de la fenêtre de gestion : cocher l'importeur livré l'active sans autre question, décocher le désactive
from PySide6.QtCore import Qt
g = ws.extensions
dlg2b = eu.ExtensionsDialog(w)
it = dlg2b.tree.topLevelItem(0); assert it.text(0) == "Importeur XCF" and it.checkState(0) == Qt.Unchecked and "case décochée" in it.text(3)
it.setCheckState(0, Qt.Checked)
imp_ext = g.get(it.data(0, Qt.UserRole)); assert g.activee(imp_ext) and g.etat(imp_ext) == "exemptee"
dlg2b.tree.topLevelItem(0).setCheckState(0, Qt.Unchecked); assert not g.activee(imp_ext) and g.etat(imp_ext) == "desactivee"
w.refresh_extensions_menu()

# --- 3. une extension à autoriser : menu « (à autoriser) », rien n'est exécuté ; l'action l'autorise puis s'exécute
make("outil", f"from pathlib import Path\nPath(r'{marque}').write_text('importé')\n"
     "def go(ctx):\n    ctx.fenetre._flash('go exécuté')\n    return 1\n"
     "def deck(ctx):\n    return 2\n",
     [{"id": "go", "libelle": "Faire ça", "fonction": "go", "portee": "aucune"}, {"id": "dk", "libelle": "Sur le deck", "fonction": "deck", "portee": "deck"}])
w.refresh_extensions_menu()
e = entrees(w.ext_menu)
assert e[0][0].startswith("Outil") and "à autoriser" in e[0][0].lower() and e[0][2] is not None and not marque.exists()
assert [a.text() for a in e[0][2].actions()] == ["Autoriser…"]
refus = {"n": 0}
eu.ActivationDialog.exec = lambda self: (refus.__setitem__("n", refus["n"] + 1), QDialog.Rejected)[1]
w.action_extension("globale:outil", "go")
assert refus["n"] == 1 and not marque.exists() and ws.extensions.etat(ws.extensions.get("globale:outil")) == "a_autoriser"
shown = []
eu.ActivationDialog.exec = lambda self: (shown.append(self), QDialog.Accepted)[1]
w.action_extension("globale:outil", "go")
assert shown and marque.exists() and "go exécuté" in w.status.text(), w.status.text()
assert ws.extensions.etat(ws.extensions.get("globale:outil")) == "autorisee"
w.refresh_extensions_menu()
sub = entrees(w.ext_menu)[0][2]
acts = {a.text(): a.isEnabled() for a in sub.actions()}
assert acts == {"Faire ça": True, "Sur le deck": False}, acts           # portée « deck » : désactivée sans deck ouvert

# --- 4. la fenêtre d'avertissement montre fichiers et empreinte ; les binaires sont signalés
d = ws.user / "EXTENSIONS" / "outil"; (d / "lib").mkdir(exist_ok=True); (d / "lib" / "rapide.pyd").write_bytes(b"MZ")
ext = ws.extensions.get("globale:outil"); info = ws.extensions.info(ext)
dlg2 = type("D", (eu.ActivationDialog,), {"exec": lambda self: 0})(ext, info)
labels = " ".join(l.text() for l in dlg2.findChildren(eu.QLabel))
assert "binaire" in labels and "lib/" in labels and info["hash"][:16] in labels and "SHA-256" in labels
assert any("rapide.pyd" in dlg2.findChildren(eu.QListWidget)[0].item(i).text() for i in range(dlg2.findChildren(eu.QListWidget)[0].count()))
(d / "lib" / "rapide.pyd").unlink(); (d / "lib").rmdir()

# --- 5. extension modifiée : réautorisation demandée avant d'exécuter
marque.unlink()
(d / "main.py").write_text((d / "main.py").read_text() + "\n# modifié\n")
assert ws.extensions.etat(ws.extensions.get("globale:outil")) == "modifiee"
shown.clear(); eu.ActivationDialog.exec = lambda self: (shown.append(self), QDialog.Rejected)[1]
w.action_extension("globale:outil", "go")
assert shown and not marque.exists() and not ws.extensions.charge("globale:outil")
eu.ActivationDialog.exec = lambda self: QDialog.Accepted
w.action_extension("globale:outil", "go"); assert marque.exists()

# --- 6. une extension qui plante : message avec lien vers son journal, journal écrit, l'application continue
msgs, questions = [], []
QMessageBox.exec = lambda self: (msgs.append((self.text(), self.informativeText())), 0)[1]
QMessageBox.clickedButton = lambda self: None
QMessageBox.question = staticmethod(lambda *a, **k: (questions.append(a[2]), QMessageBox.No)[1])
make("casse", "def go(ctx):\n    raise ValueError('kaboom')\n", [{"id": "go", "libelle": "Planter", "fonction": "go", "portee": "aucune"}])
w.action_extension("globale:casse", "go")
assert msgs and "kaboom" in msgs[-1][0] and "Casse" in msgs[-1][0] and "casse.log" in msgs[-1][1], msgs
jf = ws.user / "JOURNAUX" / "extensions" / "globale_casse.log"
assert jf.exists() and "ValueError: kaboom" in jf.read_text(encoding="utf-8") and "Traceback" in jf.read_text(encoding="utf-8")
assert not questions                                                          # une seule erreur : pas de proposition de désactivation
make("importe_mal", "raise RuntimeError('erreur à l'import'\n", [{"id": "go", "libelle": "X", "fonction": "go"}])     # erreur de syntaxe
msgs.clear(); w.action_extension("globale:importe_mal", "go"); assert msgs and "SyntaxError" in msgs[-1][0]
make("quitte", "import sys\ndef go(ctx):\n    sys.exit(3)\n", [{"id": "go", "libelle": "Quitter", "fonction": "go"}])
msgs.clear(); w.action_extension("globale:quitte", "go"); assert msgs and "fermeture" in msgs[-1][0]          # sys.exit() est ignoré
# trois erreurs de suite : proposition de désactiver (refusée d'abord : le compteur repart, puis acceptée)
w.action_extension("globale:casse", "go")
assert not questions
w.action_extension("globale:casse", "go")
assert questions and "3 fois" in questions[-1]
assert ws.extensions.etat(ws.extensions.get("globale:casse")) == "autorisee" and ws.extensions.erreurs_consecutives("globale:casse") == 0
QMessageBox.question = staticmethod(lambda *a, **k: (questions.append(a[2]), QMessageBox.Yes)[1])
for _ in range(3):
    w.action_extension("globale:casse", "go")
assert ws.extensions.etat(ws.extensions.get("globale:casse")) == "a_autoriser" and not ws.extensions.charge("globale:casse")
eu.ActivationDialog.exec = lambda self: QDialog.Accepted
w.refresh_extensions_menu()                                                   # le menu affiche « à autoriser » pour cette extension
assert any("casse" in x[0].lower() and "autoriser" in x[0].lower() for x in entrees(w.ext_menu))
ws.extensions.autoriser(ws.extensions.get("globale:casse"))
w.status.text()                                                               # la fenêtre répond toujours

# --- 6b. action sur le deck : journalisée (annulable depuis l'Historique), même si elle plante en chemin
ws.create_project("Ext"); ws.open_project("ext"); w.refresh_gallery()
w.action_new("tresor_classique"); w.card["valeurs"]["titre.texte"] = "AVANT"; w.commit(); w.action_save()
carte = w.path
make("edite", "import json\n"
     "def renomme(ctx):\n"
     "    for f in ctx.ws.card_files():\n"
     "        c = ctx.ws.load_card(f); c['valeurs']['titre.texte'] = 'PAR EXTENSION'; ctx.ws.save_card(c, f)\n"
     "def renomme_puis_plante(ctx):\n"
     "    renomme(ctx)\n"
     "    raise RuntimeError('après avoir écrit')\n",
     [{"id": "ok", "libelle": "Renommer", "fonction": "renomme", "portee": "deck"},
      {"id": "ko", "libelle": "Renommer puis planter", "fonction": "renomme_puis_plante", "portee": "deck"}])
eu.ActivationDialog.exec = lambda self: QDialog.Accepted
w.action_extension("globale:edite", "ok")
assert ws.load_card(carte)["valeurs"]["titre.texte"] == "PAR EXTENSION" and w.card["valeurs"]["titre.texte"] == "PAR EXTENSION"
op = ws.journal.history_ops()[0]
assert op["label"] == "Extension : Edite — Renommer" and op["kind"] == "extension", op["label"]
ws.undo_op(op["id"]); assert ws.load_card(carte)["valeurs"]["titre.texte"] == "AVANT"          # annulable
msgs.clear(); w.action_extension("globale:edite", "ko")
assert msgs and "après avoir écrit" in msgs[-1][0]
op = ws.journal.history_ops()[0]
assert op["label"] == "Extension : Edite — Renommer puis planter"                                # le changement fait avant l'erreur est annulable
ws.undo_op(op["id"]); assert ws.load_card(carte)["valeurs"]["titre.texte"] == "AVANT"
# carte modifiée mais non enregistrée : l'extension ne travaille jamais sur un état périmé (la question d'enregistrement est posée)
w.card["valeurs"]["titre.texte"] = "BROUILLON"; w.commit(); assert w.dirty
asked = []
QMessageBox.question = staticmethod(lambda *a, **k: (asked.append(a[1]), QMessageBox.Cancel)[1])
n_ops = len(ws.journal.ops); w.action_extension("globale:edite", "ok")
assert asked and len(ws.journal.ops) == n_ops and ws.load_card(carte)["valeurs"]["titre.texte"] == "AVANT"
w.dirty = False

# --- 6c. une extension décochée ne s'exécute pas (message), cochée elle demande son autorisation avant de s'activer
make("tiede", "def go(ctx):\n    return 1\n", [{"id": "go", "libelle": "Go", "fonction": "go"}])
g.set_activee(g.get("globale:tiede"), False)
w.action_extension("globale:tiede", "go"); assert "désactivée" in w.status.text() and not g.charge("globale:tiede")
eu.ActivationDialog.exec = lambda self: QDialog.Rejected
assert w._enable_extension(g.get("globale:tiede")) is False and not g.activee(g.get("globale:tiede"))     # refus : reste décochée
eu.ActivationDialog.exec = lambda self: QDialog.Accepted
assert w._enable_extension(g.get("globale:tiede")) is True and g.etat(g.get("globale:tiede")) == "autorisee"
shutil_rm = __import__("shutil").rmtree; shutil_rm(g.get("globale:tiede").dir)

# --- 7. fenêtre de gestion : liste, états, autoriser / retirer, détails
make("invalide", "pass\n", [{"id": "act", "libelle": "", "fonction": "f"}])
dlg = eu.ExtensionsDialog(w)
noms = {dlg.tree.topLevelItem(i).text(0): dlg.tree.topLevelItem(i).text(3) for i in range(dlg.tree.topLevelItemCount())}
assert noms["Outil"] == "Autorisée" and noms["Invalide"] == "Invalide" and noms["Casse"] == "Autorisée", noms
def select(name):
    for i in range(dlg.tree.topLevelItemCount()):
        if dlg.tree.topLevelItem(i).text(0) == name:
            dlg.tree.setCurrentItem(dlg.tree.topLevelItem(i)); return
select("Invalide"); assert not dlg.b_auth.isEnabled() and not dlg.b_revoke.isEnabled() and "libelle" in dlg.det.text()
select("Outil"); assert dlg.b_revoke.isEnabled() and not dlg.b_auth.isEnabled()
select("Casse"); assert dlg.b_log.isEnabled()                    # un journal existe pour cette extension
select("Outil"); assert not dlg.b_log.isEnabled()
dlg._revoke(); assert ws.extensions.etat(ws.extensions.get("globale:outil")) == "a_autoriser"
select("Outil"); assert dlg.b_auth.isEnabled() and not dlg.b_revoke.isEnabled()
dlg._authorize(); assert ws.extensions.etat(ws.extensions.get("globale:outil")) == "autorisee"
# interrupteur coupé depuis la fenêtre : tout est déchargé, menu explicatif
dlg._toggle(False); assert not ws.extensions.actif and not ws.extensions.charge("globale:casse")
assert entrees(w.ext_menu)[0][0] == "Les extensions sont désactivées"
w.dirty = False
print("ok")
