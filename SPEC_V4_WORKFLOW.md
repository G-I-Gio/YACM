# Spécification V4 — cartes décrites par un graphe de nœuds (« workflow »)

Statut : **spécification de référence, réalisée** (étapes P0 à P6 livrées ; état au 09/11/2026 en section 14). Version de référence pour les
comparaisons : V3.6 (dossier `ref_v36/`). Les sections 1 à 13 décrivent le modèle tel que décidé ; la section 14 liste ce qui a évolué depuis.

## 1. But et critère de réussite
- L'application ne connaît aucun jeu. Un **pack** (dossier de JSON + ressources) décrit un jeu : formats, types de cartes, champs,
  options, ordre des couches, styles, tables de données. On l'importe comme on importe un workflow ComfyUI.
- **Ce que l'utilisateur voit ne change pas** : mêmes trois onglets (Contenu / Style / Calques), mêmes styles, mêmes cartes.
- **Critère d'acceptation** : les 94 images de non-régression de la V3.6 sont reproduites à l'identique (RVB) à partir du pack
  « Warhammer Quest », et un second jeu est créé uniquement avec des fichiers.

## 2. Vocabulaire
| Terme | Sens |
|---|---|
| **Nœud** (classe) | Brique déclarée dans le catalogue : entrées typées, sorties typées, façon de dessiner |
| **Instance** | Un nœud placé dans le graphe d'un type de carte, avec ses valeurs et ses liens |
| **Graphe** | Les instances d'un type de carte (≈ un workflow) |
| **Pile** | L'ordre des couches dessinées, du fond vers le dessus |
| **Composant** | Un sous-graphe réutilisable, présenté comme un nœud (ex. « titre or ») |
| **Rôle** | Clé commune entre types (« titre », « regles »…) permettant à un style d'être commun à plusieurs types |
| **Pack** | Un jeu : types, styles, tables, composants, ressources |
| **Deck** | Les cartes d'un projet ; il désigne son pack. Il ne contient que des *valeurs* |

