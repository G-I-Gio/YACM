---
titre: Profils d'impression PDF : les offrir et les encadrer
parcours: creer
niveau: avancé
prerequis: avoir lu « Comprendre un pack »
mots_cles: profil, impression, PDF, papier, fond perdu, repères, calage, pack, droits
version_logiciel: 20261206-0331
---
# Profils d'impression PDF : les offrir et les encadrer

**Objectif** : proposer des réglages d'impression prêts à l'emploi (taille de la carte coupée, fond perdu, papier, repères) et décider ce que l'utilisateur peut en faire.

## Ce qu'est un profil
Un profil est un jeu de réglages d'impression qui a un nom. Il est rangé en quatre sections facultatives, et un profil ne remplace que les sections qu'il contient :
- `carte` : la carte coupée (`taille_mm`, `fond_perdu_mm`, `bord_blanc_mm`, `visuel_arrondi`, `visuel_rayon_mm`, `coins`, `rayon_coin_mm`, `dpi`, `mode_fond`, `couleur`) ;
- `papier` : la feuille (`format`, `page`, `page_mm`, `marge_mm`, `orientation`, `retournement`, `pli`, `ecart_pli_mm`) ;
- `reperes` : les repères de coupe (`reperes`, `reperes_mode`, `reperes_faces`, `reperes_prolonger`) ;
- `calage` : le décalage du verso (`calage`, `calage_mm`). Il dépend de l'imprimante de chacun : ne le mettez pas dans le profil d'un pack, et il n'est jamais emporté dans un fichier partagé.

Les clés sont celles de la fenêtre d'impression. Les dos, les quantités et le dossier d'images ne font pas partie d'un profil : ce sont des choix du deck.

## Écrire un profil
Un fichier JSON par profil, dans le dossier `profils_pdf/` du pack (`profils_pdf/papier.json`) :
```json
{"id": "papier", "nom": "Papier A4", "genre": "pdf", "ordre": 10, "modifiable": false,
 "sections": {
   "carte": {"taille_mm": [60, 90], "fond_perdu_mm": 2, "dpi": 600, "coins": "simple"},
   "papier": {"format": "feuille", "page": "A4", "marge_mm": 5, "orientation": "portrait", "retournement": "long"},
   "reperes": {"reperes": true, "reperes_mode": "tirets", "reperes_faces": "verso"}}}
```
- `ordre` règle la place dans la liste ; sans lui, l'ordre est alphabétique.
- `"modifiable": false` verrouille le profil : on peut s'en servir, pas le modifier sur place (il se duplique).
- Le nom du fichier sans `.json` est l'identifiant (ou la clé `id`). Ne le changez pas dans une mise à jour. Un `id` qui contient `/`, `\\` ou `..` est remplacé par le nom du fichier.
- Un fichier mal écrit (JSON cassé, aucune section utilisable, trop gros) est signalé par le contrôleur de pack et ignoré, sans empêcher le pack de se charger. Une valeur du mauvais type, ou `Infinity` / `NaN`, est ignorée seule : le reste du profil reste valable.

## Choisir le profil par défaut et encadrer l'utilisateur
Dans `pack.json`, la clé `export.pdf` :
```json
"export": {"pdf": {"profil_defaut": "papier", "ajouter": true}}
```
- `profil_defaut` : le profil appliqué à un nouveau deck. S'il n'existe pas, le contrôleur le signale et le premier profil du pack est pris.
- `ajouter` (vrai par défaut) autorise l'utilisateur à créer ses propres profils, y compris par duplication. À `false`, il n'a que les vôtres ; ce qu'il possède déjà reste utilisable et supprimable.
- Un profil du pack n'est jamais écrasé : un profil de l'utilisateur ou d'un fichier qui porte le même identifiant avec un autre contenu apparaît à part, avec « (perso) » ou « (fichier) » après son nom.

## Packs sans profils
Un pack qui n'a pas de dossier `profils_pdf/` garde l'ancienne section `export.impression` de `pack.json` : elle devient un profil nommé « Défaut du pack », limité à la carte et aux repères. Si le pack a des profils, `export.impression` n'est plus lue.

## Échanger un profil
L'utilisateur exporte un profil dans un fichier `.yacmprofil` (JSON : nom, ordre et sections, sans identifiant) et l'importe chez lui avec un nouvel identifiant. Le fichier est lu comme un profil du pack : taille bornée, valeurs invalides ignorées, aucun code. Si `export.pdf.ajouter` est faux, l'import est refusé comme la création.

## Decks partagés
Un deck partagé emporte (dans `impression.profils` de son `deck.json`) les profils d'origine qui sont à l'utilisateur ou à un fichier, sans leur section « calage » ; les profils du pack ne voyagent pas. À la réception ils sont écrits dans `ressources/profils_pdf/` du deck. Un conflit d'identifiant avec un profil du pack donne le choix de garder les deux, jamais de remplacer le profil du pack.

## Voir aussi
- [pack.json](../reference/pack-json.md)
- [Dégradés et couleurs nommées](degrades-et-couleurs.md)
- [Imprimer](../utiliser/imprimer.md)
