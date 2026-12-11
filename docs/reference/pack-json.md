---
titre: Référence de pack.json
parcours: reference
niveau: avancé
prerequis: avoir lu « Écrire un pack »
mots_cles: pack.json, format, defauts, export, marge, impression
version_logiciel: 20261128-2018
---
# Référence de `pack.json`

```json
{"id": "cartes_classiques", "nom": "Jeu de 52 cartes", "version": "0.1.0", "api": 1,
 "format": [750, 1050],
 "defauts": {"police": "DejaVu Serif"},
 "generateurs": {"rang": {"nom": "Rangs", "type": "liste", "valeurs": ["A", "2", "…", "K"]}},
 "export": {"profil_defaut": "impression", "profils": [{"id": "impression", "nom": "Impression 3×3", "grille": [3, 3], "fond": "#ffffff"}]}}
```

## Clés
- **`format`** : `[largeur, hauteur]` en pixels. **Obligatoire** : sans lui, le pack est signalé en erreur. Un type peut avoir son propre `format`. Pour une impression avec bord blanc uniforme, donnez au `format` le rapport du visuel imprimé : taille de la carte moins deux fois le bord (60 × 90 mm avec 4 mm de bord : visuel de 52 × 82 mm, soit 780 × 1230 px à 15 px/mm).
- **`historique_format`** : pour un pack qui a changé de `format` : `[{"version": "0.3.40", "avant": [768, 1152]}]` signifie « les fichiers enregistrés avec une version du pack antérieure à 0.3.40 ont été faits pour 768 × 1152 ». À l'ouverture, leurs cartes sont étirées au format actuel (zones, objets libres, encarts de texte) ; le fichier garde son ancienne version tant qu'on ne l'enregistre pas. Le fond est étiré au rendu ; les polices ne changent pas.
- **`defauts`** : `police` (repli : Arial) ; `deux_lignes_auto`, `gain_deux_lignes` (titres et texte du bas sur deux lignes) ; `suit_taille_max`, `suit_rapport` (la taille max d'un texte suit celle d'un autre, en %) ; `tabulation` (largeur en cadratins, 2 par défaut) ; `compter_jambages` ; `mise_en_page` (seuils en pixels). Un nœud lit une valeur par le jeton `"$defauts.police"`.
- **`generateurs`** : suites de valeurs pour les séries (`liste`, `entiers`, `des`, `libre`).
- **`export`** : profils d'export de planche (taille maximale, lignes, colonnes, grille, fond). Deux profils sont fournis par défaut : « Libre » et « Tabletop Simulator ».
- **`export.nommage`** : nom des PNG exportés : `pos_nom_id` (défaut), `pos_nom`, `nom_id`, `nom`, ou un modèle avec `{pos}`, `{nom}`, `{id}` (il doit contenir `{nom}` ou `{id}`).
- **`export.pdf`** : `profil_defaut` (identifiant du profil appliqué à un nouveau deck) et `ajouter` (faux : l'utilisateur ne crée pas ses propres profils). Les profils sont des fichiers JSON dans `profils_pdf/` ; voir [Profils d'impression PDF](../creer/profils-impression.md).
- **`export.impression`** (anciens packs, sans dossier `profils_pdf/`) : réglages d'impression, tous facultatifs : `taille_mm`, `fond_perdu_mm`, `dpi`, `bord_blanc_mm`, `visuel_rayon_mm`, `coins` (`simple` ou `arrondi`), `rayon_coin_mm`, `reperes_mode` (`tirets`, `croix`, `coins`), `reperes_faces` (`verso`, `recto`, `les_deux`). L'utilisateur peut les changer dans le dialogue d'impression.
- Si la section `export` (ou l'une de ses clés) n'a pas la forme attendue, elle est ignorée et les valeurs par défaut s'appliquent ; la vérification du pack le signale. Les nombres doivent être finis (`Infinity` et `NaN` sont refusés).
- **Marge** : `{"px": 10, "couleur": "auto", "rayon": 0}` (`couleur` : `auto` ou `#rrggbb` ; `rayon` : arrondi des coins du dessin en px de la carte, absent ou `0` = coins droits, sans effet quand `px` vaut 0). Elle se déclare à quatre niveaux, chacun ne remplaçant que ses clés : `defauts.marge`, `marge` d'un type, `marge` d'un style, puis la carte. `{"px": 0}` retire la marge.
- **`palettes`** : droits sur les dégradés et les couleurs nommées : `{"degrades": {"ajouter": false}, "couleurs": {"ajouter": true}}`. `ajouter` (vrai par défaut) autorise l'utilisateur à créer ses propres dégradés ou couleurs ; à `false`, il ne peut qu'utiliser ceux du pack (ce qu'il possède déjà reste utilisable et supprimable). Dans un fichier de `degrades/`, `"modifiable": false` interdit d'en faire le point de départ d'une modification.
- **`bibliotheques`** : `{"fonds": "FONDS"}` : dossier d'images proposé pour le fond.
- **`langues`** : `[{"code": "en", "nom": "English", "etat": "complete"}]` ; `etat` : `complete`, `partielle` ou `a_relire` (voir [Ajouter une langue](../creer/ajouter-une-langue.md)).
- **`renommages_types`** : anciens identifiants de types.
- **`extensions_exemptees`** : extensions livrées avec le pack et autorisées d'office, avec leur empreinte (voir [Extensions](../creer/extensions.md)).

## Voir aussi
- [Types, styles et éléments livrés](types-styles-elements.md)