## 3. Types de données (« sockets »)
`TEXTE` · `NOMBRE` · `BOOL` · `CHOIX` (une valeur parmi des options) · `COULEUR` · `PEINTURE` (couleur ou dégradé) ·
`POLICE` · `IMAGE` · `RECT` · `POINT` · `LISTE<T>` (répétée, min/max) · `ENREGISTREMENT{…}` · `TABLE` · `COUCHE` (ce qu'on dessine) ·
`OBSTACLES` (silhouette que le texte contourne).
Un lien n'est accepté que entre types compatibles ; sinon message d'erreur précis (« `type.image` (IMAGE) ne peut pas alimenter `t.zone` (RECT) »).

## 4. Déclarer un nœud (catalogue)
Remplace `module.json`. Dossier `noeuds/<id>/noeud.json` (+ `rendu.py` facultatif). Les 16 modules actuels se convertissent presque tels quels.

```json
{ "noeud": "texte_ajuste", "api": 2, "nom": "Texte ajusté", "categorie": "dessin",
  "entrees": {
    "texte":      { "type": "TEXTE",    "defaut": "", "widget": "multiligne" },
    "zone":       { "type": "RECT",     "calque": true },
    "peinture":   { "type": "PEINTURE", "defaut": "#000000", "style": "couleurs" },
    "police":     { "type": "POLICE",   "defaut": "$defauts.police", "style": "polices" },
    "taille":     { "type": "NOMBRE",   "defaut": null, "auto": true, "style": "tailles" },
    "taille_max": { "type": "NOMBRE",   "defaut": 60 },
    "taille_min": { "type": "NOMBRE",   "defaut": 16 }
  },
  "sorties": { "couche": "COUCHE", "taille_calculee": "NOMBRE" },
  "rendu": "interne:texte_ajuste" }
```
- `widget` : `ligne`, `multiligne`, `riche`, `nombre`, `case`, `liste`, `peinture`, `police`, `image`, `rect`… (ou un widget fourni par `ui.py`).
- `style` : catégorie de fusion de style (`fond`, `couleurs`, `polices`, `tailles`, `placement`, `textes`) — reprend les catégories de « Appliquer un style ».
- `calque: true` : l'entrée apparaît dans l'onglet Calques (déplaçable à la souris, verrouillable) ; sa valeur est rangée dans la catégorie `placement`.
- `rendu` : fonction interne de l'application (`interne:…`) ou script du pack (`rendu.py`).

## 5. Instances et graphe d'un type
```json
{ "id": "pouvoir", "nom": "Pouvoir", "format": [768, 1152],
  "champ_titre": "titre.texte",
  "graphe": {
    "fond":    { "noeud": "image_plein_cadre", "entrees": { "fichier": "$images.parchemin_pouvoir" } },
    "type":    { "noeud": "liste_images", "etat": "oui",
                 "ui": { "libelle": "Type de pouvoir", "section": "Pouvoir", "ordre": 5 },
                 "entrees": { "options": [
                   { "valeur": "soins", "libelle": "Soins", "image": "$images.pouvoir_soins" }, "…" ] } },
    "titre":   { "noeud": "texte_ajuste", "role": "titre",
                 "ui": { "libelle": "Titre", "section": "Textes", "ordre": 10, "texte": { "expose": "contenu" } },
                 "entrees": { "zone": [205, 84, 472, 80], "taille_max": 64, "gras": true } },
    "flux":    { "noeud": "flux_texte", "ui": { "section": "Textes", "ordre": 12 },
                 "entrees": { "obstacles": ["objets", "obstacles"] } },
    "objets":  { "noeud": "objets_libres" }
  },
  "pile": ["fond", "objets:dessous", "type.cadre", "titre", "flux", "objets:dessus"] }
```
Règles :
- Une entrée reçoit une **valeur littérale**, un **lien** `["instance", "sortie"]` ou un **jeton** `$images.x`, `$couleurs.x`, `$tables.x`, `$defauts.x`.
- **Exposer** une entrée = la faire apparaître dans l'interface : `"expose": "contenu"` (onglet Contenu) ou `"style"` (onglet Style). Un `widget` de nœud marqué `expose` par défaut (ex. `champ_texte`) n'a pas besoin de l'indiquer.
- `etat` : `oui` / `option` / `non`, exactement comme aujourd'hui. `option` crée une case dans la carte (valeur `<instance>.actif`). Un style peut surcharger (`etats`).
- **Pile par défaut** : instances qui produisent une `COUCHE`, dans l'ordre de déclaration ; `pile` n'est nécessaire que pour imposer un autre ordre.
- **Cas particuliers retirés du cœur** : le masque de contournement est la sortie `obstacles` du nœud `objets_libres` (plus de dictionnaire partagé) ; la taille automatique affichée est la sortie `taille_calculee`.

## 6. Valeurs de la carte et styles
**Carte** :
```json
{ "format": 4, "pack": "warhammer_quest", "type": "pouvoir", "style": "pouvoir_parchemin",
  "valeurs": { "titre.texte": "BOULE DE FEU", "type.choix": "attaque", "niveau.choix": 5,
               "titre.peinture": {"type": "couleur", "couleur": "#000000"}, "titre.zone": [205, 84, 472, 80] },
  "verrous": { "titre": true }, "objets": [ … ] }
```
Chaque valeur a une adresse unique `instance.entrée`. Un style est un **jeu d'adresses** :

```json
{ "id": "pouvoir_parchemin", "types": ["pouvoir"], "etend": "style_commun",
  "valeurs": { "titre.peinture": "#000000" }, "roles": { "regles": { "police": "Garamond" } }, "etats": {} }
```
- `types: "*"` ou plusieurs types = **style commun**. Une adresse absente d'un type est ignorée.
- `roles` : s'applique à toute instance ayant ce rôle, quel que soit le type (c'est ce qui fait marcher aujourd'hui « couleur du titre » entre types, de façon formelle).
- « Appliquer un style », la fusion à trois voies, « conserver mes modifications », « tout réinitialiser » et le changement de type travaillent sur ces adresses : le code actuel (`style_diff`, `convert_card`, catégories en dur) se réduit à une fusion de dictionnaires.

## 7. Pack
Le guide à jour est `docs/ecrire_un_pack.md` (arborescence, `pack.json`, types, styles, séries, nœuds propres, vérification). Résumé :
```
PACKS/<id>/
  pack.json         { id, nom, version, api, format (obligatoire), defauts: { police, mise_en_page, compter_jambages, … },
                      generateurs, export: { profil_defaut, profils }, bibliotheques, renommages_types, extensions_exemptees }
  types/*.json      graphes (section 5)
  styles/*.json     (section 6)
  tables/*.json     classes, jets pour toucher… (données du jeu)
  noeuds/<id>/      nœuds propres au pack (noeud.json + rendu.py facultatif)
  images/ polices/ degrades/ mentions/ LANG/ extensions/
USERDATA/PACKS/<id>/…    même arborescence ; remplace élément par élément (même idée que DATA/USERDATA)
```
Le **format** (taille de carte), la **police par défaut**, les seuils de mise en page et les profils d'export de planche sont au niveau du pack. (Les « composants » et l'inclusion `$inclure` envisagés à la rédaction n'ont pas été réalisés.)

## 8. L'épreuve : la fiche de monstre
Ce qu'il faut ajouter au catalogue pour exprimer les fiches de monstre et le bestiaire sans Python propre au jeu :
| Besoin | Nœud / mécanisme |
|---|---|
| 1 à 2 monstres, chacun avec nom, 10 stats, or | entrée `LISTE<ENREGISTREMENT>` (`min` 1, `max` 2) ; widget généré depuis le schéma |
| Tableau de stats aligné | nœud `tableau` : colonnes, pas, alignement, taille qui se réduit à la largeur |
| Mise en page différente en mode 1 / 2 monstres | nœuds `compter` et `choisir` (sélection d'une variante selon le nombre) |
| Jets pour toucher d'après le Combat | nœud `recherche_table` (table `jets_pour_toucher`, clé = stat Combat) |
| Noms tronqués (« … ») | option `elision` du texte ajusté |
| Pièces d'or par monstre | composant `piece_or` répété dans la liste |
| Restriction de classe (B-E-N-S Uniquement) | entrée `CHOIX` multiple alimentée par la table `classes` + nœud `joindre` (initiales / noms, suffixe) |
| Niveau coloré (bestiaire) | nœud `liste_images` ou `nombre_dans_pastille` avec table de couleurs |
Si un besoin ne se laisse pas exprimer, le nœud correspondant est écrit en Python **dans le pack** (porte de sortie), jamais dans le cœur.

## 9. Migration
- **Cartes V3.x → V4** : un migrateur lit les anciens chemins (`textes.titre`, `apparence.couleurs.titre`, `donnees.type.choix`, `restriction`, `monstres`…) et produit `valeurs`. La table de correspondance est générée à partir des `lie` des manifestes actuels : aucune saisie à la main. L'ancien fichier est conservé (copie `.v3`).
- **Styles** : `apparence.couleurs.<id>` → `roles.<id>.peinture` ; `placement.<id>` → `<id>.zone` ; l'ancien format reste lisible.
- **Decks et cartes** : voir section 13 (`.wqdeck`, `.wqcard`, pack embarqué). Un ancien fichier sans `pack` est rattaché au pack Warhammer Quest.
- **V3.6 reste la référence** pour la comparaison d'images et le retour arrière.

## 10. Étapes (chacune validée par la comparaison d'images)
| Étape | Contenu | Résultat vérifiable |
|---|---|---|
| P0 | Cette spécification, relue et ajustée | accord sur les décisions de la section 11 |
| P1 | Moteur de graphe (évaluation dans l'ordre des dépendances, typage des liens, messages d'erreur) + adaptateur qui lit les `module.json` actuels | types « standard » et « événement » rendus par le graphe, identiques à V3.6 |
| P2 | Interface générée depuis `expose` / `ui` (Contenu, Style, Calques) | mêmes onglets qu'en V3.6 |
| P3 | Cartes et styles en `valeurs` + migrateur ; fusion de style sur adresses | anciens `.wqcard` ouverts, styles appliqués à l'identique |
| P4 | Primitives de la section 8 | fiche de monstre et bestiaire identiques à V3.6 |
| P5 | Pack « Warhammer Quest » complet ; suppression du domaine WQ du cœur (monstres, classes, pièce d'or) ; format et police dans le pack | 94 images identiques ; `core.py` sans mot du jeu |
| P6 | Pack d'essai pour un autre jeu, fait uniquement avec des fichiers | critère d'acceptation de la section 1 |

## 11. Décisions retenues par défaut (à confirmer ou changer)
1. **Pile par défaut** avec liens facultatifs (les liens explicites ne servent qu'aux cas fins).
2. **Python autorisé dans un pack** comme porte de sortie ; objectif : en avoir de moins en moins.
3. **Valeurs de carte à plat** : `valeurs: { "instance.entrée": valeur }`.
4. **Pack = dossier**, découpable avec `$inclure`, et un pack minuscule peut tenir en un seul fichier.
5. **Un seul pack ouvert par fenêtre**, choisi au démarrage dans un sélecteur de packs (section 13) ; un deck ou une carte désigne son pack.
6. **Pas d'éditeur visuel de graphe** au départ : on édite le JSON, validé par un contrôleur strict (`check_pack`).
7. **Pas de boucle ni de cache** dans le graphe : évaluation simple à chaque rendu.

## 12. Risques connus
- Verbosité du JSON à la main → pile par défaut, composants, jetons, héritage (`etend`).
- Messages d'erreur : sans éditeur, la qualité du contrôleur de pack est essentielle.
- Fusion de style par adresses : à tester sur les 14 styles existants (comparer l'effet d'« Appliquer un style » avant / après).
- Largeur du chantier : P1 à P3 sont lourdes ; elles se font sans rien changer pour l'utilisateur, et chacune est livrable seule.

## 13. Sélecteur de packs, types, variantes, résolutions, fichiers (ajout du 18/10)

### 13.1 Sélecteur de packs
- `DATA/PACKS/` = packs livrés ; `USERDATA/PACKS/` = packs tiers (dossier ou zip importé). Même `id` : le pack utilisateur remplace le pack livré.
- Au démarrage, fenêtre listant les packs : nom, description, version, auteur, vignette, nombre de types de cartes, de variantes, de styles. Un pack invalide est grisé avec ses erreurs.
- Actions : « Ouvrir ce pack » (ouvre l'éditeur), « Importer un pack… », derniers decks par pack. Désactivable (« rouvrir directement le dernier pack »).
- Ouvrir un `.wqdeck` / `.wqcard` saute le sélecteur et charge le pack désigné par le fichier (13.5).

### 13.2 Contenu d'un pack
| Niveau | Champs | Obligatoire |
|---|---|---|
| Pack | `nom`, `description`, `version`, `auteur`, `jeu`, `licence`, `apercu`, `api` | `nom`, `version` |
| Type de carte | `nom`, `description` | `nom` |
| Variante d'un type | `nom`, `description`, `apercu` | `nom` |
| Style | `nom`, portée (13.3) | `nom` |

Exemple : type **Trésor** ; variantes **Classique**, **Salle du donjon**, **Salle d'objectif**.

### 13.3 Variantes et styles
- Une **variante** est un style de départ rattaché à un type : elle fixe les valeurs de style, les états des éléments (`oui` / `option` / `non`) et les valeurs par défaut. C'est ce que l'utilisateur choisit pour créer une carte (arbre Type → Variante).
- **Réalisation (P3-B).** Une variante est un style portant `"variante": true` et `"type": "<type>"`. La carte mémorise sa variante (`"variante"`). Changer de variante en cours de route = « Appliquer un style » (mêmes options Conserver / Réinitialiser) ; choisir la variante d'un autre type change le type de la carte.
- **Portées d'un style** (décidées le 18/10) : un pack est un ensemble de types et de variantes de type.
  - style **de pack** (ni `type` ni `variante_de`) : utilisable par toutes les cartes du pack ; il n'agit que sur les adresses que le type de la carte possède, et ne touche pas aux états des éléments s'il n'en déclare pas ;
  - style **de type** (`"type"`) : applicable seulement aux cartes de ce type ;
  - style **de variante** (`"variante_de": "<id de la variante>"`) : applicable seulement aux cartes de cette variante.
  À l'enregistrement d'un style, l'utilisateur choisit la portée.
- **Héritage de types** : un type peut déclarer `"herite": "<type>"` ; il reprend le graphe du parent et complète/remplace instance par instance (une instance à `null` est retirée). Un type `"abstrait": true` ne sert que de parent (non proposé). `pack.json` peut déclarer `"renommages_types"` pour migrer les cartes dont l'ancien identifiant de type n'existe plus.
- Le dialogue d'application et le changement de type de carte restent ceux de la V3.6.

### 13.4 Résolutions
- `pack.json` fixe `format` (ex. `[768, 1152]`), utilisé pour l'aperçu et la sortie : l'utilisateur ne peut pas le changer par carte.
- Un type peut déclarer son propre `format` (carte paysage, jeton, grande carte…). Les coordonnées de son graphe sont alors exprimées dans ce format.
- Aperçu et export utilisent le même format. Une planche TTS exige des cartes de même taille. Si un export mélange des formats, une **fenêtre d'avertissement** propose quatre choix :
  1. **Ajuster automatiquement** la résolution des cartes pour uniformiser (mise à l'échelle vers le format de référence du pack ; si les proportions diffèrent, un sous-choix : conserver les proportions avec marges, ou rogner) ;
  2. **Exporter tel quel** (l'utilisateur assume le résultat) ;
  3. **Exporter séparément**, en regroupant les cartes par format sur des planches distinctes ;
  4. **Annuler** l'export.
- Le contrôleur de pack refuse un format absurde (valeur nulle, dépassement de la limite TTS).

### 13.5 Fichiers
- **`.wqcard`** : une carte. **`.wqdeck`** : un deck (liste de cartes + réglages d'export). Une carte d'un deck peut être extraite en `.wqcard`, et inversement.
- Les deux sont **toujours un conteneur zip** (décision : un seul format à gérer, compressible) : `contenu.json` (carte ou deck, `pack: {id, version}`) et, si demandé, le dossier `pack/` complet. Un fichier V3 (JSON brut) reste lisible : détection par le contenu (`{` contre `PK`).
- À l'enregistrement : option **« Inclure le pack utilisé »** (fichier autonome, comme un PSD ou un XCF), mémorisée par fichier, avec trois niveaux :
  - **Aucun** : le fichier ne contient que les cartes et référence le pack (`id` + version) ;
  - **Pack complet — édition totale** (par défaut quand on inclut) : tout le pack, donc tous les types, variantes, styles, nœuds et ressources ; le destinataire peut tout éditer ;
  - **Pack minimal — compatibilité uniquement** : seulement ce que les cartes du fichier utilisent (leurs types, variantes, styles, nœuds, images, polices) ; suffit pour ouvrir et rendre à l'identique, mais pas pour créer d'autres types de cartes. Fichier plus léger.
- À l'ouverture :
  | Situation | Comportement |
  |---|---|
  | Pack installé, même version | on utilise le pack installé |
  | Pack absent, pack embarqué | on utilise le pack embarqué (lecture seule, provisoire) ; proposition « Installer ce pack » |
  | Pack installé de version différente, pack embarqué | choix : rendu exact (embarqué) ou pack installé |
  | Pack absent, rien d'embarqué | message : « Pack X version Y manquant » ; le fichier n'est pas modifié |
- Un pack embarqué qui contient du Python déclenche l'avertissement de la section 13.6.

### 13.6 Sécurité (usage personnel)
Un pack peut contenir du Python (porte de sortie). À l'import et à l'ouverture d'un fichier avec pack embarqué, un avertissement le signale et demande confirmation. Pas de bac à sable prévu.

### 13.7 Étapes concernées
P0 (cette spec) ; P3 (fichiers `.wqcard` / `.wqdeck` et migrateur) ; P5 (pack Warhammer Quest avec ses variantes) ; nouvelle étape **P2b** : sélecteur de packs et conteneur de fichiers.

### 13.8 Données de plusieurs éléments (P4)
- Les nœuds génériques `compter` (liste → `n`) et `choisir` (clé → valeur d'une table de cas) permettent une mise en page selon le nombre d'éléments (ex. cadre d'une fiche à 1 ou 2 monstres).
- Une liste d'enregistrements est une valeur de carte comme une autre (`"monstres.monstres": [{…}, …]`), éditée par un widget propre au nœud (`ui.py`).
- Un nœud peut réutiliser le code d'un autre nœud du pack (`ctx.module(id, fichier)`) ; il le déclare dans `noeud.json` par `"depend": [ids]` pour que le pack minimal les embarque.

## 14. État de réalisation et écarts depuis la rédaction (mis à jour le 22/11/2026)
- **Étapes** : P0 à P6 livrées, puis extensions (E1–E4l), généricité (G), robustesse (lots 1 à 4 de l'audit du 09/11). Voir `CHANGELOG.md`.
- **Fichiers** : `.wqcard` / `.wqdeck` (section 13.5) sont devenus **`.yacmcard` / `.yacmdeck`** (lot G2a) ; la structure (zip, `contenu.json`, pack embarqué aucun / complet / minimal) est inchangée. Les anciens `.wqcard` / `.wqdeck` V3 restent lisibles.
- **Dossiers** : les packs livrés sont dans `PACKS/` (et non `DATA/PACKS/`) ; les packs et styles personnels dans `USERDATA/PACKS/`.
- **Nœuds génériques du moteur** (section 8) : `fond`, `image_fixe`, `image_plein_cadre`, `image_choix`, `texte_ajuste`, `flux_texte`, `objets_libres`, `degrade_rect`, `compter`, `choisir`. Le nœud `flux_texte` accepte désormais des **blocs libres** (plusieurs blocs de texte, dont certains à zone propre) ; les fonds viennent du pack.
- **Nœuds propres au pack Warhammer Quest** : `liste_monstres`, `tableau_monstres`, `pieces_monstres`, `regles_monstre`, `pastille_niveau`, `piece_or`, `restriction_classe` (la « porte de sortie » Python de la section 11, point 2, est donc utilisée pour les listes de monstres, les tableaux de stats et la restriction de classe).
- **Titre des fiches** : champ multiligne (Entrée = retour forcé) et coupure automatique sur deux lignes avec seuil de gain de taille ; valeurs par défaut dans `pack.json › defauts` (`deux_lignes_auto`, `gain_deux_lignes`), redéfinissables par type, style et carte.
- **Extensions** (nouveau, hors spécification initiale) : dossiers `PACKS/<pack>/extensions/` et `USERDATA/EXTENSIONS/` ; registre de confiance unifié pour le code Python des nœuds de pack et des extensions (interrupteur général désactivé par défaut, case par extension, hash du code, liste blanche pour l'importeur XCF livré) ; erreurs d'extension jamais propagées. Une extension est un module Python à accès libre à l'application (pas de bac à sable).
- **Importeur XCF** : extension du pack Warhammer Quest, voir `docs/calques_requis.md`.
- **Robustesse de l'application** : verrou d'instance, sauvegarde de secours de la carte modifiée, écritures atomiques synchronisées, journal debug tournant (`yacm_app/secours.py`, `yacm_app/debug.py`).
- **Critère d'acceptation (section 1)** : le nombre d'images de non-régression a grandi (p1 : 66 cartes, p4 : fiches et bestiaire, styles) ; trois écarts voulus avec la V3.6 sont neutralisés dans les tests (ordre dégradé / illustration des fiches, police du titre des sorts, taille maximale du titre des pièces). Un pack factice (format carré, trois blocs de texte) prouve qu'un autre jeu se crée uniquement avec des fichiers.
- **Depuis le 09/11** : types `passage_niveau`, `dos_simple`, `dos_tresor` ; dégradés personnalisés (copie portée par la carte et le projet) ; renommage des cartes (`nom`, `id`, modèles de nom d'export) ; **marge** (`defauts.marge`, clé de type, de style et de carte : `{px, couleur: auto|#rrggbb}`) ; **texte du bas** : entrées `taille_max_suit`, `suit_actif`, `suit_rapport` du nœud `texte_ajuste` (`Ctx.v_de` lit une entrée d'une autre instance), coupure sur deux lignes comme le titre ; **export pour l'impression** (`export.impression` : `taille_mm`, `fond_perdu_mm`, `dpi`, `bord_blanc_mm` nombre ou 4 côtés, `visuel_rayon_mm`, `coins`, `rayon_coin_mm`, `reperes_mode`, `reperes_faces`) ; menu Fichier : Enregistrer la carte / le projet / sous. Voir `CHANGELOG.md` (P6.*).
- **Non réalisé / reporté** : version d'API des extensions, extensions en processus séparé, éditeur visuel de graphe (décision 6), dos des événements de donjon dans l'importeur, imports déclaratifs.

> **Abandon du format V3 (P6.F1, 23/11/2026)** : les sections de cette spec qui parlent du migrateur V3 → V4, de la lecture des anciens `.wqcard` / `.wqdeck` et du « fichier V3 en JSON brut » sont **historiques** : le moteur ne lit plus que le format 4 (`.yacmcard` / `.yacmdeck`), le pack n'a plus de table `migration_v3.json`.

> **Versions et migrations (P6.F2)** : le contenu des fichiers (`format`), `deck.json` et `config.json` (`schema`) portent un numéro de version ; `yacm_engine/migrations.py` enchaîne les étapes `n → n+1` déclarées par chaque format, refuse un fichier plus récent que le logiciel et copie l'ancien fichier (`.vN.bak`) avant de le réécrire.

> **Corbeille (P6.R1)** : supprimer un deck le déplace dans `USERDATA/CORBEILLE/<horodatage>_<slug>/` (avec `corbeille.json` : slug, nom, date) ; restauration, suppression définitive et purge automatique après `corbeille_jours` (30 par défaut) dans `Workspace`.
