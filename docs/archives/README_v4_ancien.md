# YACM — Yet Another Card Maker (V4)

Éditeur de cartes pour Tabletop Simulator, écrit en Python + PySide6. Le moteur ne connaît aucun jeu : un **pack** (dossier de JSON, d'images et de polices) décrit un jeu — formats, types de cartes, champs, styles, tables de données. Le pack livré, `PACKS/warhammer_quest/`, reproduit les cartes de Warhammer Quest (1995) en 768 × 1152 px. Historique détaillé : `CHANGELOG.md`.

## Lancer
```
pip install -r requirements.txt      # PySide6
python APP.py                        # ou LANCER.bat (Windows)
python APP.py --debug=tout           # ou LANCER_DEBUG.bat : journal USERDATA/debug.log (niveaux : erreurs, normal, detail, tout)
python tools/verifier_installation.py      # ou TESTER_INSTALLATION.bat : test d'installation (rapport USERDATA/RAPPORT_INSTALLATION.txt)
python APP.py --render carte.yacmcard sortie.png [--x2]     # rendu en ligne de commande
```
Les données de l'utilisateur sont dans `USERDATA/` (decks dans `PROJETS/`, exports, styles et packs personnels, configuration, journal). `USERDATA/TEMP` ne sert qu'aux sessions temporaires et est vidé au démarrage.

## Ce que fait l'application
- **Trois onglets par carte** : *Contenu* (textes, listes, cases), *Style* (couleurs, polices, tailles, fonds) et *Calques* (position, taille, verrous, ordre de dessin, objets libres : images et encarts de texte, rotation, contour de texte).
- **Decks** : un projet = un deck (galerie, ordre, séries de cartes liées, dos de cartes). Aucune écriture sans geste explicite : un fichier ouvert vit dans une session temporaire jusqu'à « Enregistrer / Importer ».
- **Noms des cartes** : clic droit dans la galerie → « Renommer… » (le nom visible change ; le fichier et la place dans le deck, non). Les PNG exportés s'appellent `RANG_NOM_IDENTIFIANT.png` ; le format se choisit dans la fenêtre d'export et le pack fixe son défaut (`export.nommage`).
- **Enregistrer** : *Fichier › Enregistrer la carte* (Ctrl+S) range la carte en cours dans le deck (une carte neuve y entre même sans modification) ; dans un deck temporaire la question « importer ou rester temporaire » n'est posée qu'une fois. *Enregistrer le projet* enregistre le deck (dans un deck temporaire : « Importer le projet dans mes projets »). *Enregistrer sous…* (Ctrl+Maj+S) écrit une carte ou un deck dans un fichier.
- **Styles** : un style est un jeu de valeurs ; « Appliquer à d'autres cartes » fusionne à trois voies et garde les modifications de l'utilisateur. Les cartes sont un instantané du style (corriger un style ne modifie pas les cartes déjà créées : réappliquer le style). Il en va de même des dégradés : une carte garde ses propres repères de couleur, modifier un dégradé de « Mes dégradés » ne change pas les cartes qui l'utilisaient.
- **Marge** : option par pack, type, style et carte (Auto ou Manuel, couleur automatique ou choisie), onglet Style › Marge ; elle donne l'air autour du cadre. **Texte du bas** : sa taille maximale peut suivre celle du texte principal (case, décochée par défaut : il prend alors la plus grande taille possible) et il se coupe sur deux lignes tout seul (réglages réglables comme ceux du titre).
- **Tabulation** : dans le texte des règles, de l'ambiance et des encarts, *Tab* décale le texte (en début de paragraphe : retrait de tout le paragraphe ; au milieu d'une ligne : saut au taquet suivant), *Maj+Tab* annule un cran, *Entrée* garde le retrait et un second *Entrée* sur une ligne vide le coupe. Le bouton *¶* de la barre du texte affiche les tabulations (→), espaces (·) et fins de paragraphe. Largeur réglable en cadratins (Style › Tailles du texte, 2 par défaut ; pack, type, style ou carte).
- **Fichiers** : `.yacmcard` (une carte) et `.yacmdeck` (un deck) sont des archives zip, avec ou sans le pack (aucun / complet / minimal). Le format V3 (`.wqcard` / `.wqdeck`) n'est plus lu.
- **Export** : PNG par carte, planches pour Tabletop Simulator (grille, limite de taille), avertissement si les formats sont mélangés. **Impression** (Ctrl+Maj+E) : PDF pour l'imprimeur (une carte par page, recto puis verso) ou feuilles A4 à imprimer chez soi (rectos puis versos en miroir, ou **feuilles à plier** : recto et verso sur une seule face, à plier puis coller, pli horizontal ou vertical, traits de pli dans la marge) ; fond perdu, bord blanc automatique ou manuel (quatre côtés), angles du visuel arrondis, coins avec arc guide, repères de coupe (tirets, croix, traits d'angle ; sur le verso, le recto ou les deux), dos, quantités, calage du verso, aperçu paginé. Les réglages par défaut viennent du pack (`export.impression`).
- **Types personnels** : *Fichier › Avancé › Types personnels…* copie un type de carte (et ses variantes) pour en faire autre chose, sans écrire de JSON ; la copie est indépendante et reste dans `USERDATA` (voir `docs/ecrire_un_pack.md`). *Éditeur de type* : bouton « ＋ Ajouter un élément… » (bibliothèque : textes, images, rectangle, pastille…), ⚙ de réglage par élément (modifiable / définitif), **versions de sécurité** (10 gardées) et « Restaurer une version… ». **Tables** : « Valeur d'après une table » / « Ligne de valeurs d'après une table » (grille, collage depuis un tableur) pilotées par un autre élément (saisie libre, liste ou flèches). La liste des éléments se réordonne (▲▼ : ordre dans les onglets Contenu et Style ; le dessin se règle dans Calques ; clic = sélection) et l'engrenage règle l'ordre des champs ; menu *Avancé › Passer en mode édition du type de carte* ; l'engrenage règle aussi l'affichage par défaut et les listes de choix (ajout, retrait, ordre) ; recettes du pack : pastille d'or, restriction de classe. **Partage** : « Exporter… » écrit un type en `.yacmtype`, « Importer un type… » l'ajoute à vos types (rien n'est remplacé).
- **Version** : *Fichier › Avancé › À propos de YACM…* indique le numéro de version (date et heure d'assemblage, `AAAAMMJJ-HHMM`, écrit dans `VERSION` par `tools/horodater.py` ; « dev » dans une copie de travail) et précise que le code est écrit par une IA sous supervision et contrôle humains.
- **Historique** : annuler / rétablir, journal de session par carte.
- **Robustesse** : verrou d'instance (une seconde fenêtre ne détruit pas la session de la première), sauvegarde de secours de la carte modifiée toutes les 30 s et restauration proposée après un arrêt anormal, écritures atomiques synchronisées sur le disque, journal debug tournant.
- **Molette** : elle ne modifie un champ numérique ou un curseur qu'après un clic dessus ; les listes déroulantes ne changent jamais à la molette.

## Importeur XCF (extension du pack Warhammer Quest)
Menu *Extensions › Importeur XCF* : crée des cartes à partir de fichiers GIMP (`.xcf`, 8 bits, gabarits du jeu). Familles reconnues : événements (simples et de donjon D66), trésors, équipements, monstres, bestiaire, sorts, pièces de donjon, passages de niveau, dos de trésor et de valeur. Voir **`docs/calques_requis.md`** pour les calques que chaque famille attend.
Points de fonctionnement : liste de fichiers ou dossier (récursif), tri naturel, barre de progression, remarques par fichier ; cartes « à vérifier » ou « déjà importées » décochées ; nom de fichier à numéros (`12-65.xcf` = cartes 12 et 65, `52-53-54_PART_3.xcf` = `52_part_3`, `53_part_3`, `54_part_3`, case « Une carte par numéro » à décocher pour les cartes de pouvoir) ; illustrations copiées dans le deck ; texte visible non importé signalé.

## Extensions et confiance
Une extension est un dossier (`extension.json` + Python) dans `PACKS/<pack>/extensions/` ou `USERDATA/EXTENSIONS/`. Rien n'est chargé à la découverte : interrupteur général « Autoriser les extensions » (désactivé par défaut) **et** case de l'extension ; hash du code vérifié, autorisation redemandée s'il change ; erreurs d'extension rattrapées et journalisées. Seul l'importeur XCF livré avec le pack Warhammer est exempté de la demande d'autorisation (liste blanche + hash dans `pack.json`) ; après toute modification de l'extension : `python tools/extension_hash.py PACKS/warhammer_quest/extensions/importeur_xcf --ecrire` et incrémenter les versions de `extension.json` et `pack.json`. Le code Python d'un pack externe passe par le même registre de confiance.

## Architecture
```
APP.py                    point d'entrée
yacm_engine/              moteur, SANS mot d'un jeu (vérifié par tests/test_generique.py)
  pack.py graph.py nodes.py check.py draw.py api.py styles.py series.py fichiers.py journal.py confiance.py extensions.py i18n.py
  types_perso/            types de carte personnels (modifier_type, regler_element, import / export .yacmtype)
  impression.py mise_en_page.py   (export pour l'impression : tailles physiques, bord, repères de coupe, PDF)
  noeuds/                 nœuds génériques : fond, image_fixe, image_plein_cadre, image_choix, texte_ajuste, flux_texte, objets_libres,
                          degrade_rect, compter, choisir
yacm_app/                 application : ui.py (thème + fenêtre), fenetre/ (15 mixins de la fenêtre), workspace.py + espace/ (8 mixins : pack actif, decks, cartes, sessions, configuration), dialogs/ (boîtes de dialogue), widgets, impression, secours.py, debug.py
PACKS/<pack>/             un jeu : pack.json, types/, styles/, tables/, noeuds/ (nœuds propres au jeu), images/, polices/, LANG/, extensions/
tools/                    extension_hash.py ; warhammer_v36/ (migrateur et comparaisons avec la V3.6)
tests/                    scripts autonomes (test_*.py moteur/données, ui_*.py fenêtre hors écran), xcf_fabrique.py (XCF fabriqués), run_all.py
ref_v36/                  la V3.6 de référence (oracle des tests de parité pixel)
docs/                     qui_fait_quoi.md (où regarder pour chaque besoin), contribuer.md (règles du dépôt), ecrire_un_pack.md (guide pour un autre jeu), calques_requis.md, p4_monstres.md
SPEC_V4_WORKFLOW.md       spécification du modèle (nœuds, graphes, styles, packs, fichiers)
BILAN_ETAT.md             état du projet, risques, prochaines étapes
```
Modèle en bref : un **type de carte** est un graphe d'**instances de nœuds** (valeurs à plat `instance.entrée` dans la carte) ; un **style** est un jeu d'adresses `instance.entrée` ; une **variante** est un style de départ rattaché à un type. Détail : `SPEC_V4_WORKFLOW.md`.

### Écrire un pack
Guide détaillé : **`docs/ecrire_un_pack.md`** (il suit le pack de preuve `tests/packs_preuve/cartes_classiques/`, 52 cartes à jouer sans nœud propre). En bref :
1. Copier un pack existant (ou partir d'un dossier vide) vers `USERDATA/PACKS/<id>/`.
2. `pack.json` : `id`, `nom`, `version`, `format` ([largeur, hauteur], obligatoire), `defauts` (police…), ressources, `defauts.mise_en_page` (seuils du texte autour des images), `defauts.compter_jambages`, `export` (profils d'export de planche : limites en pixels / lignes / colonnes, grille et fond conseillés ; deux profils sont fournis, « Libre » et « Tabletop Simulator »).
3. `types/*.json` : un graphe par type (instances, entrées, `ui` pour exposer un champ dans Contenu / Style / Calques, `pile` pour l'ordre de dessin) ; `styles/*.json` : valeurs, états, variantes.
4. Besoin non couvert par les nœuds génériques : un nœud propre au pack dans `noeuds/<id>/` (`noeud.json` + `rendu.py`, éventuellement `ui.py`).
5. Contrôle : le contrôleur strict `yacm_engine.check.check_pack` valide le pack à l'ouverture (un pack invalide est refusé avec ses erreurs précises) ; `python tests/test_check_pack.py` en montre les cas.

## Tests
```
python tests/run_all.py            # tout : scripts test_*, ui_*, comparaisons V3.6 (≈ 4 min)
python tools/qualite.py            # bilan du garde-fou de qualité (tailles, complexité, exceptions) ; --ecrire après avoir simplifié du code
python tests/run_all.py importeur  # seulement les scripts dont le nom contient « importeur »
```
La parité avec la V3.6 est mesurée au pixel (`tools/warhammer_v36/p1_compare.py`, `p4_compare.py`, `tests/test_styles_equal_v36.py`) ; les écarts voulus (ordre dégradé / illustration des fiches, police du titre des sorts, taille du titre des pièces) sont neutralisés dans ces tests. Les tests tournent hors écran sous Linux : Windows n'est couvert que par les essais manuels (chemins, polices, DPI).

## Limites connues
Python n'est pas sandboxé (extensions et nœuds de pack = confiance de l'utilisateur) ; importeur : XCF 8 bits sans masques de calque ni modes de fusion, calques d'origine d'un gabarit sans rotation propre, dos des événements de donjon (`BACK-EVENT-DONJON`) non reconnus ; planche TTS : cartes de même format.
