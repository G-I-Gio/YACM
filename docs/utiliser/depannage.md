---
titre: Dépannage
parcours: utiliser
niveau: débutant
prerequis: aucun
mots_cles: erreur, journal, debug, rapport, où sont mes fichiers, lent
version_logiciel: 20261128-1834
---
# Dépannage

## Où sont mes fichiers ?
Dans `USERDATA` (bouton **Dossiers**) : projets, exports, styles et types personnels, configuration, journal. Les sauvegardes de secours sont dans `USERDATA/RECUPERATION`.

## YACM ne démarre pas ou plante
1. Lancez `LANCER_DEBUG.bat` : il écrit un journal détaillé dans `USERDATA/debug.log`. En ligne de commande : `python APP.py --debug=tout` (niveaux : erreurs, normal, detail, tout, diagnostic).
2. Lancez `TESTER_INSTALLATION.bat` : le rapport est `USERDATA/RAPPORT_INSTALLATION.txt`.
3. Joignez ces deux fichiers à votre demande d'aide.

## YACM est lent
Lancez *Aide › Exporter un diagnostic…* ou le niveau **5** de `LANCER_DEBUG.bat` : tout est expliqué dans [Diagnostiquer un problème](diagnostiquer-un-probleme.md).

## J'ai perdu une carte après un arrêt brutal
Au prochain démarrage, YACM propose de restaurer la carte non enregistrée. Voir [Annuler et revenir en arrière](annuler-historique.md).

## Messages courants
| Message | Cause probable | Que faire |
|---|---|---|
| Enregistrement impossible | Dossier non accessible en écriture | Choisir un autre dossier |
| Export impossible | Dossier de destination absent | Choisir le dossier d'export |
| Ce deck est d'un autre pack que le pack actif | Le deck vient d'un autre jeu | *Fichier › Avancé › Changer de pack…* |
| Extension non autorisée / désactivée | Les extensions sont désactivées par défaut | *Extensions › Gérer les extensions…* |
| Type non reconnu (importeur XCF) | Calques attendus absents | [Importer depuis GIMP](importer-gimp.md) |

## Les cartes ne sont pas dans la langue attendue
Voir [Choisir la langue](langue.md).

## Rendu en ligne de commande
`python APP.py --render carte.yacmcard sortie.png` (ajoutez `--x2` pour une image deux fois plus grande) dessine une carte sans ouvrir la fenêtre.
