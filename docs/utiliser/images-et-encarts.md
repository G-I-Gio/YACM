---
titre: Placer des images et des encarts de texte
parcours: utiliser
niveau: débutant
prerequis: une carte ouverte
mots_cles: calques, image, encart, verrou, rotation
version_logiciel: 20261128-1834
---
# Placer des images et des encarts de texte

![L'onglet Calques](../images/onglet_calques.png)

**Objectif** : ajouter une image ou un texte libre sur la carte et le positionner.

## La liste des calques
L'onglet **Calques** liste les éléments de la carte, du dessus vers le dessous. Le cadenas indique un élément verrouillé. Cliquez un élément dans la liste ou sur la carte pour le sélectionner. **Clic droit** sur un de vos objets libres : **Renommer…** (le nom choisi n'est plus remplacé par le début du texte). Deux objets de même nom sont numérotés automatiquement (*Encart de texte 2*).

## Ajouter
- **+ Image…** : une image de la bibliothèque d'images (son bouton **Importer…** va chercher un fichier ; vous pouvez aussi coller une image du presse-papiers ou en glisser une dans la fenêtre).
- **+ Encart de texte** : un texte libre, sur lequel vous pouvez double-cliquer pour l'éditer.
- **Dupliquer** et **Supprimer** agissent sur l'élément sélectionné ; **▲ ▼** changent son ordre de dessin, d'un cran à la fois. Un élément verrouillé ne se déplace pas lui-même, mais il n'empêche pas les autres de passer devant ou derrière lui.

## Positionner
Section **Élément sélectionné** : **X**, **Y**, **L** (largeur), **H** (hauteur), **Rotation** et rotations de 90°. **Verrouillé** empêche tout déplacement par erreur.

## Sélectionner plusieurs éléments
**Maj + clic** sur l'aperçu, ou **Ctrl + clic** dans la liste des calques, ajoute un élément à la sélection (le même geste le retire) ; les éléments ajoutés ont un cadre bleu numéroté sur l'aperçu et un ◆ dans la liste. Un clic simple revient à un seul élément. Avec plusieurs éléments, les boutons d'alignement agissent sur tous : choisissez dans « Aligner sur » la carte, un autre élément ou **La sélection** (les éléments s'alignent entre eux). Les boutons **Répartir en largeur** et **Répartir en hauteur** (trois éléments au moins, aucun verrouillé) donnent le même vide entre les éléments : le premier et le dernier ne bougent pas. Les éléments verrouillés ne bougent pas, et les éléments liés ne suivent pas pendant ces opérations.

### Aligner
Sous les coordonnées, six boutons alignent l'élément sélectionné (**Gauche**, **Centre**, **Droite**, **Haut**, **Milieu**, **Bas** ; l'info-bulle donne le détail). Le bouton **Aligner** de la barre au-dessus de l'aperçu ouvre les mêmes actions. Le menu **Aligner sur** choisit la référence : **La carte** (la zone de dessin du type) ou un autre élément de la liste. Pour un élément tourné, c'est le rectangle qui l'englobe qui est aligné ; sa taille et son angle ne changent pas. Chaque clic est une étape de l'historique (**Ctrl+Z** l'annule). Les boutons sont grisés pour un élément verrouillé ou sans position.

À la souris : glisser = déplacer ; poignées = taille ; poignée ronde = rotation (cran de 15°) ; molette = taille ; flèches = 1 px (Maj : 10 px) ; Suppr = supprimer.

## Grille, repères et aimantation
Une barre au-dessus de l'aperçu règle des aides à l'édition. Elles n'apparaissent jamais dans l'export ni dans les cartes enregistrées, et vos réglages sont mémorisés pour votre compte.
- **Grille** : affiche une grille. **Aimanter** : les éléments se calent sur ses lignes quand on les déplace ou qu'on tire une poignée (les deux cases sont indépendantes : on peut aimanter sans afficher la grille). Les grilles très serrées n'affichent qu'une ligne sur n.
- **Pas** : la distance entre deux lignes, en **mm** ou en **px** ; passer d'une unité à l'autre garde la même grille. L'info-bulle de l'unité donne l'équivalence sur le format de la carte.
- **Repères** (actifs par défaut) : un élément qu'on déplace se cale sur les bords et le milieu de la carte et sur ceux des autres éléments, avec un trait rose pendant le geste.
- **Zone de sécurité** : affiche un cadre en retrait (en mm) des bords de la carte, et s'y aimante.
- Ces aimantations agissent à moins de 6 pixels d'écran d'un repère. Maintenez **Alt** pendant le geste pour les suspendre. Avec **Aimanter**, **Maj + flèche** déplace d'un pas de grille (au lieu de 10 px).
- Les éléments tournés se calent par leur rectangle englobant ; la rotation n'est jamais aimantée ; les éléments qui gardent leurs proportions (images) se calent au déplacement, pas au redimensionnement.

## Éléments liés
Des éléments **liés** se déplacent ensemble : si vous en bougez un, les autres gardent leur position relative. Dans l'onglet **Calques**, la section « Éléments liés » de l'élément sélectionné propose **Aucune**, une liaison existante ou **Nouvelle liaison**.
- Une liaison compte au moins deux éléments (une liaison restée seule disparaît). Les membres portent 🔗 dans la liste des calques, et un cadre vert en pointillés les entoure quand l'un d'eux est sélectionné.
- Le glissement, les flèches, les champs X / Y et les boutons d'alignement déplacent toute la liaison. **Ctrl + glisser** (ou **Détacher**, qui retire définitivement l'élément de la liaison) déplace un élément seul. Redimensionner n'agit que sur l'élément.
- **Rotation synchronisée** (désactivée par défaut) : faire tourner un élément fait tourner toute la liaison autour de son centre.
- Verrou commun : verrouiller un élément verrouille toute la liaison.
- Nommer et gérer : « Nouvelle liaison… » demande un nom. La liste des liaisons s'ouvre avec un champ de recherche (comme le choix de police). **Gérer les liaisons…**, en bas de la liste, ouvre la bibliothèque des liaisons de la carte : nom (modifiable), identifiant, éléments liés, avec « Ajouter à la liaison » et « Retirer de la liaison ».
- Les objets libres se lient sur n'importe quelle carte ; les éléments d'un type se lient dans l'éditeur de type (la liaison vaut alors pour toutes les cartes du type). Dupliquer un objet ne copie pas sa liaison.

## Voir aussi
- [Annuler et revenir en arrière](annuler-historique.md)
