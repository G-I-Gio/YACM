---
titre: Installer et lancer YACM
parcours: demarrer
niveau: débutant
prerequis: aucun
mots_cles: installation, lancer, langue, USERDATA
version_logiciel: 20261128-1834
---
# Installer et lancer YACM

**Objectif** : ouvrir YACM pour la première fois.

## Lancer
1. Installez Python 3 (testé avec Python 3.13). Sous Windows, cochez « Add python.exe to PATH » dans l'installateur.
2. Installez les dépendances : dans le dossier de YACM, ouvrez un terminal et lancez `pip install -r requirements.txt`.
3. Lancez YACM : sous Windows, double-cliquez sur `LANCER.bat` ; ailleurs, lancez `python APP.py`.

Si votre archive contient un dossier `PYTHON` (Python embarqué, fourni avec certaines distributions), les étapes 1 et 2 sont déjà faites : ne le supprimez pas, `LANCER.bat` l'utilise en priorité.

## Choisir la langue (premier lancement seulement)
Au tout premier lancement, YACM demande la langue. La liste affiche chaque langue sous son propre nom ; celle de votre système est présélectionnée. Une langue dont la traduction n'a pas été relue est marquée « (beta) ». Votre choix est enregistré : la question n'est plus posée. Pour en changer ensuite, voir [Choisir la langue](../utiliser/langue.md).

## Où sont mes fichiers ?
Vos données sont dans le dossier `USERDATA` : projets, exports, styles et types personnels, configuration, journal. Le bouton **Dossiers** de la barre d'outils l'ouvre. Le sous-dossier `USERDATA/TEMP` ne sert qu'aux sessions temporaires et est vidé au démarrage.

## Vérifier l'installation
Lancez `TESTER_INSTALLATION.bat` : il écrit un rapport dans `USERDATA/RAPPORT_INSTALLATION.txt`. Joignez-le si vous demandez de l'aide.

## Si ça ne marche pas
- La fenêtre ne s'ouvre pas : lancez `LANCER_DEBUG.bat`, qui écrit un journal détaillé dans `USERDATA/debug.log` (voir [Dépannage](../utiliser/depannage.md)).
- Une seule instance de YACM peut tourner par dossier `USERDATA`.

## Voir aussi
- [Visite guidée de la fenêtre](visite-guidee.md)
