# Écrire un pack pour un autre jeu

Un **pack** décrit un jeu : le format de ses cartes, leurs types, leurs styles, leurs images et polices. Le moteur et l'application ne contiennent rien d'un jeu précis. Ce guide suit le **pack de preuve** `tests/packs_preuve/cartes_classiques/` (52 cartes à jouer, 750×1050, aucun nœud propre) : copiez-le pour démarrer.

## 1. Le dossier

```
PACKS/<id>/
  pack.json         identité, format, réglages (section 2)
  types/*.json      un graphe de nœuds par type de carte (section 3)
  styles/*.json     des apparences prêtes à l'emploi (section 4)
  images/           images du pack (chemins relatifs à ce dossier : « coeur_grand.png »)
  polices/          polices du pack (.ttf / .otf)
  noeuds/<id>/      nœuds propres au pack, facultatif (section 6)
  tables/*.json     données du jeu lues par vos nœuds, facultatif
  degrades/ mentions/   dégradés et textes rapides, facultatifs (un ajout de l'utilisateur ou d'un fichier ne remplace jamais un dégradé du pack)
  LANG/<langue>.json    traductions, facultatif : `textes` (noms et libellés du pack, montrés dans l'interface) et `cartes` (textes imprimés sur les cartes, section 8)
  extensions/<id>/  outils Python (importeur…), facultatif ; l'utilisateur doit les autoriser
```
Les fichiers du dossier `USERDATA/PACKS/<id>/` (même arborescence) passent avant ceux du pack : c'est l'espace de l'utilisateur.

## 2. `pack.json`

