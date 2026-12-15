---
titre: Types, styles et éléments livrés
parcours: reference
niveau: avancé
prerequis: avoir lu « Écrire un pack »
mots_cles: type, style, nœud, JSON, graphe, pile, série
version_logiciel: 20261128-2018
---
# Types, styles et éléments livrés

## Un type de carte
```json
{"id": "carte_jeu", "nom": "Carte à jouer", "champ_titre": "rang.texte",
 "graphe": {
   "fond":  {"noeud": "fond"},
   "rang":  {"noeud": "texte_ajuste", "nom": "Rang", "etat": "oui",
             "entrees": {"zone": [20, 20, 110, 110], "taille_max": 100, "texte": "A"}}},
 "pile": ["fond", "rang"]}
```
- **`graphe`** : des instances d'éléments (`noeud`), dessinées du fond vers le dessus. **`pile`** liste leur ordre : écrivez-la toujours.
- **Valeur d'une entrée** : lien déclaré par le type > valeur de la carte > valeur de l'instance > défaut du nœud.
- **Lien** : `{"lien": ["instance", "sortie"]}` reprend la sortie d'une instance déclarée plus haut.
- **`etat`** : `oui` (toujours), `non` (jamais), `option` (case à cocher).
- **`ui`** : `section`, `ordre` et `champs` (widgets : `ligne`, `multiligne`, `riche`, `nombre`, `decimal`, `pourcentage`, `choix`, `case`, `peinture`, `contour`, `police`, `taille_auto`, `format`, `perso`).
- **`expose`** : où l'entrée apparaît : `contenu`, `style`, `calque` ; une chaîne vide la cache.
- **`menu`** : range les variantes dans le sous-menu d'un autre type. **`herite`** : reprend un autre type et n'en déclare que les différences. **`format`** : format propre au type.

## Un style
```json
{"id": "classique", "nom": "Classique", "groupe": "Cartes", "ordre": 1, "type": "carte_jeu", "variante": true,
 "valeurs": {"fond.fond": {"type": "couleur", "couleur": "#fbf8f0"}}}
```
`valeurs` fixe des entrées par adresse `instance.entrée`. `objets` fournit des objets libres copiés dans chaque nouvelle carte. `etend` reprend un autre style ; `abstrait: true` en fait un simple parent.

## Éléments livrés
`fond` · `image_fixe` (entrée `pleine_carte` : image étirée sur toute la carte) · `image_choix` (même entrée `pleine_carte` ; image prise dans une liste ; une option `libre: true`, nommée « Autre… » par défaut, laisse l'utilisateur choisir sa propre image, lue dans l'entrée `perso`) · `symboles` (rangée de symboles choisis dans une collection ; entrées `alignement`, `espacement`, `maximum`) · `conteneur_blocs` (blocs répétables d'une carte : entrée `modeles` = {nom du modèle: {nom, lignes: [{champs: [{id, type: texte · texte_riche · symboles · separateur, collection, carte, defaut, souple, aligne, gras, taille, couleur, libelle}]}]}}, `contexte` = valeurs de la carte lisibles par les blocs (`@carte.<nom>`), `mode`, `espacement`, `taille_max`, `taille_min`, `police` et `peinture` (police et couleur de l'ensemble, dans l'onglet Style) ; un champ de texte ou de texte riche peut avoir sa propre `police`, `couleur` (« #rrggbb ») et `taille` (relative, de 0,5 à 3) ; la valeur de la carte est la liste des blocs `{id, modele, actif, valeurs}`) · `image_plein_cadre` · `texte_ajuste` (texte sur une zone, taille automatique) · `texte_courbe` (texte riche sur un arc de cercle : entrées `centre_x`, `centre_y`, `rayon`, `orientation` en degrés, 0 = en haut et sens horaire, `ouverture`, `espacement`, `cote` = `exterieur` ou `centre`, `taille_max`, `taille_min` ; sorties partageables `texte`, `rayon`, `ouverture`…) · `flux_texte` (paragraphes qui contournent les images) · `objets_libres` (images et encarts ajoutés par l'utilisateur) · `degrade_rect` · `pastille` · `champ` · `compter` · `choisir` · `texte_choix` (liste déroulante ; une option `libre: true` laisse l'utilisateur écrire son propre texte, entrée `libre`) · `table_valeur` · `rangee_valeurs`.

Les entrées de chacun sont décrites dans `yacm_engine/noeuds/<id>/noeud.json`. Un pack peut ajouter ses propres éléments dans `noeuds/<id>/` (`noeud.json` et `rendu.py`) ; son code Python n'est exécuté qu'après autorisation.

## Voir aussi
- [Référence de pack.json](pack-json.md)
- [Écrire un pack pas à pas](../creer/ecrire-un-pack.md)
