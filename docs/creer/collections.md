---
titre: Collections : des listes de choix partagées
parcours: creer
niveau: avancé
prerequis: avoir lu « Comprendre un pack »
mots_cles: collection, liste, choix, images, énergies, pack, personnalisation
version_logiciel: 20261203-2123
---
# Collections : des listes de choix partagées

**Objectif** : écrire une liste une seule fois (énergies, classes, raretés…), l'utiliser dans plusieurs éléments et laisser l'utilisateur l'enrichir sans toucher au pack.

## L'idée
Une **collection** est une liste d'entrées nommée. Chaque entrée a une `valeur` (son identifiant, que la carte garde), un `libelle` (le nom affiché), et au choix une `image` et un `texte`. Les éléments « Liste d'images » et « Liste de textes » la lisent au lieu d'avoir chacun leur copie de la liste. Comme la carte ne garde que la `valeur`, modifier l'image d'une entrée met à jour toutes les cartes qui l'utilisent.

## Écrire une collection (créateur de pack)
Un fichier `collections/<id>.json` dans le pack :
```json
{
  "nom": "Énergies",
  "description": "Les énergies du jeu.",
  "autre": "Autre…",
  "droits": {"ajouter": true, "modifier": true, "masquer": true, "supprimer": true},
  "entrees": [
    {"valeur": "feu", "libelle": "Feu", "image": "ENERGIES/feu.png"},
    {"valeur": "eau", "libelle": "Eau", "image": "ENERGIES/eau.png", "texte": "EAU"}
  ]
}
```
- `valeur` : unique et stable. Ne la renommez pas dans une mise à jour : les cartes qui l'utilisent la perdraient.
- `texte` : ce qu'affiche une liste de textes (le `libelle` si absent).
- `autre` : nom d'un choix « Autre… » ajouté en fin de liste (l'élément demande alors un texte ou une image). Absent ou vide : pas de choix « Autre ».
- `droits` : ce que l'utilisateur peut faire. Tout est permis si la clé est absente. `modifier` couvre le nom, l'image, le texte et l'ordre des entrées du pack.

Un élément s'y réfère par `"options": "$collections.energies"` dans le `type.json`. Plusieurs éléments, de plusieurs types, peuvent lire la même collection.

## Utiliser une collection dans l'éditeur de type
**Ajouter un élément** propose deux recettes : « Liste d'images d'une collection » et « Liste de textes d'une collection ». Le réglage ⚙ de l'élément indique d'où vient la liste et ouvre la fenêtre de la collection : les choix ne se modifient pas dans l'élément, mais dans la collection.

Pour qu'une seule valeur pilote une image et un texte, reliez l'entrée `choix` de l'image à la sortie `valeur` de la liste de textes.

## Ce que fait l'utilisateur
À côté d'une liste fournie par une collection, le bouton **…** ouvre la fenêtre de la collection : ajouter une entrée (nom, image, texte), la modifier, la dupliquer, la monter ou la descendre, la **masquer**, la supprimer, ou **restaurer** une entrée du pack. Une entrée qu'on vient d'ajouter est choisie sur la carte.
- Les ajouts et les changements sont écrits dans le dossier de l'utilisateur (`USERDATA/DONNEES/<pack>/collections/<id>.json`, images dans `images/COLLECTIONS/`). Le pack n'est jamais modifié : une mise à jour du pack garde vos entrées.
- **Masquer** une entrée la retire des listes de choix, mais les cartes qui l'utilisent la gardent. **Supprimer** ne vaut que pour vos propres entrées, et il est refusé si une carte du projet l'utilise.
- Une entrée retirée du pack par une mise à jour disparaît ; les cartes qui l'utilisaient affichent alors la première entrée.

## Partage
Un type qui lit une collection reste lié au pack qui la fournit : il ne s'importe pas dans un pack qui n'a pas cette collection. Les entrées ajoutées par l'utilisateur ne voyagent pas encore avec un deck : sur une autre installation, une carte qui choisit une entrée inconnue affiche la première.
