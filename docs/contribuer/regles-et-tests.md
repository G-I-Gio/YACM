---
titre: Règles du dépôt et tests
parcours: contribuer
niveau: avancé
prerequis: avoir lu l'architecture
mots_cles: tests, qualité, cliquet, erreurs, interface
version_logiciel: 20261128-2018
---
# Règles du dépôt et tests

**Objectif** : écrire du code que la suite de tests accepte.

## Avant de coder
1. Trouvez le bon fichier dans [l'architecture](architecture.md). Une nouvelle responsabilité = un nouveau fichier ou un nouveau mixin, jamais une annexe d'un fichier existant.
2. Une règle propre à un jeu va dans le pack, jamais dans `yacm_engine/`.

## Seuils (cliquet de qualité)
| Mesure | Limite |
|---|---|
| lignes par fichier | 400 |
| lignes par fonction | 50 |
| complexité d'une fonction | 15 |
| paramètres d'une fonction | 7 |
| `except Exception` / `except: pass` | aucun nouveau : attraper l'erreur précise, ou journaliser et le dire à l'utilisateur |
| `pyflakes` | propre |

Ce qui dépasse déjà est listé dans `tests/qualite_base.json` avec sa valeur du jour : **elle ne peut que baisser**. Après avoir simplifié du code : `python tools/qualite.py --ecrire`.

## Erreurs, fichiers, interface
- Une erreur montrée à l'utilisateur passe par `afficher_erreur` (`yacm_app/erreurs.py`).
- Une écriture de fichier utilisateur est sûre (fichier temporaire puis remplacement) ; on garde une sauvegarde quand on modifie un type.
- Un nouveau champ se déclare dans le nœud (`noeud.json`, `ui`), pas à la main dans la fenêtre. Un dialogue va dans `yacm_app/dialogs/`, une action dans le mixin de son métier.
- **Tout texte visible passe par `tr("…")`** ; `tests/test_langues.py` refuse les nouveaux textes hors `tr()`.
- **Un même geste pour une même tâche** (`tests/test_coherence_ui.py` le garde) : choisir une image = `choisir_images` (bibliothèque) ; choisir une couleur = `choisir_couleur` (menu du pack) ; supprimer ou remplacer = `confirmer` (« Annuler » par défaut). Une feuille de style de widget porte un sélecteur (`QPushButton{…}`), sinon elle gagne les fenêtres filles.
- **Boutons d'un dialogue** : l'action principale d'abord et par défaut, « Annuler » à droite, « Fermer » seul pour une fenêtre de gestion. Un dialogue de sécurité (autoriser du code) met « Annuler » en premier et par défaut. `QDialogButtonBox` convient aux dialogues OK / Annuler standard ; des boutons faits main sont normaux dès qu'ils portent un verbe propre (« Générer », « Utiliser cette couleur »).
- **Message de réussite** : une fenêtre modale seulement si l'on doit lire le détail d'un résultat (chemin écrit, liste d'erreurs) ou si l'on refuse quelque chose ; sinon la barre d'état (`self._flash`).
- **Géométrie des fenêtres** : mémorisée automatiquement (`yacm_app/geometrie.py`) pour la fenêtre principale et pour tout dialogue redimensionnable, sous le nom de sa classe. Un dialogue à taille fixe ou une fenêtre système n'est pas suivi.

## Tests
- Un test est un script autonome : `tests/test_*.py` (moteur, données) ou `tests/ui_*.py` (fenêtre hors écran). Il affiche `OK …` et échoue par `assert`. S'il dépend de quelque chose d'absent de la machine (une police, par exemple), il se termine par `raise SystemExit(77)` : `run_all.py` l'affiche « IGNORÉ » et le signale dans le bilan, au lieu de le compter réussi.
- Lancez la suite entière : `python tests/run_all.py` (environ quatre minutes). **Jamais deux fois en même temps** : les dossiers temporaires sont partagés.
- Les comparaisons de rendu de la V3.6 (`p1_compare.py`, `p4_compare.py`) doivent rester vertes : un changement de rendu doit être voulu et neutralisé dans ces comparaisons.
- `python tests/test_documentation.py` vérifie la documentation : en-têtes, liens, images, et libellés cités présents dans l'application.

## Voir aussi
- [Publier une version](publier-une-version.md)
