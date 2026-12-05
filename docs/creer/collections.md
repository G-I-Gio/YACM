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
**Ajouter un élément** propose trois recettes : « Liste d'images d'une collection », « Liste de textes d'une collection » et « Rangée de symboles d'une collection » (plusieurs symboles côte à côte, par exemple le coût d'une attaque : l'utilisateur ajoute, change ou retire chaque symbole). Le réglage ⚙ de l'élément indique d'où vient la liste et ouvre la fenêtre de la collection : les choix ne se modifient pas dans l'élément, mais dans la collection.

Le choix « Autre » se règle aussi dans le ⚙ de chaque élément : par défaut celui de la collection, mais on peut le retirer ou le renommer pour cet élément seulement (la collection ne change pas ; le jeton devient `$collections.<id>#sans_autre` ou `#autre=<nom>`).

Pour qu'une seule valeur pilote une image et un texte, reliez l'entrée `choix` de l'image à la sortie `valeur` de la liste de textes.

## Ce que fait l'utilisateur
À côté d'une liste fournie par une collection, le bouton **…** ouvre la fenêtre de la collection : ajouter une entrée (nom, image, texte), la modifier, la dupliquer, la monter ou la descendre, la **masquer**, la supprimer, ou **restaurer** une entrée du pack. Une entrée qu'on vient d'ajouter est choisie sur la carte.
- Les ajouts et les changements sont écrits dans le dossier de l'utilisateur (`USERDATA/DONNEES/<pack>/collections_utilisateur/<id>.json`, images dans `images/COLLECTIONS/`). Le pack n'est jamais modifié : une mise à jour du pack garde vos entrées.
- **Masquer** une entrée la retire des listes de choix, mais les cartes qui l'utilisent la gardent. **Supprimer** ne vaut que pour vos propres entrées, et il est refusé si une carte du projet l'utilise.
- Une entrée retirée du pack par une mise à jour disparaît ; les cartes qui l'utilisaient affichent alors la première entrée.

## Qui peut modifier quoi : les droits
Le pack décide, collection par collection (clé `droits`). La fenêtre de la collection l'écrit en clair (« Vous pouvez : … Interdit par le pack : … »), et un bouton grisé dit pourquoi dans son infobulle.

| Droit | Permet à l'utilisateur de… |
|---|---|
| `ajouter` | ajouter une entrée, dupliquer, importer des entrées |
| `modifier` | changer le nom, l'image, le texte et l'ordre des entrées du pack |
| `masquer` | masquer / afficher une entrée |
| `supprimer` | supprimer ses propres entrées (celles du pack se masquent) |

Si le pack n'autorise rien, la collection est en lecture seule et le bouton **…** n'apparaît plus sur la carte. Les droits valent aussi pour un fichier écrit à la main.

Dans l'éditeur de type, le réglage ⚙ de l'élément a la case **Autoriser l'utilisateur à gérer la collection depuis la carte**. Décochée, la carte n'a pas de bouton **…** (la collection reste modifiable ailleurs, selon ses droits).

## La fenêtre « Collections »
*Fichier › Avancé › Collections…* liste toutes les collections du pack : nombre d'entrées, droits de l'utilisateur, éléments qui la lisent, entrées ajoutées par vous et entrées venues du fichier ouvert. De là, « Mes entrées… » ouvre la fenêtre des entrées de l'utilisateur et « Tout importer du fichier » reprend d'un coup celles du deck.

Pour un pack **installé par vous** (importé), la même fenêtre sert à l'auteur du pack : « Nouvelle collection… », « Réglages… » (nom, description, choix « Autre » par défaut, droits de l'utilisateur), « Entrées du pack… » (ajouter, modifier, dupliquer, ordonner, supprimer les entrées du pack lui-même, sans droits à respecter) et « Supprimer la collection… » (refusée tant qu'un élément la lit). Ces changements s'écrivent dans le pack installé : réinstaller le pack les remplace. Un pack livré avec YACM reste en lecture seule.

## Partage
- Avec un deck ou une carte : l'enregistrement emporte les entrées de la collection qu'utilisent les cartes (nom, texte, image). Elles sont figées dans le fichier : « (du fichier) » dans la fenêtre, en lecture seule. **Importer dans ma collection** (ou **Tout importer du fichier**) en fait vos propres entrées, sous la même `valeur` : les cartes ne changent pas et les entrées restent chez vous quand le fichier est fermé. Dupliquer en fait une copie sous une nouvelle valeur. Si votre propre entrée porte déjà la même `valeur`, la vôtre prime. Pour figer tout le pack, enregistrez-le « embarqué ».
- Entre utilisateurs : **Exporter…** écrit vos ajouts, vos modifications et leurs images dans un fichier `.yacmlib` ; **Importer…** les reprend sur une autre installation du même pack. Rien n'est remplacé : une entrée déjà présente est ignorée, et les droits du pack s'appliquent.
- Un type qui lit une collection reste lié au pack qui la fournit : il ne s'importe pas dans un pack qui n'a pas cette collection.
