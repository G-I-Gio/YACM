"""Règle générale : rien n'est écrit sans geste explicite. Sessions temporaires (deck / carte / exemple), importer ou abandonner,
récents, démarrage vide."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QInputDialog

app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine import render_card

tmp = Path(tempfile.mkdtemp())


def click(text):
    """Appuie sur le bouton `text` de la prochaine boîte de dialogue ouverte."""
    def go():
        box = app.activeModalWidget()
        if box is None:
            QTimer.singleShot(50, go)
            return
        for b in box.buttons():
            if text in b.text():
                b.click()
                return
        raise AssertionError(f"bouton « {text} » absent : {[b.text() for b in box.buttons()]}")
    QTimer.singleShot(50, go)


def mkwin(name):
    ws = Workspace(user=tmp / name)
    ui.apply_theme(app, tmp / name / "cache")
    w = ui.MainWindow(ws)
    w.show()
    return ws, w


def projets(ws):
    return sorted(p.name for p in (ws.user / "PROJETS").iterdir())


def temps(ws):
    return [p for p in (ws.user / "TEMP").iterdir()]


# ---- préparation : un deck avec une image de calque, exporté en .yacmdeck (autre « machine » = autre dossier utilisateur)
ws1, w1 = mkwin("u1")
img = QImage(200, 200, QImage.Format_ARGB32)
img.fill(QColor("#ff00aa"))
(tmp / "perso.png").parent.mkdir(exist_ok=True)
img.save(str(tmp / "perso.png"))
rel = ws1.import_image(tmp / "perso.png")
ws1.open_project(ws1.create_project("Source").name)
c = ws1.new_card("tresor_classique")
c["objets"].append(ws1.make_image_object(c, rel))
before = render_card(c, ws1.pack)
ws1.save_card(c, ws1.project / "a.yacmcard")
dk = tmp / "source.yacmdeck"
ws1.export_deck_file(dk, "complet")

# ---- démarrage vide + récents
ws, w = mkwin("u2")
assert ws.project is None and ws.session is None
assert not ws.recents()
ws.create_project("Perso")
assert [r["nom"] for r in ws.recents()] == ["Perso"]
w2 = ui.MainWindow(Workspace(user=tmp / "u2"))      # « relancer l'appli »
assert w2.data.project is None, "le dernier deck ne doit plus se rouvrir tout seul"
w2.close()
ws.open_project("perso")                              # on ne garde pas de deck ouvert pour la suite
ws.project = None

# ---- 1. ouvrir un deck : session temporaire, rien d'écrit
w.open_any(dk)
assert ws.session and ws.session["kind"] == "deck"
assert projets(ws) == ["perso"], projets(ws)
assert ws.image(rel) is not None
assert not any((ws.overlay_dir(ws.pack.id) / "images").rglob("*.png")), "bibliothèque intacte"
card = ws.load_card(ws.card_files()[0])
assert render_card(card, ws.pack) == before
assert any(p.name == "ressources" for p in ws.project.iterdir())
# ---- 2. fermer sans modifier : tout est nettoyé, rien d'importé
assert w._leave_session()
assert ws.session is None and ws.project is None and not temps(ws) and projets(ws) == ["perso"]
assert ws.image(rel) is None
print("1-2 OK : ouvrir puis fermer sans modifier")

# ---- 3. modifier puis quitter : Abandonner -> rien n'est importé
w.open_any(dk)
d = ws.deck()
d["nom"] = "Modifié"
ws.save_deck(d)
assert ws.session_modified()
click("Annuler")
assert not w._leave_session() and ws.session is not None            # Annuler : on reste
click("Abandonner")
assert w._leave_session()
assert ws.session is None and not temps(ws) and projets(ws) == ["perso"]
print("3 OK : modifié puis abandonné")

# ---- 4. modifier puis Enregistrer : rester temporaire (la question n'est posée qu'une fois)
w.open_any(dk)
w._load_into_ui(ws.load_card(ws.card_files()[0]), ws.card_files()[0])
w.card["valeurs"]["titre.texte"] = "TITRE CHANGÉ"
w.dirty = True
click("Rester")
assert w.action_save()
assert ws.session and ws.session["asked"] and projets(ws) == ["perso"]
w.dirty = True
assert w.action_save()                                               # pas de nouvelle question (sinon blocage)
# ---- 5. puis quitter : Importer
click("Importer")
assert w._leave_session()
assert ws.session is None
assert projets(ws) == ["perso", "source"] and not temps(ws), projets(ws)
assert ws.project.name == "source" and (ws.project / "ressources" / "images").is_dir()
assert ws.image(rel) is not None, "les images restent avec le projet importé"
assert any(r["id"] == "source" for r in ws.recents())
assert not any((ws.overlay_dir(ws.pack.id) / "images").rglob("*.png")), "toujours rien dans la bibliothèque"
out = tmp / "export.yacmdeck"
ws.export_deck_file(out, "minimal")
import zipfile
assert any(n.endswith("perso.png") for n in zipfile.ZipFile(out).namelist()), "l'export emporte les images du projet"
print("4-5 OK : enregistré en temporaire puis importé")

# ---- 6. Enregistrer propose d'importer immédiatement
ws.project = None
w.open_any(dk)
w._load_into_ui(ws.load_card(ws.card_files()[0]), ws.card_files()[0])
w.card["valeurs"]["titre.texte"] = "AUTRE TITRE"
w.dirty = True
click("Importer")
assert w.action_save()
assert ws.session is None and "source_2" in projets(ws) and Path(w.path).parent.name == "source_2", (projets(ws), w.path)
print("6 OK : importer au moment d'enregistrer")

# ---- 7. decks d'exemple du pack : session temporaire
assert len(ws.examples()) == 4, ws.examples()
ws.project = None
n_before = projets(ws)
slug, nom = ws.examples()[0]
ws.start_example_session(slug)
assert ws.session and ws.project.parent == ws.user / "TEMP" and ws.card_files()
for f in ws.card_files():
    render_card(ws.load_card(f), ws.pack)                    # les cartes d'exemple s'affichent
w.refresh_gallery()
assert w._leave_session() and projets(ws) == n_before and not temps(ws)
print("7 OK : exemples en session temporaire")

# ---- 7b. nouveau deck : temporaire tant qu'on n'enregistre pas
w._leave_session()
n_before = projets(ws)
QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon nouveau deck", True))
w._new_deck()
assert ws.session and ws.session.get("nouveau") and projets(ws) == n_before, projets(ws)
assert not ws.session_modified()
assert w._leave_session() and projets(ws) == n_before and not temps(ws), "un deck vide jamais enregistré ne laisse rien"
w._new_deck()
w.card["valeurs"]["titre.texte"] = "CARTE"
w.dirty = True
click("Importer")
assert w.action_save()
assert ws.session is None and "mon_nouveau_deck" in projets(ws) and any(r["id"] == "mon_nouveau_deck" for r in ws.recents()), projets(ws)
print("7b OK : nouveau deck temporaire puis enregistré")

# ---- 7c. fermer le deck / fichier en cours
w.action_close()
assert ws.project is None and ws.session is None and w.welcome.isVisible() is not None
w.open_any(dk)
w.action_close()                                              # session non modifiée : fermée sans question
assert ws.project is None and ws.session is None and not temps(ws)
print("7c OK : fermer le deck")

# ---- 7d. menu Fichier > Récents : jamais vide, entrées cliquables
from PySide6.QtWidgets import QToolButton
fmenu = [b for b in w.findChildren(QToolButton) if b.text() == "Fichier"][0].menu()
fmenu.aboutToShow.emit()
assert w.recent_menu.isEnabled() and len(w.recent_menu.actions()) >= 1
acts = [a for a in w.recent_menu.actions() if a.isEnabled() and not a.isSeparator() and "Vider" not in a.text()]
assert acts, [a.text() for a in w.recent_menu.actions()]
acts[0].trigger()
assert ws.project is not None or ws.session is not None
w.action_close()
print("7d OK : récents cliquables")

# ---- 8. carte d'un fichier : session ; Enregistrer dans le deck emporte ses images dans le projet
f = tmp / "carte.yacmcard"
ws1.write_copy(c, f, "complet")
ws.open_project("perso")
w._load_into_ui(ws.new_card(), None)
w.open_any(f)
assert ws.session["kind"] == "card" and ws.image(rel) is not None and not w.dirty
assert not (ws.project / "ressources").exists()
assert w.action_save()
assert ws.session is None and (ws.project / "ressources" / "images").is_dir()
assert ws.image(rel) is not None
print("8 OK : carte d'un fichier enregistrée dans un deck")

# ---- 9. vider les récents
assert ws.recents()
w._clear_recents()
assert ws.recents() == [] and "perso" in projets(ws), "l'historique seul est effacé"
print("9 OK : récents vidés")

# ---- 10. un dossier temporaire oublié est nettoyé au démarrage
(ws.user / "TEMP" / "oublie").mkdir()
ws.secours.liberer()                                  # « relancer l'appli » : l'ancienne instance a quitté
Workspace(user=ws.user)
assert not (ws.user / "TEMP" / "oublie").exists()
print("OK")
