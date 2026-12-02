# Contribuer : règles du dépôt

Ces règles viennent du chantier de fiabilisation (25–26/11/2026). Elles sont vérifiées par `python tests/run_all.py`, en particulier `tests/test_qualite.py`.

## Avant de coder
1. Trouver le bon fichier dans `docs/qui_fait_quoi.md`. Une nouvelle responsabilité = un nouveau fichier (ou un nouveau mixin), jamais une annexe d'un fichier existant.
2. Le moteur ne connaît aucun jeu et n'importe pas l'interface. Une règle propre à un jeu va dans le pack (`PACKS/<pack>/`), jamais dans `yacm_engine/`.

## Seuils (cliquet)
| Mesure | Limite |
|---|---|
| lignes par fichier | 400 |
| lignes par fonction | 50 |
| complexité d'une fonction | 15 |
| paramètres d'une fonction | 7 |
| `except Exception` / `except: pass` | aucun nouveau : attraper l'erreur précise, ou journaliser (`_log.exception`) et le dire à l'utilisateur |
| `pyflakes` | propre (moteur, application, pack, outils, tests) |

Ce qui dépasse déjà est listé dans `tests/qualite_base.json` avec sa valeur du jour : **elle ne peut que baisser**. Après avoir simplifié du code : `python tools/qualite.py --ecrire`. Une fonction déplacée d'un fichier à l'autre compte comme nouvelle tant que la base n'est pas réécrite : la réécrire dans le même lot.

## Erreurs
- Erreur d'une exception montrée à l'utilisateur : `afficher_erreur(self, titre, exc)` (`yacm_app/erreurs.py`), pas un `QMessageBox.warning(…, str(exc))` de plus.
- Écriture d'un fichier utilisateur : écrire de façon sûre (fichier temporaire puis remplacement) ou passer par les fonctions existantes ; garder une sauvegarde quand on modifie un type (`modifier_type`).

## Interface
- Un nouveau champ se déclare dans le nœud (`noeud.json`, `ui`) : `interface.py` le dessine ; ne pas câbler un widget à la main.
- Un nouveau dialogue va dans `yacm_app/dialogs/<famille>.py` et se réexporte dans `__init__`.
- Une nouvelle action de la fenêtre va dans le mixin de son métier (`yacm_app/fenetre/`), pas dans `ui.py`.
- Les textes visibles passent par `tr("…")`.

## Tests
- Toute correction ou fonction a un test : `tests/test_*.py` (moteur, données) ou `tests/ui_*.py` (fenêtre hors écran). Un test = un script autonome qui affiche `OK …` et échoue par `assert`.
- Les rendus V3.6 (`p1_compare.py`, `p4_compare.py`) restent verts : tout changement de rendu doit être voulu, documenté et neutralisé dans ces comparaisons.
- Lancer `python tests/run_all.py` en entier avant de livrer ; **jamais deux fois en même temps** (dossiers temporaires partagés).
- Un test qui remplace un dialogue ou une classe Qt vise le module qui l'utilise (`yacm_app.fenetre.editeur_type.ElementDialog`, pas `yacm_app.ui`).

## Livrer un lot
1. Suite complète verte, `python tools/qualite.py` « cliquet respecté ».
2. `CHANGELOG.md` (une entrée par lot), `BILAN_ETAT.md` si l'état change.
3. `python tools/horodater.py` sur une copie, zip `YACM_AAAAMMJJ-HHMM.zip` sans `USERDATA`.
4. Après toute modification de l'extension XCF du pack Warhammer : `python tools/extension_hash.py … --ecrire` et incrémenter les versions (voir README).
