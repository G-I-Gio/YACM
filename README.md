# YACM — Yet Another Card Maker

Éditeur de cartes pour Tabletop Simulator et pour l'impression (Python + PySide6). Le moteur ne connaît aucun jeu : un **pack** décrit le jeu. Le pack livré, `PACKS/warhammer_quest/`, reproduit les cartes de Warhammer Quest (1995).

## Lancer
- Installer [Python 3](https://www.python.org/downloads/) (testé avec 3.13 ; sous Windows, cocher « Add python.exe to PATH »), puis `pip install -r requirements.txt`.
- Windows : double-cliquer sur `LANCER.bat` (au premier lancement, l'application demande la langue).
- Ailleurs : `python APP.py`.
- Test d'installation : `TESTER_INSTALLATION.bat`. Journal de débogage : `LANCER_DEBUG.bat`.

Vos données sont dans `USERDATA/` (projets, exports, styles, configuration).

## Documentation
- Nouvelle documentation, en cours de réécriture : dossier `docs/` (point d'entrée `docs/index.md`).
- Site HTML : `python tools/doc_site.py` écrit `docs_site/index.html`.
- Ancienne documentation, conservée comme repère : `docs/archives/` (voir `docs/archives/INDEX.md`).
- Historique des versions : `CHANGELOG.md`.

## Pour les développeurs
Tests : `python tests/run_all.py` (PySide6 seul suffit). Les outils du dossier `tools/` (recadrage d'images, allègement de deck) demandent aussi Pillow et NumPy : `pip install -r requirements-dev.txt`. Voir `docs/contribuer/` (architecture, règles, publication).

## Licence et mentions
Code sous licence **MIT** (`LICENSE`). Le contenu du pack d'exemple `PACKS/warhammer_quest/` (images, polices, textes) n'est pas sous licence MIT. YACM est un projet de fans, sans lien avec Games Workshop : voir `MENTIONS.md` (mentions légales, procédure de retrait).

## Transparence sur l'IA
YACM est développé avec l'aide d'une IA (Claude, d'Anthropic) : le code, les tests et la documentation sont écrits par l'IA, sous la direction du mainteneur, qui décide des fonctions, relit les résultats et les valide. Le code est couvert par plus de 120 scripts de tests automatiques (`python tests/run_all.py`) et par des tests manuels du mainteneur ; une IA peut se tromper et des erreurs peuvent subsister. Les images du pack d'exemple sont en grande partie améliorées ou remixées par IA. Détails dans `MENTIONS.md`.
