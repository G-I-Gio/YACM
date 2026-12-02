---
titre: Écrire un pack pas à pas
parcours: creer
niveau: avancé
prerequis: avoir lu « Comprendre un pack »
mots_cles: pack, pack.json, type, style, JSON, vérifier
version_logiciel: 20261128-1843
---
# Écrire un pack pas à pas

**Objectif** : décrire un nouveau jeu de cartes, à partir du pack d'exemple.

## Avant de commencer
Copiez le pack d'exemple `exemples/cartes_classiques/` (52 cartes à jouer, 750 × 1050 px, aucun code Python). Il contient `pack.json`, `types/`, `styles/` et `images/`.

## Étapes
1. **Dossier** : renommez la copie avec l'identifiant de votre jeu et placez-la dans `USERDATA/PACKS/`.
2. **`pack.json`** : changez `id`, `nom`, `version` et `format` (`[largeur, hauteur]` en pixels, **obligatoire**). La clé `defauts` fixe la police par défaut.
3. **Un type** : dans `types/`, un fichier JSON décrit un type : `id`, `nom`, `champ_titre` (le champ qui nomme la carte) et un `graphe` d'éléments. **Écrivez toujours `pile`** : la liste des éléments du fond vers le dessus.
4. **Un style** : dans `styles/`, un fichier JSON avec `id`, `nom`, `type`, `variante: true` et des `valeurs` (adresses `élément.entrée`). Un style marqué `variante` est proposé dans **Nouvelle carte**. Pour ne pas répéter les valeurs communes, un style peut en étendre un autre avec `etend`.
5. **Images et polices** : mettez-les dans `images/` et `polices/` ; les chemins sont relatifs au dossier du pack.
6. **Charger** : lancez YACM, *Fichier › Avancé › Changer de pack…* puis choisissez votre pack.
7. **Vérifier** : les erreurs de chargement s'affichent dans l'application. Pour un contrôle complet, lancez `python tests/test_pack_preuve.py` adapté à votre pack.

## Séries
Un type peut déclarer une `serie` : une carte modèle, des variables (par exemple `rang`, `couleur`), des générateurs de valeurs (liste, entiers, dés, libre) et des lignes de valeurs. Les plages s'écrivent `A-K`, les listes `2;J`, les mélanges `A-5;K`.

## Si ça ne marche pas
- Le pack apparaît en erreur : `format` manquant, élément inconnu, entrée inconnue ou lien cassé. Le message nomme le fichier fautif.
- Vos fichiers dans `USERDATA/PACKS/<id>/` passent avant ceux du pack : vérifiez qu'une ancienne copie ne masque pas votre modification.

## Aller plus loin
Éléments propres au pack, héritage de types, tables, recettes, `pack.json` en détail : voir l'archive [ecrire_un_pack](../archives/ecrire_un_pack.md) en attendant la page de référence.

## Voir aussi
- [Ajouter une langue](ajouter-une-langue.md)
