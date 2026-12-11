"""Cohérence de l'interface (garde-fou statique, sans Qt) : une même tâche, un même geste.
1. Toute question `QMessageBox.question` donne son bouton par défaut ; une suppression ou un remplacement a « Annuler » par défaut (`confirmer`).
2. Choisir une image : la bibliothèque d'images (`choisir_images`), jamais le sélecteur de fichiers (sauf « Importer… » de la bibliothèque elle-même).
3. Choisir une couleur : `choisir_couleur` (couleurs du pack, favoris, récentes) ; `QColorDialog` n'est permis que dans les éditeurs de couleurs et de dégradés.
4. Une seule teinte d'avertissement : `couleurs_ui.AVERTISSEMENT` (la feuille de style `ui.py` mise à part)."""
import ast, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "yacm_app"

IMAGES_FICHIERS = {"dialogs/bibliotheque_styles.py"}                                                    # « Importer… » de la bibliothèque
COULEURS_EDITEURS = {"widgets_peinture.py", "dialogs/palettes_dialog.py", "dialogs/panneau_couleur.py"}
HORS_THEME = {"ui.py", "couleurs_ui.py"}

erreurs = []
for f in sorted(APP.rglob("*.py")):
    rel = f.relative_to(APP).as_posix()
    src = f.read_text(encoding="utf-8")
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)):
            continue
        classe, appel = n.func.value.id, n.func.attr
        texte = ast.unparse(n)
        if classe == "QMessageBox" and appel == "question":
            if not (len(n.args) >= 5 or any(k.arg == "defaultButton" for k in n.keywords)):
                erreurs.append(f"{rel}:{n.lineno} : QMessageBox.question sans bouton par défaut (utiliser `confirmer` pour une suppression ou un remplacement)")
            elif re.search(r"tr\('(Supprimer|Retirer|Remplacer|Vider|Écraser)", texte) and (len(n.args) < 5 or ast.unparse(n.args[4]) not in ("QMessageBox.Cancel", "QMessageBox.No")):
                erreurs.append(f"{rel}:{n.lineno} : une suppression ou un remplacement a « Annuler » par défaut (utiliser `confirmer`)")
        if classe == "QFileDialog" and appel in ("getOpenFileName", "getOpenFileNames") and re.search(r"png|jpe?g|[Ii]mages?\b", texte) and rel not in IMAGES_FICHIERS:
            erreurs.append(f"{rel}:{n.lineno} : choisir une image passe par la bibliothèque (`choisir_images`), pas par le sélecteur de fichiers")
        if classe == "QColorDialog" and appel == "getColor" and rel not in COULEURS_EDITEURS:
            erreurs.append(f"{rel}:{n.lineno} : choisir une couleur passe par `choisir_couleur` (widgets_peinture), pas par QColorDialog")
    if rel not in HORS_THEME and re.search(r"#f0a25a|#e8a04a", src, re.I):
        erreurs.append(f"{rel} : couleur d'avertissement en dur : utiliser `couleurs_ui.AVERTISSEMENT`")
assert not erreurs, "\n" + "\n".join(erreurs)
print("OK test_coherence_ui")
