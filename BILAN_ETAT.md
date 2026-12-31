# YACM V4 — Bilan d'état (31/12/2026, après le dos de sort unique, l'import de cartes dans le deck et l'audit indépendant du 30/12 ; le détail « Depuis le 25/11 » plus bas reste celui du 05/12)

Remplace le bilan du 09/11 (après E4l) ; section 1 (photographie) mise à jour le 31/12, le reste le 05/12 (voir « Depuis le 25/11 » plus bas). Depuis le 05/12 : `CHANGELOG.md` et les rapports `claude/audit_code_complet_*.md`. Historique : `CHANGELOG.md` ; décisions et plan par lots : `claude/plan_extensions.md` (jusqu'au 11/11) et `claude/plan_suite_2026-11-22.md` (depuis, dans le projet).

## 1. Photographie
- **Code** : moteur `yacm_engine` ≈ 11 700 lignes (nœuds génériques compris), application `yacm_app` ≈ 21 000, tests ≈ 18 000 (lignes physiques, mesure du 31/12 : autre méthode que les chiffres du 05/12, non comparables). Pack Warhammer Quest 0.3.42 (format 780 × 1230) : 14 types, 25 styles (+ 10 parents abstraits), 7 nœuds propres au jeu (`liste_monstres`, `tableau_monstres`, `pieces_monstres`, `regles_monstre`, `pastille_niveau`, `piece_or`, `restriction_classe`), extension « Importeur XCF » 0.7.0.
- **Tests** : 207 scripts (`test_*`, `ui_*`, 2 comparaisons avec la V3.6), lancés par `python tests/run_all.py` (≈ 5 min) ; **205 verts et 2 ignorés** (`test_deck_reel.py`, `test_pastille_or.py` : non vérifiables sur la machine d'audit) au 31/12 ; couverture 86 % (mesure du 25/11, `claude/audit_qualite_2026-11-25.md`) ; garde-fou de qualité (`tests/test_qualite.py`, cliquet). `pyflakes` propre sur le moteur, l'application, le pack, les outils et les tests. Dernière mesure de couverture : audit du 09/11 (81 %), non refaite depuis.
- **Fonctionnel livré depuis le bilan du 09/11** :
  - types et importeur : passages de niveau, dos de sorts, de trésors et de valeur ;
  - cartes : renommage (nom, identifiant, modèles de nom d'export), dégradés et couleurs personnalisés, **marge** à quatre niveaux (pack, type, style, carte), **texte du bas** (taille max qui peut suivre le texte principal, plus grande taille possible par défaut, coupure automatique sur deux lignes) ;
  - fichiers : `.yacmcard` / `.yacmdeck`, menu Fichier allégé, **Enregistrer la carte** (Ctrl+S) séparé de **Enregistrer le projet**, carte neuve toujours enregistrée, deck temporaire qui le reste ;
  - **saisie de texte** : tabulation (Tab / Maj+Tab, retrait de paragraphe ou saut au taquet, largeur en cadratins réglable au pack, type, style et carte), bouton ¶ (tabulations, espaces, fins de paragraphe visibles) ;
  - **robustesse des fichiers** : le format V3 est abandonné (P6.F1) ; versions et migrations pour `.yacmcard` / `.yacmdeck` / `deck.json` / `config.json` avec copies `.vN.bak` et refus des fichiers plus récents (P6.F2) ; **corbeille des decks** (P6.R1) ; **test de non-régression sur un vrai deck allégé** (P6.R2, `tests/test_deck_reel.py`, ignoré sans la police Arial Black) ; **test d'installation** à lancer chez l'utilisateur (P6.D4, `TESTER_INSTALLATION.bat`) ; dos des événements de donjon importables (P6.D4) ; **types personnels** (P7.T1) : copie indépendante d'un type du pack et de ses variantes, fiche d'origine / compatibilité, repli sur le type d'origine, fenêtre *Avancé › Types personnels…*, dossier autonome par type, **éditeur de type** (P7.T2) ;
  - **sorts** (P6.S1) : niveau dynamique de 1 à 99 avec case « n+ », importeur qui lit « 4+ » (pas de texte du haut ni du bas, de pastille d'or ni de restriction sur un sort) ;
  - **éditeur de type, lot 1 (P7.T3)** : bibliothèque d'éléments « ＋ » (9 recettes JSON, nœuds moteur `pastille` et `champ`), engrenage par élément (nom, modifiable / définitif, verrou, suppression), **10 versions de sécurité** hors du dossier du type et restauration ; **tables et sélecteurs (lot 2, P7.T4)** : nœuds `table_valeur` et `rangee_valeurs`, éditeur de table en grille (collage tableur, reprise d'une table du pack), saisie du sélecteur libre / liste / numérique, ligne grisée dans Contenu, textes affichés et choix renommables (cahier : `claude/cahier_editeur_de_type_2026-11-25.md`) ; **lot 3 (P7.T5)** : recettes du pack (pastille d'or, restriction de classe), panneau des éléments (sélection, ordre), affichage par défaut et liste de choix modifiable dans l'engrenage ; **lot 4a (P7.T6)** : export / import d'un type en `.yacmtype` ; **fiabilisation P8.Q1 (lots 1-2)** : `check_pack` contrôle les styles, garde-fou de qualité, tests d'affichage ; **P7.T7** : menu unique d'édition du type, ordre d'affichage (Contenu et Style) séparé de l'ordre de dessin (Calques), ordre des champs, onglets raccordés ;
  - **version et « À propos »** : numéro `AAAAMMJJ-HHMM` (heure d'assemblage, fichier `VERSION` écrit par `tools/horodater.py`), mention du code écrit par une IA sous supervision et contrôle humains ;
  - **conformité** : `tools/verifier_decks.py` rend toutes les cartes de decks (.yacmdeck) ; les 8 decks officiels de trésors (247 cartes) passent sans avertissement ; les exports n'embarquent plus de code compilé ;
  - **export pour l'impression** (PDF imprimeur, feuilles A4 et **feuilles à plier** : recto et verso sur une seule face, pli horizontal ou vertical, traits de pli) : fond perdu, bord blanc automatique ou manuel, angles du visuel arrondis, coins avec arc guide, repères de coupe (tirets, croix, traits d'angle ; sur verso, recto ou les deux), dos, quantités, calage, aperçu paginé à la résolution d'affichage.
- **Depuis le 25/11** (détail : `CHANGELOG.md`, `claude/blocs_dynamiques_avancement_2026-12-05.md`, `claude/audit_avant_push_blocs_2026-12-05.md`) :
  - **collections** : listes de choix partagées, entrées de l'utilisateur et du pack, partage `.yacmcoll`, instantané emporté dans les fichiers ;
  - **types personnels d'un autre ordinateur** : un fichier qui embarque un type absent propose de l'importer (collection recréée avec ses entrées et ses images, import protégé contre les chemins piégés) ;
  - **nœud `symboles`** (rangée de symboles d'une collection) et **nœud `conteneur_blocs`** (blocs répétables : ajouter, dupliquer, déplacer, désactiver ; texte, texte riche G/I/S, symboles, séparateur ; police, couleur et taille par champ ; mode de répartition) ;
  - **éditeur de type** : recette « Blocs répétables » et fenêtre « Modèles de blocs… » (plusieurs modèles, lignes, champs, réglages du conteneur).
- **Généricité** : audit G8 du 19/11 (`claude/audit_genericite_2026-11-19.md`) corrigé ; la garde `tests/test_generique.py` interdit aussi les termes `ILLUSTRATIONS`, `D11`/`D66`, `GIMP`, `XCF`, `parchemin` dans le moteur. Pack de preuve « cartes à jouer » : nombre de symboles proportionnel au rang, uniquement des nœuds du moteur.
- **Parité V3.6** au pixel (p1, p4, styles) ; écarts voulus neutralisés dans les tests : ordre dégradé / illustration des fiches, police du titre des sorts, **pastille de niveau des sorts** (masquée dans les comparaisons depuis P6.S1), taille max du titre des pièces, **texte du bas** (suit le texte principal, se coupe seul, taille max 96 sur l'événement).

## 2. Éléments à risque restants
| # | Risque | Gravité | Détail |
|---|---|---|---|
| R1 | **Windows jamais testé automatiquement** | Haute | Tests hors écran sous Linux ; chemins, verrous (antivirus), polices, DPI, `.bat` seulement par les essais de l'utilisateur. Deux plantages Windows corrigés depuis (QPainter hors du fil principal, image Qt temporaire) : ils n'étaient pas visibles sous Linux. |
| R5 ~~(résolu P6.F2)~~ | ~~**Format de fichier figé sur « 4 »** sans chaîne de migration (idem `config.json`)~~ | Moyenne | Un futur format 5 rendrait les anciens fichiers illisibles. |
| R6 | **Cartes = instantané du style, et du dégradé** | Moyenne | Corriger un style ou modifier un dégradé personnel ne change pas les cartes existantes (réappliquer le style). Une propagation « mettre à jour les cartes qui utilisent l'ancien dégradé » a été proposée, mise de côté. |
| R7 ~~(résolu P6.R1)~~ | ~~Suppression définitive d'un deck~~ | — | Les decks supprimés vont à la corbeille (30 jours, restaurables). |
| R8 | **Caches d'images non bornés** (`Pack._images`, vignettes) | Faible / moyenne | Aperçu d'impression plus gros (jusqu'à 150 dpi) : à surveiller sur un gros deck. |
| R9 | Exceptions larges (`except Exception`) | Faible / moyenne | Aucun `except` nu ; la plupart sont journalisées. |
| R10 | Vignettes dans le fil de l'interface | Faible | Fluide jusqu'à quelques dizaines de decks. |
| I1 | **Importeur : formats non gérés** | Info | Masques de calque, modes de fusion, opacité < 100 %, XCF 16 / 32 bits (les dos des événements de donjon sont gérés depuis P6.D4). |
| I2 | Enregistrement d'un lot d'import | Faible | `deck.json` réécrit à chaque carte (O(n²)) ; à mesurer sur plus de 200 cartes. |
| I3 | Rotation / taille des calques d'origine d'un gabarit | Fonctionnel | Zones rectangulaires uniquement. |
| I4 | Restes de l'audit de généricité | Info | G4 (libellé d'unité), F2 / F3 (façade d'interface des nœuds), G5 (fond perdu non rectangulaire), seuils en pixels de repli. |

## 3. Dette de code
- `yacm_app/dialogs/` : paquet de 11 modules ; `yacm_app/erreurs.py` : `afficher_erreur()`, seul endroit qui montre une erreur à l'utilisateur.
- `yacm_engine/types_perso/` : paquet de 12 petits modules (fiabilisation, lot 3) ; `modifier_type()` est le point d'entrée unique pour changer un type.
- `dialog_impression.py` volumineux. `Workspace` (`yacm_app/espace/`, 8 mixins) et `MainWindow` (`yacm_app/fenetre/`, 15 mixins, `ui.py` ≈ 220 lignes) sont découpés par responsabilité (lot 5) ; `dialogs` est un paquet de 11 modules (lot 4).
- Logique de flux (sessions, ouverture, enregistrer / quitter) répartie entre `ui.py` et `workspace.py`, couplée à des boîtes de dialogue (contournées dans les tests par remplacement de `QMessageBox`).
- Pas de CI : `tests/run_all.py` se lance à la main.
- Les XCF de production ne servent qu'à l'audit manuel (`YACM_XCF_REELS`).

## 4. Zones sans filet
Rendu sous Windows / macOS et écrans haute densité ; impression réelle (marges de l'imprimante, découpe au massicot : les repères sont validés visuellement sur PDF seulement) ; second jeu réel (un pack de preuve est testé, pas un vrai jeu) ; gros decks ; traductions (EN partielles).

## 5. Prochaines étapes possibles (à choisir)
1. Propagation d'un dégradé personnel modifié aux cartes du projet (option à l'enregistrement, annulable).
2. ~~Dos des événements de donjon dans l'importeur~~ : fait (P6.D4) ; renommage en lot des cartes.
3. ~~Retirer la lecture des anciens `.wqcard` / `.wqdeck`~~ : fait (P6.F1).
4. ~~Versionner `format` et `config.json` avec une migration prête (R5)~~ : fait (P6.F2) ; ~~corbeille des decks~~ : fait (P6.R1) ; borner `Pack._images` et les vignettes (R8).
5. Restes de l'audit de généricité (I4).
6. Découper `MainWindow` (sessions / fichiers / historique / panneaux).
