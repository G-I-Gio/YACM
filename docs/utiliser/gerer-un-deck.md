---
titre: Gérer un deck
parcours: utiliser
niveau: débutant
prerequis: un projet ouvert
mots_cles: deck, galerie, ordre, renommer, corbeille
version_logiciel: 20261128-1834
---
# Gérer un deck

**Objectif** : organiser les cartes d'un deck et gérer vos projets.

## Projets
- **Nouveau deck…** crée un projet vide. Il n'apparaît dans la bibliothèque qu'une fois enregistré.
- **Ouvrir le deck exemple** l'ouvre en session temporaire : rien n'est enregistré tant que vous ne l'importez pas.
- *Fichier › Bibliothèque de projets…* liste vos decks (recherche, tri par nom, date de modification ou nombre de cartes) et permet d'**Ouvrir**, **Renommer…**, **Dupliquer**, **Exporter .yacmdeck…** et **Supprimer…**. Un deck supprimé passe par la **Corbeille…**.
- Le bouton **···** à côté du sélecteur de deck propose **Renommer ce deck…**, **Fermer le deck**, **Ouvrir le dossier du deck** et **Langue des cartes**.

## Les cartes
Clic droit sur une carte de la galerie :
- **Ouvrir**, **Renommer…** (le nom visible change ; le fichier et la place dans le deck ne changent pas), **Dupliquer**, **Supprimer…**.
- **Déplacer vers le début (−1)** / **Déplacer vers la fin (+1)** pour changer l'ordre.
- **Exporter…**
- **Importer une carte / un deck…** (aussi dans *Fichier › Importer une carte / un deck dans ce deck…*, et clic droit dans la zone vide de la galerie) : choisissez un ou plusieurs fichiers `.yacmcard` ou `.yacmdeck`. Leurs cartes sont ajoutées à la suite du deck, avec un nouveau nom de fichier si besoin ; rien n'est remplacé. Les images, polices et dégradés du fichier qui manquent au pack rejoignent le deck, sans jamais remplacer l'un des vôtres : une image du même nom mais différente est copiée sous un autre nom (les cartes importées la suivent), une police ou un dégradé du même nom laisse le vôtre ; un message le dit. Un fichier fait pour un autre pack, ou abîmé, est refusé sans bloquer les autres, et l'ajout s'annule en une fois depuis l'historique. Les cartes d'un `.yacmdeck` perdent leur appartenance à une série.

Supprimer une carte la retire aussi de l'ordre du deck et de ses quantités d'impression : elle n'apparaît plus dans un `.yacmdeck` exporté. Annuler la suppression (historique du deck) la remet à sa place, avec sa quantité d'impression.

Vous pouvez aussi glisser une carte dans la galerie pour la déplacer. La zone **Rechercher…** filtre les cartes.

## Voir aussi
- [Partager un deck ou un type](partager.md)
- [Réutiliser un style et générer des séries](styles-et-series.md)
