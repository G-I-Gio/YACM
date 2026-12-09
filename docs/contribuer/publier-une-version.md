---
titre: Publier une version
parcours: contribuer
niveau: avancé
prerequis: suite de tests verte
mots_cles: version, horodatage, livraison, zip
version_logiciel: 20261128-2018
---
# Publier une version

**Objectif** : fabriquer l'archive à livrer.

## Étapes
1. **Tests** : `python tests/run_all.py` entièrement vert, et `python tools/qualite.py` indique « cliquet respecté ».
2. **Journal** : une entrée par lot dans `CHANGELOG.md` ; `BILAN_ETAT.md` si l'état du projet change.
3. **Version du pack** : tout changement qui modifie l'aspect des cartes d'un pack livré (mise en page, police, interlettrage, image, couleur) incrémente `version` dans son `pack.json` : deux installations de même version doivent produire les mêmes PNG. (`historique_format` garde, lui, la version où le format a changé.)
3b. **Extension modifiée** : après toute modification d'un fichier d'une extension livrée avec un pack, recalculez son empreinte : `python tools/extension_hash.py PACKS/<pack>/extensions/<id> --ecrire`, et incrémentez les versions. `tests/test_extensions.py` le rappelle.
4. **Copie propre** : travaillez sur une copie du dépôt, sans `USERDATA`, sans dossiers `__pycache__` ni `.pytest_cache`.
5. **Version** : `python tools/horodater.py <copie>` écrit l'heure de Paris (`AAAAMMJJ-HHMM`) dans `VERSION`.
6. **Archive** : lancez `CREER_RELEASE.bat` (menu). Les options **USER** et **DEV** écrivent `RELEASES\YACM_<VERSION>_USER.zip` ou `_DEV.zip`, avec un dossier `YACM` à la racine. La release USER omet `ref_v36`, `tests/` et les outils de migration V3.6 ; la DEV garde tout. Le dossier `exemples/` (pack d'exemple, données du test d'installation) est dans les deux.
7. **Documentation** : régénérez les captures (`python tools/doc_captures.py`) si l'interface a changé, puis le site (`python tools/doc_site.py`).

## Publier sur GitHub
1. **Numéro** : tag `v0.0.1+<VERSION>` (numéro de version, puis l'horodatage du fichier `VERSION` après le `+`). Le nom du ZIP garde l'horodatage seul.
2. **Notes** : reprenez l'entrée du `CHANGELOG.md`, en langage utilisateur.
3. **Fichiers à joindre** : le ZIP **USER** (celui que l'on télécharge pour utiliser YACM) ; le ZIP DEV est facultatif.
4. **Mentions** : `LICENSE` et `MENTIONS.md` sont dans le dépôt et dans les archives ; ne publiez pas sans eux.
5. **Retrait** : à la demande d'un ayant droit sur une image ou une police, retirez le fichier du dépôt et publiez une nouvelle version.

## Vérifier l'archive
Extrayez-la dans un dossier neuf, lancez `LANCER.bat`, puis `TESTER_INSTALLATION.bat` : le rapport est écrit dans `USERDATA/RAPPORT_INSTALLATION.txt`.

## Voir aussi
- [Règles du dépôt et tests](regles-et-tests.md)
