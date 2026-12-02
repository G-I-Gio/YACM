# YACM — Yet Another Card Maker

Éditeur de cartes pour Tabletop Simulator et pour l'impression (Python + PySide6). Le moteur ne connaît aucun jeu : un **pack** décrit le jeu. Le pack livré, `PACKS/warhammer_quest/`, reproduit les cartes de Warhammer Quest (1995).

## Lancer
- Windows : double-cliquer sur `LANCER.bat` (au premier lancement, l'application demande la langue).
- Ailleurs : `pip install -r requirements.txt` puis `python APP.py`.
- Test d'installation : `TESTER_INSTALLATION.bat`. Journal de débogage : `LANCER_DEBUG.bat`.

Vos données sont dans `USERDATA/` (projets, exports, styles, configuration).

## Documentation
- Nouvelle documentation, en cours de réécriture : dossier `docs/` (point d'entrée `docs/index.md`).
- Site HTML : `python tools/doc_site.py` écrit `docs_site/index.html`.
- Ancienne documentation, conservée comme repère : `docs/archives/` (voir `docs/archives/INDEX.md`).
- Historique des versions : `CHANGELOG.md`.

## Pour les développeurs
Tests : `python tests/run_all.py`. Voir `docs/contribuer/` (architecture, règles, publication).

## Licence et mentions
Code sous licence **MIT** (`LICENSE`). Le contenu du pack d'exemple `PACKS/warhammer_quest/` (images, polices, textes) n'est pas sous licence MIT. YACM est un projet de fans, sans lien avec Games Workshop : voir `MENTIONS.md` (mentions légales, procédure de retrait).
