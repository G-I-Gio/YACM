---
titre: Ajouter un élément, une table, une liste de choix
parcours: creer
niveau: avancé
prerequis: un type personnel en mode édition
mots_cles: éditeur de type, élément, table, liste, recette
version_logiciel: 20261128-1843
---
# Ajouter un élément, une table, une liste de choix

**Objectif** : enrichir un type personnel depuis l'éditeur de type.

## Avant de commencer
Ouvrez une carte de type personnel et passez en mode édition (voir [Copier et adapter un type](adapter-un-type.md)).

## Ajouter un élément
1. Cliquez **＋ Ajouter un élément…** (bandeau orange).
2. Choisissez dans la bibliothèque : textes, images, rectangle, pastille… L'assistant pose quelques questions (nom, texte par défaut, images) et copie l'élément dans le type. La recette n'est qu'une fabrique : l'élément vous appartient ensuite.
3. Réglez l'élément avec le bouton ⚙ : visible par défaut ou non, **modifiable** ou **définitif** sur les cartes, ordre des champs, listes de choix (ajout, retrait, ordre). Sous le nom de chaque élément, une ligne de résumé rappelle l'essentiel sans ouvrir les réglages : nombre de choix, « Autre » autorisé, taille de la table, ce qui est définitif, optionnel ou absent.

## Réordonner
La liste des éléments se réordonne avec ▲ et ▼ : cela règle l'ordre dans les onglets **Contenu** et **Style**. L'ordre de dessin se règle dans l'onglet **Calques**.

## Une liste de choix
Une liste propose des choix prédéfinis : des textes (« Liste de textes ») ou des images (« Liste d'images »). Les choix se saisissent dans le même éditeur à l'ajout et dans les réglages ⚙ de l'élément : une ligne par choix, avec son nom affiché (et, pour un texte, le texte écrit sur la carte), ▲ et ▼ pour l'ordre, ✕ pour retirer, « ＋ Ajouter un choix… » pour en ajouter (plusieurs images à la fois pour une liste d'images).

Partout où l'on choisit des images (images fixes, listes d'images, cellules de tables, entrées de collection), c'est la **bibliothèque d'images** qui s'ouvre, avec miniatures et recherche ; on y sélectionne plusieurs images à la fois (Ctrl ou Maj), et **Importer…** y ajoute des fichiers de votre disque.

Pour laisser l'utilisateur écrire son propre texte ou choisir sa propre image, cochez « Proposer un choix « Autre » » au moment de l'ajout, ou plus tard dans les réglages ⚙. Cela ajoute un dernier choix, « Autre… » par défaut, que vous pouvez renommer. Quand on le sélectionne sur une carte, un champ de texte ou un bouton « Choisir une image… » apparaît dans l'onglet Contenu. L'image choisie est enregistrée avec la carte et voyage dans un deck.

## Texte fixe ou champ de texte
Un « Texte fixe » est écrit une fois dans l'éditeur de type et reste définitif : il s'affiche sur toutes les cartes et ne peut pas être modifié sur une carte. Un « Champ de texte » se tape au contraire sur chaque carte. Une image fixe est définitive de la même façon.

## Une liste fournie par une collection
Si le pack déclare des **collections**, trois recettes (« Liste d'images d'une collection », « Liste de textes d'une collection » et « Rangée de symboles d'une collection ») créent une liste qui lit la collection : ses choix ne se règlent plus dans l'élément. Voir [Collections](collections.md).

## Des blocs répétables
Deux recettes, **Liste de descriptions (blocs répétables)** et **Liste d'attaques (symboles d'une collection)**, créent une zone où l'utilisateur de la carte **ajoute** (« Ajouter un bloc »), **retire**, **duplique**, **déplace** ou **désactive** des blocs (une description, une attaque…). Chaque bloc suit un modèle déclaré dans le type : des lignes de champs (texte, texte riche, symboles d'une collection, séparateur). Les blocs se placent dans la zone, avec une taille de texte commune, la plus grande pour laquelle tout tient (le rapport de rendu signale un débordement). L'onglet Style règle leur répartition (les uns sous les autres, centrés ou répartis). Cliquer un bloc sur la carte le met en évidence dans l'éditeur. Les symboles viennent d'une collection : on peut y ajouter « Comme sur la carte » (champ `carte`) pour suivre une valeur de la carte, par exemple l'énergie principale. Le nœud est décrit dans [Types, styles et éléments](../reference/types-styles-elements.md).

La recette **Blocs répétables (modèles à définir)** crée un conteneur vide à décrire vous-même. L'engrenage de l'élément ouvre **Modèles de blocs…** : vous y créez un ou plusieurs modèles (par exemple une attaque, un talent, un séparateur), vous leur ajoutez des lignes et des champs (texte sur une ligne, texte riche, symboles d'une collection, séparateur ; seul ou avec d'autres champs, un texte riche passe à la ligne et garde ses boutons Gras, Italique, Souligné), et vous réglez pour chaque champ son libellé, sa place dans la ligne, sa taille, sa couleur (avec le même sélecteur que les autres éléments ; « × » rend la couleur des blocs) et sa police (sans choix, le champ prend la police des blocs, réglée dans l'onglet Style sous « Police des blocs » ; la couleur des blocs se règle au même endroit, sous « Couleur du texte »). Un champ de symboles peut proposer « comme sur la carte » : il suit alors un autre élément (l'énergie de la carte, par exemple), et un nouveau bloc peut commencer par cette valeur. Les réglages du conteneur (espace entre les blocs, tailles de texte) sont dans la même fenêtre. Retirer un modèle ou un champ ne perd rien : les valeurs déjà saisies restent dans les cartes, simplement masquées.

## Une table
Deux éléments lisent une table : **Valeur d'après une table** (un seul résultat) et **Ligne de valeurs d'après une table** (une case par colonne). Ils sont pilotés par un autre élément : saisie libre, liste ou flèches. Une grille s'édite dans la fenêtre de la table ; elle accepte le collage depuis un tableur. Si la clé choisie n'a pas de ligne, l'élément n'affiche rien et le rapport de rendu l'indique.

## Supprimer
Un élément se retire du type (toutes ses variantes) depuis l'éditeur.

## Voir aussi
- [Écrire un pack pas à pas](ecrire-un-pack.md)
