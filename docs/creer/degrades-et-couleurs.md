---
titre: Dégradés et couleurs nommées : les offrir et les encadrer
parcours: creer
niveau: avancé
prerequis: avoir lu « Comprendre un pack »
mots_cles: dégradé, couleur, favori, palette, droits, modifiable, pack
version_logiciel: 20261206-0331
---
# Dégradés et couleurs nommées : les offrir et les encadrer

**Objectif** : proposer des dégradés et des couleurs avec un nom dans le menu de chaque couleur, et décider ce que l'utilisateur peut en faire.

## Écrire les entrées
Un fichier JSON par entrée, dans le dossier `degrades/` ou `couleurs/` du pack.

Un dégradé (`degrades/or_vif.json`) :
```json
{"nom": "Or vif", "ordre": 1,
 "stops": [{"pos": 0.0, "couleur": "#f6d365"}, {"pos": 1.0, "couleur": "#7a5200"}],
 "modifiable": true}
```
Une couleur (`couleurs/sang.json`) :
```json
{"nom": "Rouge sang", "ordre": 2, "couleur": "#8a0303"}
```
- `stops` : au moins deux repères ; `pos` va de 0 (haut de la forme ou des lettres) à 1 (bas). Les positions sont relatives : elles suivent la taille de la carte.
- `ordre` règle la place dans le menu ; sans lui, l'ordre est alphabétique.
- `groupe` (facultatif, un texte) range le dégradé sous une rubrique ; `tags` (facultatif, une liste de mots) sert à la recherche : `"tags": ["chaud", "métal"]`. Vingt étiquettes de quarante caractères au plus, accents et majuscules ignorés. L'utilisateur peut y ajouter les siennes, même sur vos dégradés, sans les modifier. Une valeur du mauvais type est signalée par le contrôleur et ignorée.
- Deux de vos dégradés ne devraient pas porter le même nom : l'utilisateur qui enregistre sous un nom déjà pris par un de vos dégradés ne peut pas le remplacer, on lui propose le nom suivi de « (perso) ».
- Le nom du fichier sans `.json` est l'identifiant (ou la clé `id`). Ne le changez pas dans une mise à jour : les cartes de l'utilisateur s'y réfèrent.
- Un fichier mal écrit est signalé par le contrôleur de pack et ignoré, sans empêcher le pack de se charger : dégradé sans au moins deux repères, `pos` hors de 0 à 1, couleur illisible, JSON cassé. Un `id` qui contient `/`, `\\` ou `..` est remplacé par le nom du fichier.

## Encadrer ce que fait l'utilisateur
Dans `pack.json`, la clé `palettes` :
```json
"palettes": {"degrades": {"ajouter": false}, "couleurs": {"ajouter": true}}
```
- `ajouter` (vrai par défaut) autorise l'utilisateur à créer ses propres dégradés ou couleurs, y compris par duplication. À `false`, il n'a que les vôtres : « Nouveau dégradé… » est grisé, un clic droit sur une couleur récente l'explique, et le dégradé modifié depuis une carte ne vaut que pour cette carte. Ce qu'il possède déjà reste utilisable, renommable et supprimable.
- `"modifiable": false` dans un dégradé du pack le verrouille : il reste utilisable, mais on ne peut pas s'en servir comme point de départ d'une modification (Modifier ce dégradé… est grisé, avec la raison).
- Une entrée du pack n'est jamais écrasée : modifier un de vos dégradés en fait une copie à l'utilisateur, dont le nom se termine par « (perso) ».

## Ce que voit l'utilisateur
Le menu de chaque pastille de couleur s'ouvre sur une liste de dégradés avec un champ de recherche : on tape quelques lettres (le nom, le groupe ou une étiquette, sans tenir compte des accents ni des majuscules) et la liste se réduit ; les flèches et Entrée suffisent. Sans recherche, elle range les dégradés sous **Favoris** et **Récents** (ceux que l'utilisateur marque ou vient d'employer), puis par `groupe` ; un dégradé sans `groupe` va sous **Dégradés du pack**, **Mes dégradés** ou **Dégradés de ce fichier** selon son origine. Un clic droit permet de marquer un favori et d'ajouter ses propres étiquettes, même sur vos dégradés. Suivent les **Couleurs du pack**, les **Favoris** (ses couleurs nommées) et les **Récentes**. La fenêtre *Fichier › Avancé › Dégradés et couleurs…* les liste aussi, avec les mêmes origines : nouveau, modifier, dupliquer, renommer, supprimer, chaque refus étant expliqué sous la liste.

## Écrire des dégradés dans un tableur
Pour préparer beaucoup de dégradés, écrivez-les dans un tableur et enregistrez en CSV (séparateur « ; ») : `NOM_DU_DEGRADE;VALEUR1;POSITION_DU_SLIDER_VALEUR_1;VALEUR2;POSITION_DU_SLIDER_VALEUR_2`. L'utilisateur les importe (onglet Dégradés de la fenêtre ; 5000 lignes et 2 Mo au plus) ; pour les livrer dans le pack, créez un fichier `degrades/<id>.json` par ligne.

## Cartes, fichiers et conflits
- Une carte garde les repères de son dégradé (elle s'affiche sans le pack) ; si le dégradé vient des siens, elle garde aussi un lien. Modifier ce dégradé depuis une carte propose *Pour toutes les cartes*, *Seulement cette carte* ou *Créer un nouveau dégradé*.
- Un fichier emporte les dégradés qu'il utilise. À l'ouverture, si le fichier porte une autre version d'un dégradé de l'utilisateur, une boîte demande laquelle garder (la sienne, celle du fichier, ou les deux). Un dégradé du pack passe toujours avant : il n'y a pas de conflit avec lui.

## Voir aussi
- [pack.json](../reference/pack-json.md)
- [Collections](collections.md)
- [Changer l'apparence](../utiliser/changer-apparence.md)
