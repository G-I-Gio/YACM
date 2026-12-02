# WQ Card Maker V3.6 — Warhammer Quest 1995 (usage personnel)

Éditeur de cartes : aperçu fidèle en direct, PNG final (768 × 1152, ou 1536 × 2304 en 2×) et projet `.wqcard`
que l'application sait rouvrir.

## Lancer
- **Windows** : double-clic sur `LANCER.bat` (utilise `python\` s'il existe, sinon le Python du système).
  `LANCER_DEBUG.bat` fait la même chose avec une console pour voir les erreurs.
- **Ailleurs** : `pip install -r requirements.txt` puis `python APP.py`.
- **Sans fenêtre** : `python APP.py --render USERDATA/PROJETS/mon_deck/ma_carte.wqcard sortie.png [--x2]`

### Préparer le Python embarqué (une fois)
1. Télécharger « Windows embeddable package (64-bit) » sur python.org, le dézipper dans `python\`.
2. Dans `python\python3XX._pth` : décommenter `import site` et ajouter la ligne `Lib\site-packages`.
3. Mettre `get-pip.py` dans `python\`, puis `python\python.exe get-pip.py`
4. `python\python.exe -m pip install -r requirements.txt` (PySide6-Essentials, ~100 Mo).

## DATA et USERDATA
- `DATA/` = ce qui est livré avec l'outil (polices, fonds, styles, dégradés, classes, mentions).
- `USERDATA/` = **tout ce que vous créez** : cartes, exports, images, styles, dégradés, mentions, polices.
  Un fichier de même nom dans `USERDATA` remplace celui de `DATA`. Pour sauvegarder votre travail, copiez `USERDATA`.

| Dossier | Contenu |
|---|---|
| `POLICES/` | `.ttf` / `.otf` chargées au démarrage |
| `FONDS/` | fonds et `bordures.png` (bandeaux noirs) |
| `MEDAILLONS/` | pièce d'or, fond de la restriction de classe |
| `ILLUSTRATIONS/` | bibliothèque d'images (sous-dossiers = catégories) |
| `TYPES/` | un type de carte = la liste des **modules** qui le composent (voir `MODULES.md`) |
| `MODULES/` | les briques (fond, titre, flux de texte, monstres…) : un dossier par module (`module.json` + scripts facultatifs) |
| `REGLES/` | tables de règles (jets pour toucher) |
| `STYLES/` | apparences : fond, bandeaux, dégradés, polices, tailles, placement, textes du haut/bas par défaut |
| `DEGRADES/` | dégradés (VERT, BLEU, ROUGE, ARGENT, VIOLET + les vôtres) |
| `CLASSES/` | classes de personnage : nom, initiale, ordre (alimente les pastilles B · E · N · S et les mentions) |
| `MENTIONS/` | un JSON par catégorie de mentions du pied de page (Utilisation, Défausse, Classe de personnage…) |
| `EXEMPLES/` (DATA) | decks exemples livrés (copiés dans PROJETS à l'ouverture) |
| `PROJETS/` `EXPORTS/` | (USERDATA) un dossier par deck (cartes `.wqcard` + `deck.json`) et PNG exportés |

## Utilisation
Trois onglets à droite :
- **Contenu** : textes (haut, titre, ambiance, règles), pastille d'or, **restriction de classe** (interrupteur + pastilles
  B · E · N · S, affichage initiales / noms / texte libre), texte du bas avec **mentions prédéfinies** par catégorie
  (« Enregistrer cette mention… » pour ajouter les vôtres).
- **Style** : fond (image de la bibliothèque ou couleur unie), bandeaux, couleur/dégradé de chaque texte, **police de chaque
  texte** (celles du dossier d'abord, polices système signalées), taille automatique ou imposée pour chaque texte
  (Ambiance et Règles indépendantes). Boutons **Appliquer un style…**, **Réappliquer**, **Enregistrer comme style…**.
- **Calques** : liste des éléments, ajout d'images et d'**encarts de texte**, propriétés de l'élément sélectionné
  (X, Y, L, H, rotation, ⟲ 90° / ⟳ 90°, verrou, « remettre à la position du style »).

### Souris et clavier
Cliquer = sélectionner · glisser = déplacer · poignées = taille · poignée ronde = rotation (crans de 15°) · molette = taille ·
flèches = 1 px (Maj = 10 px) · Suppr = supprimer · double-clic = éditer. Les éléments de structure (haut, titre, texte,
pastille, restriction, bas) sont **verrouillés par défaut** ; déverrouillez-les dans l'onglet Calques pour les déplacer.
Glissez une image depuis l'Explorateur ou collez-la (**Ctrl+V**) : elle rejoint la bibliothèque (`USERDATA/ILLUSTRATIONS`).

`Ctrl+Z` / `Ctrl+Y` annuler / rétablir · `Ctrl+O` ouvrir un fichier `.wqcard` · `Ctrl+S` enregistrer · `Ctrl+Maj+S` enregistrer sous… · `Ctrl+E` exporter · `Ctrl+N` nouvelle carte ·
`Ctrl+D` dupliquer · `F5` recharger les ressources.

### Les styles
Un style est une **copie** : appliquer un style recopie fond, couleurs, polices, tailles et placement dans la carte, que vous
pouvez ensuite modifier sans toucher au style. À l'application, chaque catégorie est cochable ; un avertissement
« Des éléments diffèrent du style d'origine » (détail au survol) apparaît si vous avez modifié la carte, et vous choisissez de
**conserver vos éléments modifiés** (recommandé) ou de **tout réinitialiser**. Textes, illustrations et objets libres ne sont
jamais modifiés. Créer un style : réglez une carte, puis « Enregistrer comme style… » (→ `USERDATA/STYLES`).

### Dégradés
Menu de chaque bouton de couleur : dégradés fournis et à vous, couleur unie, « Nouveau dégradé… » / « Modifier ce dégradé… »
(repères déplaçables, inversion, aperçu sur du texte). Enregistré dans `USERDATA/DEGRADES`.

### Bibliothèque d'images
S'ouvre pour choisir une image (ajout d'objet, fond…). Dossiers = catégories, recherche, curseur de taille des miniatures,
damier pour les transparences, import / collage / glisser-déposer, clic droit : utiliser / renommer / supprimer (vos fichiers
seulement). Les miniatures sont mises en cache dans `USERDATA/.cache`.

## Decks et planche
L'application s'ouvre sur un **espace de travail vide** (ou sur le dernier deck utilisé). « Nouveau deck… » en crée un ; « Ouvrir le deck exemple » (menu `⋯` ou bouton de l'espace vide) en copie un depuis `DATA/EXEMPLES/` vers `USERDATA/PROJETS/` : vous pouvez le modifier sans toucher à l'original. Enregistrer une carte sans deck ouvert propose d'en créer un.

**Un projet = un deck** : un dossier `USERDATA/PROJETS/<deck>/` avec ses cartes et `deck.json` (ordre, réglages de planche).
- Le panneau de gauche est le deck ouvert ; le menu en haut change de deck, `⋯` crée ou renomme. **Glissez les cartes pour
  changer leur ordre** : c'est l'ordre dans la planche (numéros affichés). Pour plusieurs exemplaires, « Dupliquer » (clic droit).
- **Exporter…** (Ctrl+E) : une seule fenêtre avec des cases — *carte courante en PNG*, *PNG individuels du deck*
  (numérotés dans l'ordre, dans un sous-dossier `cartes/`), *planche du deck*. Échelle 1× ou 2× pour les PNG.
  Planche : lignes × colonnes (7 × 10 par défaut), fond, case « Réduire automatiquement pour TTS » (8064 px maximum par
  côté ; avertissement « Hors dimensions TTS » au-delà de 7 × 10), nom (défaut `DECK_AAAAMMJJ-HHMMSS`). Chaque carte est
  dessinée directement à sa place, sans réduction après coup. Les valeurs à saisir dans TTS sont rappelées.
- **Destination** : par défaut `USERDATA/EXPORTS/<deck>/AAAAMMJJ-HHMMSS/` (un nouveau dossier à chaque export, rien n'est
  écrasé). « Parcourir… » pour choisir un dossier : les fichiers y sont alors écrits directement (confirmation avant
  d'écraser). Vos choix sont mémorisés par deck.

## Langues
Les textes de l'interface sont dans `DATA/LANG/<code>.json` (`fr.json` par défaut, `en.json` traduit en anglais) ; `USERDATA/LANG/` complète ou remplace.
La clé est le texte français d'origine ; une traduction vide laisse le français. Choix de la langue : bouton « Langue »
(effet au prochain lancement) ; les boîtes standard de Qt (OK, Annuler…) suivent aussi la langue.
- Ajouter une langue : `python app/tools/i18n_scan.py de` crée `DATA/LANG/de.json` avec tous les textes à traduire.
- `python app/tools/i18n_scan.py en --check` liste les traductions manquantes ou inutiles.
- Les noms des styles, dégradés, classes et catégories de mentions se traduisent dans le même fichier (ou par un champ
  `"noms": {"en": "…"}` dans leur JSON). Les textes de vos cartes (y compris la restriction de classe générée) ne sont jamais traduits.

## Éléments d'un modèle (`elements`)

Chaque type de carte (`DATA/TYPES/*.json`) déclare les éléments qu'il possède, avec trois états :

- `oui` : l'élément est toujours présent (sa case à cocher est masquée) ;
- `option` : l'élément est présent si on coche sa case (pastille d'or, restriction de classe, bandeaux, dégradé inférieur, pièce d'or) ;
- `non` : l'élément n'existe pas pour ce modèle : il n'est ni dessiné, ni listé dans les calques, et ses champs (contenu, couleurs, polices, tailles) disparaissent de l'interface. Les données déjà saisies sont conservées.

Éléments des cartes standard : `haut`, `titre`, `lore`, `regles`, `pastille`, `restriction`, `bas`, `bordures`.
Éléments des fiches de monstre : `titre`, `regles`, `stats`, `or`, `degrade_bas`, `niveau`.

Un style (`DATA/STYLES/*.json`) peut avoir son propre bloc `"elements": {…}` qui surcharge celui du type, tant que le style d'origine de la carte existe. Les éléments non cités gardent leur valeur par défaut. Exemple : `"elements": {"restriction": "non"}`.

## Événements

Type `Événement` (style *Événement — donjon*) : bandeau noir avec médaillons « E » fixes, titre en dégradé or, texte du corps (gras, droit), illustration en objet libre avec contour, et pied de page en or (« ÉVÈNEMENT 11 - Livre Jeu de Rôle », modifiable). Deck exemple : *Deck exemple — Événements*.

## Bestiaire Niveau X

Même fiche que « Fiche de monstre », mais la pastille « M » en haut à droite est remplacée par une pastille de **niveau** (1 à 10, champ « Niveau de la carte » dans l'onglet Contenu). Styles : *Bestiaire — parchemin* et *Bestiaire — dégradé inférieur* (type `DATA/TYPES/fiche_bestiaire.json`, couleur de l'anneau par niveau : liste `couleurs_anneau` modifiable dans ce même JSON).

## Fiches de monstre
« Nouvelle carte » propose les styles **Fiche de monstre — parchemin** et **— dégradé inférieur**. La carte (768 × 1152) a un
bandeau d'en-tête avec le titre, un tableau de stats, un bandeau « pour toucher » et un panneau de règles.
- **1 ou 2 monstres** (bouton « Ajouter un second monstre ») : un seul monstre = mise en page mono, deux = mise en page multi
  (noms au-dessus des colonnes et une ligne « pour toucher » par monstre ; les noms trop longs sont tronqués avec « … »).
- **Stats** : 10 lignes fixes (Points de vie, Mouvement, Combat, Tir, Force, Endurance, Initiative, Attaques, Armure, Dommages),
  valeurs libres (`5+`, `Spécial`, `-`, `1D6`…). Les libellés dessinés sur la carte restent en français quelle que soit la
  langue de l'interface.
- **Jets pour toucher** : calculés d'après le Combat du monstre avec le tableau `DATA/REGLES/jets_pour_toucher.json`
  (copiez-le dans `USERDATA/REGLES/` pour le modifier). Décochez « automatiques » pour corriger les 10 cases à la main.
- **Pièce d'or** : optionnelle pour chaque monstre ; le texte des règles l'évite.
- **Règles** : texte riche (gras, italique, **souligné** — bouton S ou Ctrl+U, disponible aussi pour les cartes standard).
- **Style** : case « Dégradé d'arrière-plan inférieur » (dégradé au choix, « Ciel » par défaut) ; sinon le panneau garde la
  texture du fond (parchemin par défaut, au choix dans la bibliothèque comme pour les trésors). Couleurs, polices et tailles du
  titre, du tableau et des règles se règlent dans l'onglet Style.
- Deck exemple : « Ouvrir le deck exemple » → « Deck exemple — Monstres » (les 4 variantes du template).

## Cartes V1
Les cartes V1 s'ouvrent et sont converties automatiquement (illustration → objet image, info → restriction). Copiez vos
anciens `.wqcard` dans le dossier d'un deck (`USERDATA/PROJETS/...`). Un ancien `USERDATA/CARTES` devient le deck « Mes cartes ».

## Extraire les ressources d'un fichier GIMP
`python app/tools/xcf_extract.py MON_TEMPLATE.xcf dossier_sortie` exporte chaque calque en PNG.

## Limites connues
- Dos de cartes et impression PDF : pas encore. Types Événement / Sorts et bestiaire : à venir (il faudra des exemples).
- Le gras-italique est synthétisé (Garamond n'en a pas) : rendu identique partout.
- « VAUT … OR » utilise Arial Black si elle est installée, sinon Arial gras étiré.
- Renommer ou supprimer une image de la bibliothèque ne met pas à jour les cartes qui l'utilisent.


## Modules (V3.0)
Les cartes sont assemblées à partir de **modules** (dossiers `MODULES/<id>/`). Ajouter un élément ou un type de carte =
ajouter des fichiers JSON (et au besoin un petit script Python), sans toucher au code de l'application. Un module ou un type
placé dans `USERDATA/` remplace celui de `DATA/` de même identifiant. Guide complet : **`MODULES.md`**.
Les anciens fichiers `.wqcard` (V2.x) s'ouvrent sans conversion.

### Type « Pouvoir » (V3.1)
Parchemin, bandeau de type (Soins / Attaque / Défense / Spécial) et pastille de niveau 1 à 12 choisis dans l'onglet Contenu ; titre entre les deux lignes et texte libre dessous. Fait uniquement de modules (`image_choix`, `texte_fit`, `flux`) : voir `DATA/TYPES/carte_pouvoir.json`.

### Changer le type d'une carte (V3.2)
« Appliquer un style… » liste désormais **tous** les styles : choisir un style d'un autre type (trésor → événement, monstre, pouvoir…) transforme la carte. Les textes de même nom et les objets libres sont conservés ; les cases (fond, couleurs, polices…) et « Conserver mes éléments modifiés / Tout réinitialiser » s'appliquent comme d'habitude ; Avec « Tout réinitialiser » (changement de type ou non), les textes et données sont aussi remis à ceux du style (vos objets libres restent) ; Ctrl+Z annule.

### Pièces de donjon (V3.3)
Type « Pièce de donjon » avec trois styles : **Pièce d'objectif** (rouge), **Salle de donjon** (bleu), **Couloir** (vert) — changer de style change le bandeau du bas, son étiquette et la couleur du titre. Les illustrations de pièces (fontaine de lumière, cellule, escalier…) sont dans la bibliothèque, dossier `pieces`, à ajouter comme objets. Modèle redimensionné de 1024×1536 à 768×1152.
