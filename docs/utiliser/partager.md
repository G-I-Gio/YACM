---
titre: Partager un deck ou un type de carte
parcours: utiliser
niveau: avancé
prerequis: un deck ou un type personnel
mots_cles: partage, yacmdeck, yacmtype, export, import
version_logiciel: 20261128-1834
---
# Partager un deck ou un type de carte

**Objectif** : donner vos cartes ou vos types à quelqu'un d'autre.

## Partager une carte ou un deck
Les fichiers `.yacmcard` (une carte) et `.yacmdeck` (un deck) sont des archives. Deux façons de les écrire :
- *Fichier › Enregistrer sous…* (Ctrl+Maj+S) : la carte seule ou tout le projet.
- *Fichier › Bibliothèque de projets…* puis **Exporter .yacmdeck…** sur le deck choisi.

À l'écriture, vous choisissez si le **pack** voyage avec le fichier (aucun, complet ou minimal). Celui qui reçoit le fichier l'ouvre avec *Fichier › Ouvrir une carte ou un deck depuis un fichier…* : il reste en session temporaire tant qu'il ne l'importe pas. Pour **ajouter** ces cartes à un deck déjà ouvert, sans ouvrir le fichier, il utilise *Fichier › Importer une carte / un deck dans ce deck…*. Un pack externe qui contient du code Python demande une autorisation avant de s'exécuter.

Quand le fichier contient une autre version du pack que celle installée, le choix de la fenêtre « Pack inclus dans le fichier » décide aussi des images : **Utiliser la version installée** affiche les images du pack installé (une image corrigée dans une mise à jour du pack profite donc aux anciens fichiers) ; **Utiliser le pack du fichier** affiche celles du fichier. Dans les deux cas, les images que le pack installé n'a pas (images personnalisées ajoutées au fichier) restent celles du fichier.

Si le fichier utilise un type personnel venu d'un autre ordinateur, que votre pack installé n'a pas, la même fenêtre propose **Importer le type dans mes types** : le type rejoint vos types personnels (avec son identifiant d'origine) et le fichier s'ouvre avec votre pack installé ; **Utiliser le pack du fichier** l'ouvre sans rien importer.

## Partager un type de carte
*Fichier › Avancé › Types personnels…* : **Exporter…** écrit un type en `.yacmtype` ; **Importer un type…** l'ajoute à vos types. Rien n'est remplacé : l'import ajoute.

## Partager ou retirer un pack
*Fichier › Avancé › Changer de pack…* : **Exporter…** écrit le pack choisi dans une archive `.zip` que **Importer un pack…** sait relire (un pack livré avec YACM peut aussi s'exporter). **Supprimer…** retire un pack que vous avez installé : un pack livré ne se supprime pas, ni le pack ouvert. Vos données du pack (types, styles, collections, images) sont gardées, sauf si vous cochez la case pour les supprimer aussi ; si un pack livré porte le même nom, il reprend sa place.

## Si ça ne marche pas
- « Ce deck est d'un autre pack que le pack actif » : changez de pack (*Fichier › Avancé › Changer de pack…*) pour l'ouvrir.
- Les fichiers `.wqcard` et `.wqdeck` de la version 3 ne sont plus lus.

## Voir aussi
- [Gérer un deck](gerer-un-deck.md)
