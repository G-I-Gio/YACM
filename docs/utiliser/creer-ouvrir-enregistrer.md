---
titre: Créer, ouvrir et enregistrer une carte
parcours: utiliser
niveau: débutant
prerequis: YACM lancé
mots_cles: enregistrer, ouvrir, temporaire, fichier
version_logiciel: 20261128-1834
---
# Créer, ouvrir et enregistrer une carte

**Objectif** : savoir où va une carte quand vous l'enregistrez.

## Le principe : rien n'est écrit sans geste de votre part
Un fichier que vous ouvrez vit dans une **session temporaire** (dossier `USERDATA/TEMP`). Il n'entre dans vos projets que si vous l'importez ou l'enregistrez.

## Créer
**Nouvelle carte** crée une carte dans le deck ouvert ; la flèche voisine choisit le type et la variante. **Dupliquer la carte** (Ctrl+D, ou en bas de cette même flèche) en ajoute une copie.

## Ouvrir
- *Fichier › Bibliothèque de projets…* (Ctrl+Maj+O) : vos projets.
- *Fichier › Ouvrir une carte ou un deck depuis un fichier…* (Ctrl+O) : un fichier `.yacmcard` ou `.yacmdeck`, en session temporaire.
- *Fichier › Récents* : les derniers ouverts.
- *Fichier › Importer une carte / un deck dans ce deck…* (ou clic droit dans la galerie) : ajoute à la suite du deck ouvert les cartes d'un ou plusieurs fichiers `.yacmcard`, ou celles d'un `.yacmdeck`, sans les ouvrir ni rien remplacer (voir [Gérer un deck](gerer-un-deck.md)).

## Enregistrer
- *Fichier › Enregistrer la carte* (Ctrl+S) range la carte en cours dans le deck. Une carte neuve y entre même sans modification. Dans un deck temporaire, la question « importer ou rester temporaire » n'est posée qu'une fois.
- *Fichier › Enregistrer le projet* enregistre tout le deck. Dans un deck temporaire, c'est « Importer le projet dans mes projets ».
- *Fichier › Enregistrer sous…* (Ctrl+Maj+S) écrit la carte seule (`.yacmcard`) ou tout le projet (`.yacmdeck`) dans un fichier à part, sans toucher au projet.

## Fermer
*Fichier › Fermer le projet / fichier en cours* (Ctrl+W) revient à l'accueil. Si le fichier temporaire est modifié, YACM demande de l'importer ou de l'abandonner.

## Si ça ne marche pas
- « Enregistrement impossible » : le dossier de destination n'est pas accessible en écriture ; choisissez un autre dossier.
- La carte a disparu après un arrêt brutal : voir [Annuler et revenir en arrière](annuler-historique.md) (sauvegarde de secours).

## Voir aussi
- [Gérer un deck](gerer-un-deck.md)
