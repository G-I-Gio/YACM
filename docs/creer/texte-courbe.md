---
titre: Écrire un texte sur un arc de cercle
parcours: creer
niveau: intermédiaire
prerequis: un type personnel en mode édition
mots_cles: texte courbé, arc, cercle, courbe, dos de carte, médaillon, orientation, éditeur de type
version_logiciel: 20261215-2100
---
# Écrire un texte sur un arc de cercle

**Objectif** : faire suivre à un texte riche un arc de cercle (titre en demi-lune, légende de médaillon, inscription de dos de carte), avec une taille qui s'ajuste toute seule.

## Avant de commencer
Ouvrez une carte de type personnel et passez en mode édition (voir [Copier et adapter un type](adapter-un-type.md)).

## Ajouter le texte courbé
1. Cliquez **＋ Ajouter un élément…** et choisissez **Texte courbé (sur un arc de cercle)** dans la famille Texte.
2. Donnez-lui un nom. L'arc proposé est centré sur la carte, au tiers supérieur, d'après le format du type.
3. Saisissez le texte dans l'onglet **Contenu** : c'est le même éditeur que les textes riches (gras, italique, souligné par les balises ou les boutons).
4. Réglez la forme dans l'onglet **Style**, section **Courbure**.

## Déplacer l'arc à la souris
Déverrouillez l'élément dans l'onglet **Calques**, sélectionnez-le sur la carte et glissez-le : c'est le centre du cercle qui se déplace, l'arc garde sa forme. Une poignée ronde marque le **point de rotation** (le centre du cercle) : la glisser déplace le centre en gardant en place le milieu du texte ; le rayon et l'orientation s'adaptent. Si le centre est hors de la carte, la poignée n'est pas atteignable à la souris : réglez Centre X et Centre Y dans l'onglet **Style**. Un réglage lié à un autre élément ne se change pas à la souris. Tant que l'élément est verrouillé, les réglages de forme (centre, rayon, orientation, ouverture, espacement, côté, tailles) sont grisés dans l'onglet Style ; la police, la couleur et le contour restent libres.

## Les réglages
| Réglage | Effet |
|---|---|
| Centre X / Centre Y | Position du centre du cercle, en pixels de la carte. Le centre peut être hors de la carte : seul l'arc visible compte. |
| Rayon | Rayon du cercle, en pixels. Plus il est grand, plus le texte est plat. |
| Orientation | Direction du milieu du texte vue du centre : 0° = en haut, 90° = à droite, 180° = en bas, dans le sens des aiguilles d'une montre. |
| Ouverture maximale | Largeur de l'arc disponible pour le texte, en degrés (1 à 180). |
| Espacement ajouté | Espace ajouté entre les lettres, en pixels. |
| Lettres vers l'extérieur / vers le centre | Côté du cercle vers lequel pointent les lettres. « Vers le centre » à 180° donne une inscription du bas lisible à l'endroit. |

La section **Tailles du texte** donne la taille maximale et la taille minimale : le texte prend la **plus grande taille** comprise entre les deux qui tient dans l'arc (rayon × ouverture). Police, couleur ou dégradé et contour se règlent comme pour les autres textes.

## Une inscription en haut et en bas du dos de carte
Ajoutez deux éléments « Texte courbé ». Sur le second, réglez **Orientation** sur 180°, **Lettres vers le centre**, placez son centre en haut de la carte, puis liez ses entrées à celles du premier (texte, rayon, ouverture, tailles, police, couleur) dans les réglages du type. Un seul texte alimente alors les deux arcs. Dans les onglets, une entrée liée est **grisée**, avec l'origine du lien en info-bulle : on la modifie sur l'élément d'origine.

## Limites
- Une seule ligne : le texte reste sur un seul arc (les retours à la ligne deviennent des espaces).
- Les lettres sont posées une à une : pas de ligatures ni d'écriture de droite à gauche.
- Si le texte est trop long même à la taille minimale, il est dessiné à la taille minimale et un avertissement « ne tient pas dans son arc » est signalé, comme pour les autres textes. Au-delà de 1000 lettres, il n'est pas dessiné.