```json
{"id": "cartes_classiques", "nom": "Jeu de 52 cartes", "version": "0.1.0", "api": 1,
 "format": [750, 1050],
 "defauts": {"police": "DejaVu Serif"},
 "generateurs": {"rang": {"nom": "Rangs", "type": "liste", "valeurs": ["A", "2", "…", "K"]}},
 "export": {"profil_defaut": "impression", "profils": [{"id": "impression", "nom": "Impression 3×3", "grille": [3, 3], "fond": "#ffffff"}]}}
```
- **`format`** : [largeur, hauteur] en pixels. **Obligatoire** : sans lui, le pack est signalé en erreur. Un type peut avoir son propre `format`.
- **`defauts`** : `police` (repli : Arial) ; `deux_lignes_auto`, `gain_deux_lignes` (titres et texte du bas sur deux lignes) ; `suit_taille_max`, `suit_rapport` (taille max d'un texte = % de celle d'un autre, par ex. le pied de page suit le texte principal) ; `tabulation` (largeur d'une tabulation du texte des règles / ambiances, en cadratins ; 2 par défaut) ; `compter_jambages` (vrai par défaut) ; `mise_en_page` : seuils en pixels `milieu_min`, `ligne_min`, `colonne_min`, `gain_cote` (par défaut proportionnels à la largeur de la carte). Les nœuds y accèdent par le jeton `"$defauts.police"`.
- **`generateurs`** : suites de valeurs pour les séries (`liste`, `entiers`, `des`, `libre`).
- **`export`** : profils d'export de planche (taille maximale en pixels, lignes, colonnes, grille et fond conseillés). Deux profils sont fournis : « Libre » et « Tabletop Simulator ».
- **Marge** : la carte garde son format ; le dessin est rendu réduit (même échelle sur les deux axes) et centré dans un cadre. Réglage `{"px": 10, "couleur": "auto"}` (`couleur` : `auto` = moyenne des bords haut et bas du dessin, comme le fond perdu de l'export, ou `#rrggbb`). Il se déclare à quatre niveaux, chacun ne remplaçant que les clés qu'il donne : `defauts.marge` du `pack.json`, `marge` d'un type, `marge` d'un style, puis la carte (section « Marge » de l'onglet Style, ou un style perso enregistré depuis la carte). `{"px": 0}` retire la marge d'un type ou d'un style. Les coordonnées des zones restent celles du dessin.
- **`export.impression`** : réglages d'impression, tous facultatifs : `taille_mm` (carte coupée, ex. `[60, 90]`), `fond_perdu_mm` (ex. `5`), `dpi` (ex. `300`), `bord_blanc_mm` (bord ajouté autour du visuel, jamais pris dessus ; 0 = aucun ; un nombre = bord automatique, qui garde les proportions du visuel et s'épaissit sur l'axe où il reste de la place ; `[gauche, haut, droite, bas]` = bord manuel, le visuel est alors étiré dans le cadre restant), `visuel_rayon_mm` (angles du visuel arrondis avant le bord, 0 = droits), `coins` (`simple` ou `arrondi`) et `rayon_coin_mm` (ex. `3.5`) ; `reperes_mode` (`tirets` par défaut, `croix`, `coins`) et `reperes_faces` (`verso` par défaut, `recto`, `les_deux`) pour les repères de coupe, que l'utilisateur peut changer dans le dialogue. Le fond perdu est une couleur unie calculée depuis les bords haut et bas de la carte rendue (module `yacm_engine/impression.py`).
- **`export.nommage`** : nom des PNG exportés, facultatif. Une clé commune (`pos_nom_id` par défaut, `pos_nom`, `nom_id`, `nom`) ou un modèle libre écrit avec `{pos}` (rang dans le deck), `{nom}` (nom de la carte) et `{id}` (identifiant de la carte) ; il doit employer `{nom}` ou `{id}`. Module `yacm_engine/nommage.py`.
- **`bibliotheques`** : `{"fonds": "FONDS"}` : dossier d'images proposé par le bouton « fond » du nœud `fond`. `renommages_types` : anciens identifiants de types.

## 3. Un type de carte

Un type est un **graphe** : des instances de nœuds, dessinées du fond vers le dessus. **Écrivez toujours `pile`** (liste des identifiants d'instances, du fond vers le dessus) : sans elle, l'ordre est celui d'écriture du fichier, et un type qui hérite d'un autre y ajoute ses instances **à la fin**, après les objets « dessus ». Le pack Warhammer Quest écrit une `pile` sur tous ses types (`tests/test_pile_explicite.py`). Un type qui hérite et ajoute des instances réécrit sa `pile` complète. Cas voulu : sur les dos « valeur » et « trésor », le texte est dessiné après les objets « dessus » (décision du 26/11 : on garde).

```json
{"id": "carte_jeu", "nom": "Carte à jouer", "champ_titre": "rang.texte",
 "graphe": {
   "fond":    {"noeud": "fond"},
   "couleur": {"noeud": "image_choix", "nom": "Couleur",
               "entrees": {"options": [{"valeur": "coeur", "libelle": "Cœur", "image": "coeur_grand.png", "pos": [195, 345]}, …], "defaut": "coeur"}},
   "teinte":  {"noeud": "choisir", "entrees": {"cle": {"lien": ["couleur", "valeur"]},
                                              "cas": {"coeur": {"type": "couleur", "couleur": "#c4161c"}, …}}},
   "rang":    {"noeud": "texte_ajuste", "nom": "Rang", "etat": "oui",
               "entrees": {"zone": [20, 20, 110, 110], "taille_max": 100, "taille_min": 30, "texte": "A",
                           "peinture": {"lien": ["teinte", "valeur"]}}},
   "rang_bas": {"noeud": "texte_ajuste", "expose": {"texte": ""},
               "entrees": {"zone": [620, 920, 110, 110], "texte": {"lien": ["rang", "texte"]}, "peinture": {"lien": ["teinte", "valeur"]}}},
   "objets":  {"noeud": "objets_libres", "entrees": {"dessus": true}}},
 "serie": {…}}
```
- **Valeur d'une entrée** : lien déclaré par le type > valeur de la carte > valeur de l'instance > défaut du nœud.
- **Lien** `{"lien": ["instance", "sortie"]}` : reprend la sortie d'une instance déclarée plus haut (`texte` de `texte_ajuste`, `valeur` d'`image_choix` et de `choisir`, `n` de `compter`).
- **`etat`** d'une instance : `oui` (toujours), `non` (jamais), `option` (case à cocher dans l'interface).
- **`ui`** : `{section, ordre, champs: {entrée: {widget, libelle, indice}}}`. Widgets : `ligne`, `multiligne`, `riche`, `nombre`, `decimal` (nombre à une décimale), `pourcentage`, `choix`, `case`, `peinture`, `contour`, `police`, `taille_auto`, `format`, `perso` (un nœud du pack fournit le sien).
- **`expose`** : où apparaît l'entrée : `contenu` (onglet Contenu), `style` (onglet Style), `calque` (déplaçable à la souris) ; une chaîne vide la cache.
- **`valeurs_style`** : entrées de contenu qu'un style peut aussi fixer.
- **`champ_titre`** : adresse du champ qui nomme la carte ; facultatif.
- **`menu`** : range les variantes du type dans le sous-menu « Nouvelle carte » d'un autre type (ex. `"menu": "bestiaire"`).
- **`herite`** : un type reprend et complète un autre type : la fille ne déclare que ses différences, instance par instance et clé par clé (récursif). Une instance à `null` est retirée ; une clé à `null` dans une instance retire la clé héritée. Un type qui ajoute ou retire des instances réécrit sa `pile`. Exemples : `evenement` et `piece` (pack Warhammer Quest) héritent de `standard`. **`format`** : format propre au type.

### Nœuds fournis
`fond`, `image_fixe`, `image_choix`, `image_plein_cadre`, `texte_ajuste` (texte sur une zone, taille automatique), `flux_texte` (paragraphes en blocs qui contournent les images ; le caractère tabulation décale le texte : en début de paragraphe il met tout le paragraphe en retrait, au milieu d'une ligne il saute au taquet suivant ; largeur = entrée `tabulation`, en cadratins), `objets_libres` (images et encarts ajoutés par l'utilisateur), `degrade_rect`, `compter`, `choisir`, `texte_choix` (texte pris dans une liste déroulante ou écrit librement, avec `{n}`, `{n+1}`, `{n-1}` calculés depuis un nombre lié). Leurs entrées sont décrites dans `yacm_engine/noeuds/<id>/noeud.json`.

### Séries
Une série fabrique plusieurs cartes à partir d'une carte modèle :
```json
"serie": {"nom": "Cartes", "nom_carte": "{rang} {couleur}", "fichier": "{rang}_{couleur}{suffixe}",
  "variables": [{"id": "rang", "adresse": "rang.texte", "generateur": "rang", "exemple": "A-K ou 2;J"},
                {"id": "couleur", "adresse": "couleur.choix", "generateur": "couleur"}],
  "lignes": [{"nom": "Tout le jeu", "valeurs": {"rang": "A-K", "couleur": "coeur-trefle"}}]}
```
Les modèles de noms acceptent les variables, `{suffixe}`, `{style}` et `{style_id}`. Saisie : `A-K` (plage), `2;J` (liste), `A-5;K` (mélange).

## 4. Un style
```json
{"id": "classique", "nom": "Classique", "groupe": "Cartes", "ordre": 1, "type": "carte_jeu", "variante": true,
 "valeurs": {"fond.fond": {"type": "couleur", "couleur": "#fbf8f0"}}}
```
`valeurs` fixe des entrées par adresse `instance.entrée`. `objets` (facultatif) fournit des objets libres copiés dans chaque nouvelle carte créée depuis ce style (image avec `fichier`, `x`, `y` du centre, `echelle`, `rot`, `verrou`… comme dans un fichier de carte). `variante: true` en fait un point de départ proposé pour une nouvelle carte ; un style sans `type` vaut pour tout le pack.

**Ne répétez pas ce qui est commun : `etend`.** Un style peut en étendre un autre (`"etend": "tresor_commun"`) : il reprend ses `valeurs` et ses `etats`, et ne liste que ce qui le distingue ; il reprend aussi `type`, `groupe`, `types`, `variante_de` et `portee` s'il ne les donne pas (pas `nom`, `ordre`, `description` ni `variante`). Un style `"abstrait": true` ne sert que de parent : il n'est jamais proposé. Les chaînes sont permises (`dos_sort_attaque` → `dos_sort_commun` → `dos_simple_commun`). Un `null` dans un style fils est une valeur (il ne retire rien). Le pack Warhammer Quest range ainsi les valeurs communes de chaque type dans `<type>_commun.json` (608 valeurs → 370). Un fichier `.yacmcard` / `.yacmdeck` qui embarque un style emporte ses parents.

### Créer un type à partir d'un autre (sans écrire de JSON)
*Fichier › Avancé › Types personnels…* copie un type du pack (ou l'un des vôtres) avec toutes ses variantes, ou avec une seule (le nouveau type ne contient alors que celle-là). La copie est **totale et indépendante** : elle ne suit plus l'original. Elle est rangée dans un dossier autonome `USERDATA/DONNEES/<pack>/types_perso/<nom>_<code>/` (`type.json`, `styles/`, `images/`, `polices/` : images et polices utilisées y sont copiées), jamais dans le pack, et ne remplace jamais un type du pack (identifiant `<nom>_<code>`, code calculé). *Éditeur de type* (même menu) : modifier le modèle d'un type personnel sur la carte elle-même (textes par défaut, zones, états des blocs, ajout d'éléments depuis la bibliothèque « ＋ », réglages ⚙, suppression, restauration d'une version de sécurité). Le fichier du type porte une fiche `perso` :
```json
"perso": {"origine": {"pack": "mon_pack", "version": "0.3.33", "type": "equipement", "empreinte": "…"},
          "compatible": {"mode": "tous | pack | liste", "packs": ["mon_pack"]}, "cree": "2026-11-24 22:40"}
```
`empreinte` = état de la source au moment de la copie (servira à comparer plus tard). `compatible` est calculé (« tous » si le type n'utilise que des nœuds du moteur et aucune ressource du pack, sinon « pack ») et modifiable à la main. Au chargement, un type personnel qui ne peut pas servir (nœud absent, pack non prévu, fichier illisible) est mis de côté avec ses raisons : ses cartes s'ouvrent avec le type d'origine s'il existe, rien n'est effacé. Images ou polices absentes : simple avertissement. Les types personnels voyagent dans les fichiers de deck comme tout type utilisé.

## 5. Vérifier
- Le **contrôleur** (`yacm_engine.check.check_pack`) signale nœud inconnu, entrée inconnue, lien cassé ou évalué trop tôt, jeton inconnu. Les erreurs de chargement sont dans `Pack.errors` et s'affichent dans l'application.
- `python tests/test_pack_preuve.py` montre le parcours complet sur un pack ; copiez-le pour tester le vôtre (chargement, rendu, série, fenêtre, export).
- `python tests/test_generique.py` vérifie que le moteur et l'application restent sans mot de jeu.

## 6. Un nœud propre au pack
Un dossier `noeuds/<id>/` avec `noeud.json` (entrées typées, `sorties`, `etat`, `dessine`) et `rendu.py` :
```python
from yacm_engine.api import QRectF, draw_fit_text, layout_flow, tr      # API stable de dessin

def rendu(c):
    if not c.visible():
        return
    c.p.drawImage(0, 0, c.image(c.v("image")))            # c.p : QPainter de la carte
    return {"sortie": valeur}                             # sorties liables
```
Le contexte `c` donne : `c.v(entrée)`, `c.p`, `c.W`, `c.H`, `c.image(chemin)`, `c.mask()` (silhouettes des objets qui font contourner le texte), `c.seuils()`, `c.visible()`, `c.rep` (rapport : tailles choisies, avertissements). Un nœud peut avoir une interface (`ui.py`) ; elle n'a pas encore d'API stable (voir l'audit, passe 4).
Le Python d'un pack extérieur n'est exécuté qu'après autorisation de l'utilisateur.

## 7. Ce qui n'existe pas encore
Fond perdu, coins arrondis, traits de coupe ; quantités par carte ; génération depuis un tableur ; supports non rectangulaires ; rotation d'un nœud (rang tête en bas) ; verso. Voir `claude/audit_genericite_2026-11-11.md`.


### Taille qui en suit une autre (nœud `texte_ajuste`)
Entrées `taille_max_suit` (id de l'instance à suivre), `suit_actif` (booléen, repris de `$defauts.suit_taille_max`) et `suit_rapport` (en %). Quand c'est actif, `taille_max` = taille max de l'instance suivie × rapport. Réglable au pack, au type, au style et par carte ; décocher `suit_actif` rend la taille max indépendante. Le retour à la ligne est automatique : n'écrivez pas de `\n` dans les textes prédéfinis.

### Recettes (bibliothèque de l'éditeur de type)
Un pack peut ajouter des recettes à la bibliothèque : un fichier `<pack>/recettes/<id>.json` (même `id` qu'une recette du moteur : celle du pack l'emporte). Format : `{id, famille, nom, description, questions: [{cle, type, libelle, defaut, …}], instances: {"{id}": instance, "{id}_sel": instance}}`. Types de question : `texte`, `lignes` (`sortie: "options_texte"` donne la liste d'options d'un `texte_choix`), `image` (`facultatif`, `generer: "disque"`), `images` (`sortie: "options_image"`). Dans les instances, `{id}` = identifiant de l'élément, `{nom}`, `{ordre}` (place dans l'onglet Contenu), `{clé}` = réponse (une chaîne qui est seulement `{clé}` prend la valeur, quel que soit son type). L'élément créé est copié dans le type : la recette n'est qu'une fabrique. Une instance peut porter `fixe: ["contenu", "style", "calque"]` (champs définitifs sur les cartes, modifiables dans l'éditeur de type), `emplacement: {"actif": "contenu"}` (case d'activation dans l'onglet Contenu au lieu de Style) et `expose: {entrée: "calque"}` pour rendre déplaçable une entrée que son nœud n'expose pas (`image_fixe.pos`, `degrade_rect.rect`). Les recettes du pack peuvent instancier des nœuds du pack (exemple : `PACKS/warhammer_quest/recettes/pastille_or.json`) ; un type qui les utilise reste lié à ce pack. Nœuds génériques utiles : `pastille` (fond + texte), `champ` (valeur sans affichage), `texte_choix` + `texte_ajuste` (liste déroulante), `image_choix`.

### Tables et sélecteurs
Nœud `table_valeur` : `table` = `{colonnes: [noms], lignes: [{cle, valeurs: [une par colonne]}]}`, `cle` (lien vers l'élément qui sert de sélecteur), `colonne` (nom ; vide pour lire toute la ligne) ; sorties `texte`, `valeurs`, `trouve`. La clé est comparée comme texte nettoyé, exactement ; une clé sans ligne n'affiche rien et ajoute un avertissement au rapport de rendu. Nœud `rangee_valeurs` : écrit la liste `valeurs` en rang dans sa `zone` (une case par valeur). Une instance `table_valeur` peut porter `saisie: "liste" | "numerique"` : le champ de Contenu de son sélecteur devient une liste déroulante des clés ou un sélecteur numérique borné par elles (la première table du type décide si plusieurs lisent le même sélecteur). Un élément qui lit une table montre dans Contenu une ligne grisée « calculé d'après … » (widget `info`). `rangee_valeurs` accepte aussi `contour`, `gras`, `italique` (la recette expose gras/italique en Contenu). Recettes : `valeur_table`, `ligne_table`.



## Partager un type personnel

*Avancé › Types personnels…* : « Exporter… » écrit le dossier du type dans un fichier `.yacmtype` (zip : `yacm_type.json` = format, pack, version ; `type/type.json`, `type/styles/`, `type/images/`, `type/polices/`). « Importer un type… » le recrée sous son identifiant d'origine s'il est libre (sinon sous un identifiant neuf : rien n'est jamais remplacé) ; l'archive est vérifiée (chemins, extensions json / images / polices, taille) et un type réservé à un autre pack ou qui utilise un nœud absent est refusé avec ses raisons. Un type qui utilise des nœuds du pack n'est utilisable que sur ce pack.

## 8. Langues
Le français est la langue d'origine : un texte non traduit reste en français. Un fichier `LANG/<code>.json` du pack contient deux sections, `{"textes": {"texte français": "traduction"}, "cartes": {"texte français": "traduction"}}` :
- **`textes`** : les noms, libellés et descriptions que le pack montre dans l'interface (types, styles, dégradés, classes…). Ils suivent la **langue de l'interface**.
- **`cartes`** : les textes **imprimés sur les cartes** (titres fixes comme « OBJETS MAGIQUES », libellés de stats, phrases d'un type, valeurs par défaut de vos nœuds). Ils suivent la **langue des cartes**, suit par défaut la langue de l'interface (entrée « Automatique »), et peut être fixée par deck (menu du deck › « Langue des cartes ») : on peut imprimer un deck en anglais avec une interface française, ou l'inverse. Une langue d'interface que le pack ne fournit pas donne des cartes en français. Un texte n'est remplacé que s'il est égal, en entier, à une clé ; ce que l'utilisateur tape lui-même n'est jamais traduit.
- **Langues fournies** : `pack.json` déclare `"langues": [{"code": "en", "nom": "English", "etat": "complete" | "partielle" | "a_relire"}]`. Sans cette section, les fichiers `LANG` qui ont une section `cartes` comptent. Seules ces langues sont proposées pour les cartes ; une carte dans une langue que le pack ne fournit pas se rend en français avec un avertissement.
- **Images avec lettrage** : si une image porte du texte, fournissez une variante par langue (`x.png` → `x.en.png`) et déclarez-la dans `cartes` (`"FONDS/x.png": "FONDS/x.en.png"`) ; tout chemin d'image du type, des styles ou des défauts de nœud est remplacé comme un texte. Les restrictions de classe lisent `classe.nom.<id>` et `classe.initiale.<id>`.
- **Mesurer** : `python tools/langues.py [code] [--manquants]` donne, par langue, la couverture de l'interface, du pack et des cartes, et liste les traductions orphelines. `tests/test_langues.py` empêche d'ajouter dans le code un texte visible sans `tr()`.
