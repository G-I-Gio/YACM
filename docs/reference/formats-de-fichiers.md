---
titre: Formats de fichiers et dossiers
parcours: reference
niveau: avancé
prerequis: aucun
mots_cles: fichier, yacmcard, yacmdeck, yacmtype, USERDATA
version_logiciel: 20261128-2018
---
# Formats de fichiers et dossiers

## Fichiers YACM
| Extension | Contenu |
|---|---|
| `.yacmcard` | Une carte : archive zip, avec ou sans le pack |
| `.yacmdeck` | Un deck : archive zip, avec ou sans le pack (aucun, complet ou minimal) |
| `.yacmtype` | Un type personnel : archive zip (`yacm_type.json` = format, pack, version ; `type/type.json`, `type/styles/`, `type/images/`, `type/polices/`) |

Les formats de la version 3 (`.wqcard`, `.wqdeck`) ne sont plus lus. À l'import d'un `.yacmtype`, l'archive est vérifiée (chemins, extensions, taille) ; un type réservé à un autre pack ou qui utilise un élément absent est refusé avec ses raisons.

## Le dossier USERDATA
| Élément | Rôle |
|---|---|
| `PROJETS/` | Vos decks |
| `CORBEILLE/` | Les decks supprimés |
| `EXPORTS/` | Les exports |
| `TEMP/` | Sessions temporaires (vidé au démarrage) |
| `RECUPERATION/` | Sauvegarde de secours de la carte non enregistrée |
| `PACKS/` | Packs installés par vous ; leurs fichiers passent avant ceux du pack livré |
| `DONNEES/<pack>/` | Vos ajouts à un pack, dont les types personnels (`types_perso/`) |
| `EXTENSIONS/` | Extensions globales |
| `LANG/` | Vos traductions |
| `config.json` | Votre configuration (langue, etc.) |
| `debug.log` | Journal de débogage (avec `LANCER_DEBUG.bat`) |
| `RAPPORT_INSTALLATION.txt` | Rapport du test d'installation |

Le bouton **Dossiers** ouvre ce dossier.

## Voir aussi
- [Partager un deck ou un type](../utiliser/partager.md)
