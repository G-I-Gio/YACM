# YACM — Journal des changements

Historique des étapes de développement, de la V4 initiale (P1) au lot E4l. Le mode d'emploi et la vue d'ensemble sont dans `README.md`.
Les premières sections (P1 à P3) décrivent l'état à l'époque : certains chemins ont changé depuis (outils Warhammer dans `tools/warhammer_v36/`,
fichiers `.yacmcard` / `.yacmdeck` à la place de `.wqcard` / `.wqdeck`, qui restent lisibles).

## P2 — Noyau et interface de la V3.6 branchée dessus
Lancer : `python APP.py` (ou `LANCER.bat`). Même interface que la V3.6 : onglets Contenu, Style et Calques, galerie du deck,
styles, objets libres, export PNG et planche TTS. Seuls les types **standard** (trésors, équipement) et **événement** sont
convertis ; les autres arrivent avec P3 et P4.
- `yacm_app/` : l'application (fenêtre, widgets, dialogues repris de la V3.6 et adaptés) ; `workspace.py` remplace l'ancien `Data`
  (pack actif, projets, decks, images, configuration) et ne connaît aucun jeu.
- `yacm_engine/uimodel.py` : déduit les onglets du graphe (`expose` : contenu / style / calque, dans chaque nœud) ;
  `yacm_engine/styles.py` : styles, nouvelle carte, appliquer un style, changer de type (valeurs à plat « instance.entrée »).
- Les cartes sont enregistrées au format V4 (JSON, `"format": 4`). Les anciens `.wqcard` de la V3 ne s'ouvrent pas encore (P3).

### P2.1 (corrections)
- Les jambages (j, g, p, q, y) comptent désormais dans la taille et le centrage des textes ajustés (`draw.COUNT_DESCENDERS`,
  `True` par défaut ; la comparaison avec la V3.6 le met à `False`). Test : `python tests/test_descenders.py`.
- Une carte déjà dans le deck garde sa place quand on l'enregistre (l'ordre est fixé avant l'écriture).
- Enregistrer / ouvrir : « Enregistrer dans le deck » (Ctrl+S) ; menu « Fichier » = ouvrir une carte depuis un fichier (elle arrive comme
  nouvelle carte), enregistrer une copie dans un fichier (le deck ne change pas), dupliquer dans le deck.

## Noyau (P1)
- `yacm_engine/` : le moteur, **sans aucune mention d'un jeu** (vérifié par recherche de texte).
  - `pack.py` charge un pack · `nodes.py` le catalogue de nœuds · `graph.py` l'évaluation et le rendu · `check.py` le contrôleur
  - `draw.py` les primitives de dessin (reprises de la V3.6) · `api.py` l'API des scripts de nœuds
  - `noeuds/` : 5 nœuds génériques (`fond`, `objets_libres`, `image_plein_cadre`, `texte_ajuste`, `flux_texte`)
- `PACKS/warhammer_quest/` : le jeu d'origine, en pack. Types **standard** et **événement** convertis ; ses 2 nœuds propres
  (`piece_or`, `restriction_classe`) et sa table `classes` sont dans le pack, pas dans le moteur.
- `tools/migrate_v36.py` : migrateur des cartes V3.x vers `valeurs: {"instance.entrée": …}` (table lue dans les manifestes V3).
- `tools/p1_compare.py` : rend 66 cartes avec la V3.6 et avec YACM et compare pixel à pixel.

## Vérifier
```
python tests/test_check_pack.py        # le contrôleur de pack
python tools/p1_compare.py [dossier]   # 66 cartes : 0 différence attendue (la V3.6 doit être dans ref_v36/WQ_CardMaker_V3.6/)
python tests/test_styles_equal_v36.py  # les 6 styles : carte neuve identique à la V3.6
python tests/ui_smoke.py               # fenêtre hors écran : édition, calques, annuler, enregistrer, style, changement de type
python tests/ui_dialogs.py             # boîtes de dialogue (style, bibliothèque, export) et menus
```
Les rendus sont comparés « à chaud » : la V3.6 elle-même rend le bord des glyphes un peu différemment la toute première
fois (cache de glyphes de Qt, 1 niveau de couleur), puis à l'identique.

## Pas encore fait (à l'époque de P2)
Sélecteur de packs et fichiers `.wqcard` / `.wqdeck` (P2b), styles et variantes en adresses (P3),
fiches de monstre et bestiaire, pouvoirs, pièces (P4), pack complet et retrait du domaine du jeu de l'application (P5), second jeu d'essai (P6).

### P2b (packs, fichiers, export)
- **Sélecteur de pack** au démarrage (case « ne plus demander » ; *Fichier → Changer de pack…*). Packs tiers : dossier `USERDATA/PACKS/` ou bouton « Importer un pack… ».
- **Fichiers `.wqcard` / `.wqdeck`** = conteneurs zip. *Enregistrer une copie…* / *Enregistrer le deck dans un fichier…* proposent : sans pack · pack complet (édition totale, défaut) · pack minimal (compatibilité).
- **Ouverture** : pack installé → utilisé ; absent mais embarqué → utilisable en lecture seule ou installable ; autre version → choix ; rien → message. Avertissement si le pack embarqué contient du Python (pas de bac à sable).
- **Export, formats mélangés** : avertissement avec 4 choix — ajuster (marges ou rognage), tel quel, séparé par format, annuler.
- Tests : `tests/ui_files.py`, `tests/test_export_mixte.py`.

### P3-A (anciennes cartes V3)
- `File → Ouvrir…` lit les anciens `.wqcard` V3 ; `Fichier → Importer un ancien deck (dossier V3)…` crée un deck converti (l'original n'est pas touché).
- La conversion vient d'une table du pack (`migration_v3.json`, générée par `tools/make_migration_table.py`) : le moteur reste sans mot de jeu. Les fiches monstres seront gérées en P4.
- Tests : `tests/test_legacy.py` (identique au migrateur de référence), `tests/test_legacy_files.py`.

### P3-B (types hérités, variantes, portées)
- Pack WQ : 3 types — Trésor, Équipement, Événement (Trésor et Équipement héritent de la base abstraite `standard`). Variantes : Trésor (Classique, Salle du donjon, Salle d'objectif), Équipement (Base, Acheté), Événement (Donjon).
- *Nouvelle carte* = arbre Type → Variante. *Appliquer un style* liste : variantes du type, styles de la variante, du type, du pack, puis variantes d'autres types (changement de type).
- *Enregistrer comme style* demande la portée : variante / type / pack. Les anciennes cartes de type « standard » sont renommées à l'ouverture.
- Test : `tests/test_variantes.py`.

### P3-C (retours)
- Cartes **Événement** : l'Ambiance est en gras italique et la zone Règles est affichée, comme sur les cartes Trésor.
- *Enregistrer dans un fichier* : le pack est toujours embarqué, **complet** (défaut) ou **minimal** ; plus d'option « cartes seulement ».
- Les images (celles du pack et celles que vous avez importées) sont incluses : complet = tout le pack + vos ajouts ; minimal = les images utilisées. Test : `tests/test_images_embarquees.py`.

### P4 (fiches de monstre et bestiaire)
- Types **Monstre** et **Bestiaire** (le bestiaire ajoute la pastille de niveau), héritant d'une base abstraite `fiche`. Variantes : Parchemin, Dégradé inférieur.
- Nouveaux nœuds du moteur (génériques) : `degrade_rect`, `compter`, `choisir` (le cadre change selon le nombre de monstres : `compter` → `choisir` → `image_plein_cadre`).
- Nouveaux nœuds du pack WQ : `liste_monstres` (données + éditeur 1 ou 2 monstres), `tableau_monstres` (stats, noms, jets pour toucher d'après `tables/jets_pour_toucher.json`), `pieces_monstres`, `pastille_niveau`, `regles_monstre`.
- Un nœud peut utiliser le code d'un autre (`ctx.module(nœud, fichier)`) et le déclare avec `"depend": […]` dans son `noeud.json` (le « pack minimal » les embarque).
- Anciennes fiches V3 : ouvertes et converties (`migration_v3.json` régénéré). Les images par défaut déclarées dans les nœuds sont maintenant embarquées par le pack minimal.
- Vérifications : `tools/p4_compare.py` → 94 fiches (4 styles × cas) identiques à la V3.6 au pixel ; `tests/ui_monstres.py`.

### P4.1
- Galerie du deck : cliquer une carte ne fait plus remonter l'ascenseur (test dans `tests/ui_smoke.py`).

### P5 (pièces et pouvoirs — le pack Warhammer Quest est complet)
- Types **Pièce de donjon** (variantes Pièce d'objectif, Salle de donjon, Couloir) et **Pouvoir** (variante Parchemin ; type de pouvoir et niveau 1 à 12 au choix).
- Nouveaux nœuds génériques : `image_fixe` (image à une position, remplaçable par le style) et `image_choix` (liste déroulante → image).
- `tools/p4_compare.py` couvre maintenant monstres, bestiaire, pièces et pouvoirs : 146 cartes identiques à la V3.6 au pixel. Tous les types de la V3.6 sont repris.
- Test : `tests/ui_pieces.py`.

## P5.1 — Titres en gras / italique / souligné
- Le nœud `texte_ajuste` a maintenant trois réglages (barre de boutons G / I / S, widget `format`) : `gras`, `italique`, `souligne` (le soulignement reprend la peinture du texte).
- C'est le **pack** qui décide qui les propose : dans l'instance du graphe, `"expose": {"gras": "contenu", "italique": "contenu", "souligne": "contenu"}`
  fait apparaître les cases sous le champ. Les valeurs initiales viennent des `entrees` de l'instance (ex. titre de pièce : `gras: true`).
- Activé dans le pack WQ pour le titre des types standard (trésor/équipement), événement, fiche (monstre/bestiaire), pièce et pouvoir.
  Pour un autre champ (texte du haut, du bas…), ajouter la même ligne `expose` à son instance.
- Test : `tests/ui_titres.py`. Parité V3.6 inchangée (66 + 146 cartes, 0 différence).

### P5.2 — Priorité des packs
Un pack installé dans USERDATA/PACKS ne masque plus le pack livré de même id : la version la plus récente gagne, et à version égale c'est le pack livré
(sinon une ancienne copie installée cachait les mises à jour du dossier PACKS). Pack WQ passé en 0.2.0. Test : `tests/test_priorite_packs.py`.

### P5.3 — Barre G / I / S : qui fait quoi
- **Pack** (source de vérité) : quels champs proposent la mise en forme (`expose` de l'instance), valeurs initiales (`entrees`), texte d'aide
  (`ui.champs.gras.indice`). Aucun libellé de jeu dans l'appli.
- **Moteur / appli** (génériques) : le nœud `texte_ajuste` sait rendre gras / italique / souligné ; le widget `format` dessine la barre
  sous le libellé du champ texte, au-dessus de la saisie.

### P5.5 — Correctifs
- **Gras + italique** sur les textes ajustés (titre, haut, bas) : le gras synthétique (famille sans gras-italique, ex. Garamond) n'était pas appliqué
  sur ce chemin de rendu ; il passe maintenant par `draw.draw_path`, comme les textes du flux. Test : `tests/test_gras_italique.py`.
- **Images de calque** : si le pack installé a la même version que celui du fichier, le pack embarqué n'était pas ouvert et les images ajoutées
  par l'utilisateur (seulement dans le fichier) restaient introuvables. À l'ouverture d'un fichier, `Workspace.merge_embedded_assets` copie dans
  l'espace utilisateur du pack les images / polices / dégradés du fichier que le pack actif n'a pas (rien n'est écrasé).
  Test : `tests/test_images_calque_fichier.py` (carte et deck, complet et minimal).

### P5.6 — Règle générale : rien n'est écrit sans geste explicite
- **Démarrage vide** : l'appli ne rouvre plus le dernier deck. L'écran d'accueil liste les **Récents** (projets créés ou importés, fichiers ouverts
  ou exportés ; menu Fichier › Récents aussi) avec « Vider la liste » (n'efface que l'historique).
- **Sessions temporaires** : ouvrir un `.wqdeck`, un `.wqcard` ou un deck d'exemple travaille dans `USERDATA/TEMP/<id>` ; rien dans `PROJETS`, rien dans la
  bibliothèque. Fermer / changer de deck sans modification nettoie le dossier ; modifié → Importer / Abandonner / Annuler. Au premier « Enregistrer » :
  Importer dans mes projets ou Rester en session temporaire. Les dossiers TEMP oubliés sont purgés au démarrage.
- **Couches de ressources** (`Pack.layers`) : les images / polices / dégradés d'un fichier vivent dans la session (`ressources/`), puis dans le projet importé
  (`PROJETS/<deck>/ressources`). Elles priment sur la bibliothèque et suivent le deck à l'export. Plus aucune copie automatique dans la bibliothèque.
- Carte venue d'un fichier + « Enregistrer dans le deck » : ses images citées rejoignent la couche du projet.
- Tests : `tests/ui_sessions.py`, `tests/test_images_calque_fichier.py`.
- Prévu ensuite (étape B) : fenêtre « Bibliothèque de projets ».

### P5.7 — Retours de test
- **Nouveau deck = session temporaire** (`Workspace.start_new_deck_session`) : rien n'est créé dans `PROJETS` tant qu'on n'enregistre pas ; un deck vide jamais
  enregistré ne laisse aucune trace.
- **Fichier › Récents** : sous-menu jamais vide (rempli au démarrage, à chaque changement et à l'ouverture), entrée grisée « (aucun récent) » sinon.
- **Fermer le deck / fichier en cours** (Fichier, Ctrl+W, et menu ⋯ du deck) : retour à l'accueil ; session modifiée → Importer / Abandonner / Annuler.
- **Decks d'exemple** du pack WQ restaurés (`PACKS/warhammer_quest/exemples/` : trésors, monstres, événements, convertis depuis la V3.6). Ils s'ouvrent en
  session temporaire et ne voyagent pas dans les fichiers exportés. Pack en 0.2.2.
- **Mode debug** : `LANCER_DEBUG.bat` / `python APP.py --debug` — tout part dans la console ET dans `USERDATA/debug.log` : exceptions non rattrapées (principale,
  threads, slots Qt), exceptions rattrapées (journal `yacm`), messages Qt de toutes catégories (sauf `qt.text.emojisegmenter` et `qt.text.font.cmap`,
  ~100 000 lignes par rendu), avertissements Python, plantages natifs, journal des actions (pack, sessions, projets, fichiers). Code : `yacm_app/debug.py`.

## P5.8 — Fluidité du rendu + niveaux de log

**Cause du figeage** : le minuteur de rendu était un *debounce* (redémarré à chaque mouvement) → pendant un glissé continu, aucun rendu n'avait lieu, puis un gros rendu à l'arrêt. Il est maintenant un *throttle*.

- Caches exacts (clés complètes, aucun écart de pixel : p1 66/0, p4 146/0, styles 14/0, legacy 16/0) : mise en forme du texte, ajustement, tracés de texte, silhouette de l'illustration (ArtMask), chemins/mtime des images (`Pack.abspath`/`image`, relus au plus tard après 1,5–2 s).
- Pendant un glissé / redimensionnement : rendu à demi-résolution, rendu complet au relâchement. Image d'aperçu mise à l'échelle mise en cache. Historique (annuler) différé pendant le geste.
- Mesures (bac à sable) : rendu carte trésor 19 → ~10 ms ; glissé : 0 → ~34 images/s.

**Niveaux de log** : `python APP.py --debug=erreurs|normal|detail|tout` (`--debug` = `normal`). `LANCER_DEBUG.bat` demande le niveau.
- `erreurs` : exceptions, plantages ; `normal` : + avertissements et actions de l'appli ; `detail` : + messages de debug Qt sans souris/texte ; `tout` : tout, souris comprise.

### P5.8.1 — Flèches ▲/▼ du panneau Calques
La liste affiche maintenant l'ordre réel de dessin (objets « dessus », calques du pack, objets « dessous »). ▲/▼ réordonne parmi les objets du même niveau ; en bout de niveau, l'objet franchit les calques du pack (bascule « Au-dessus des bandeaux et du texte »). Avant, seuls les objets libres échangeaient leur place entre eux : avec un seul objet, rien ne se passait.

## P5.9 — Bibliothèque de projets
Fenêtre « Bibliothèque de projets… » (Fichier, menu ⋯ du deck, écran d'accueil, Ctrl+Maj+O) : vignette de la 1re carte (cache `.cache/projthumbs`), nom, nombre de cartes, date, pack/version, recherche, tri (récent / nom / nb de cartes).
Actions : Ouvrir (double-clic), Nouveau, Importer un fichier (session temporaire), Renommer, Dupliquer, Exporter .wqdeck (complet/minimal), Ouvrir le dossier, Supprimer (confirmation ; impossible sur le deck ouvert). Les decks d'un autre pack sont listés grisés (non ouvrables). Côté `Workspace` : `project_infos`, `duplicate_project`, `rename_project_slug`, `delete_project`, `export_deck_file(..., slug=)`. Test : `tests/ui_projets.py`.

### P5.9.1
- Bibliothèque › « Importer un fichier… » : un `.wqdeck` est maintenant importé définitivement comme nouveau projet, puis l'appli propose de l'ouvrir (une carte seule reste en session temporaire).
- Pack WQ 0.2.3 : les 4 cartes du deck exemple « Trésors » étaient des cartes `standard` sans style (ni bordures, ni couleurs, ni restrictions) ; elles sont reconstruites sur leurs styles (équipement acheté, trésor classique, trésor objectif, équipement de base) avec leurs textes d'origine.

### P5.9.2 — Zones de texte centrées (pack WQ 0.2.4)
Les zones « Ambiance + Règles » (`flux.zone`), « Texte du haut », « Titre » et « Texte du bas » sont centrées horizontalement sur la carte dans les styles du pack : `flux.zone` des trésors / équipements x 18 → 14, des pièces x 40 → 46 ; les autres l'étaient déjà. Laissés tels quels : le titre des pouvoirs (décalé volontairement), les zones « Restrictions » et la zone factice du haut des événements. Les cartes déjà enregistrées gardent leurs zones (instantané du style) ; « Appliquer un style » les remet aux nouvelles valeurs.

## P5.10 — Sécurité : code Python des packs externes
**Constat de l'audit** : le seul endroit où du code externe s'exécute est le chargement des scripts d'un nœud de pack (`rendu.py`, `ui.py`, `lib.py`), au premier rendu / à la construction des panneaux. Aucun `eval`, `pickle`, `subprocess` ni `exec` ailleurs.
- **Garde dans le moteur** (`nodes.py`, `pack.py`) : un pack a `allow_code`. Les nœuds de pack n'exécutent leurs scripts que s'il est vrai ; sinon `CodeNotAllowed` (avertissement dans le rapport de rendu, pas de trace). Scripts limités aux `.py` situés dans le dossier du nœud.
- **Packs de confiance** : ceux du dossier `PACKS/` de l'application, et ceux sans script. Tout autre pack avec scripts (installé dans `USERDATA/PACKS`, embarqué dans un fichier) demande une décision.
- **Avertissement** (`CodeWarningDialog`) : liste des scripts, origine, nature du risque (aucune isolation). Choix : *Ouvrir sans exécuter le code* (défaut) · *Autoriser ce pack* · *Annuler* (ouverture d'un fichier). Case « Je comprends les risques : ne plus afficher… » → seconde confirmation explicite ; ensuite tous les packs externes s'exécutent sans demander.
- **Mémoire** (`config.json`) : `code_approuve {id: SHA-256 des scripts}` — un script modifié redemande l'autorisation ; `code_risques_acceptes`. Fichier › « Réinitialiser les autorisations de code des packs… » efface tout.
- Contrôlé à l'ouverture d'un fichier à pack embarqué, au changement de pack et au démarrage.
- **Durcissements trouvés pendant l'audit** : identifiant / version de pack validés (`../../PACKS/x` dans un fichier permettait d'extraire un pack, scripts compris, dans les packs installés sans avertissement) ; archives limitées (400 Mo décompressé, 200 Mo par fichier, 20 000 entrées) ; `contenu.json` invalide → erreur propre ; images : ni chemin absolu ni `..` ; tailles de police bornées (une taille de 10⁹ gelait le rendu).
- Tests : `tests/test_securite_code.py`, `tests/ui_code_pack.py`.

## P5.11 — Dos de carte (SIMPLE / VALEUR), contour de texte, séries
- **Contour de texte** (nœud `texte_ajuste`, entrée `contour`) : optionnel, texte par texte, onglet Style. Valeur `{"ep": px (10 par défaut), "peinture": {"type":"texte"} | couleur | dégradé}` ; noir par défaut, « Dégradé du texte » étend la peinture du texte au contour.
- **Types** `dos_simple` (texte haut, titre, sous-titre, image et couleur de fond) et `dos_valeur` (hérite du précédent + valeur D, partie, niveau). Styles « Catacombes (jaune) » et « Donjon (jaune) » (`#efff00`, contour noir 10 px) pour les deux types. Pack WQ 0.3.0 (générateur `d66`, images `FONDS/catacombes_dos.png`, `FONDS/porte_donjon.png`).
- **Séries** (bloc « Série » en haut de l'onglet Contenu, visible pour les types qui déclarent une série ; pas de raccourci) : lignes ajustables « Partie unique / Partie n » avec plages (`D11-D66`, `D12;D34`), aperçu en direct. Le modèle est rangé dans `deck.json` ; une carte ne garde que son identité et ses `ecarts`.
- **Modifier une carte de série** puis Enregistrer : « Appliquer à toutes les cartes de la série » (seuls les réglages modifiés se propagent, les réglages propres à une carte sont protégés) ou « Cette carte uniquement » ; la case « ne plus me rappeler » vaut pour la session (remise à zéro à l'ouverture d'un deck / pack). D et partie restent propres à chaque carte. « Série : remettre cette carte en conformité » annule ses écarts.
- **Régénération** : les cartes que la saisie ne produit plus sont conservées (détachées) ou supprimées, au choix. **Export PNG de la série** : `D34.png`, `D34_PART_1.png`.
- Tests : `test_contour.py`, `test_series.py`, `test_series_deck.py` (62 noms du jeu GIMP), `ui_series.py`.
- **Bloc « Série »** : génération / ajustement des lignes, remise en conformité, export PNG, liste des réglages propres à la carte (« Rendre à la série »), rappel de la portée mémorisée avec bouton de réinitialisation. **Pastilles** : ◆ orange sur les champs propres à la carte ; dans la galerie, pastille bleue (carte d'une série) ou orange (avec réglages propres).
- **Export de planches** : si le deck dépasse la grille, l'option « Générer autant de planches que nécessaire » (cochée par défaut) écrit DECK_01.png, DECK_02.png… (la dernière peut être incomplète) ; test `test_export_planches.py`.

## P5.13 — Ordre des calques réordonnable
- Le panneau **Calques** liste, du dessus vers le dessous, les objets libres **et** les calques du modèle dans l'ordre réel de dessin. ▲/▼ déplacent n'importe quel calque (ceux du modèle aussi), sans restriction ; le fond et la bordure sont des calques listés. Un calque **verrouillé** ne bouge pas et garde sa place dans la liste (un autre calque l'enjambe en échangeant avec le prochain calque libre) ; les nœuds de calcul (`"dessine": false` dans noeud.json) ne sont pas listés.
- Seul l'ordre de **dessin** change : le calcul des nœuds reste dans l'ordre du type. Une carte sans ordre personnalisé se rend exactement comme avant (aucune feuille intermédiaire).
- L'ordre est enregistré dans la carte (clé `ordre`, jetons = identifiants d'instance ou `obj:<id>`), tolère les nouveaux/anciens éléments du pack (`yacm_engine/ordre.py`), et se propage comme réglage de série.
- Bouton **Remettre l'ordre du style** (visible seulement si l'ordre diffère de l'origine).
- Tests : `tests/test_ordre.py`, `tests/ui_calques_ordre.py`. Correctif : sous-titre « DONJON » des dos Donjon à Y = 150.

## P5.13.2 — Styles : ordre des calques et verrous
- La catégorie **Placement des éléments** d'« Appliquer un style… » / « Réappliquer » remet aussi l'**ordre des calques du modèle** et leurs **verrous** à ceux du style (ou du modèle si le style n'en porte pas). Placement coché = ordre et verrous toujours remis au style (même sans « Tout réinitialiser ») ; les autres éléments modifiés restent protégés tant que « Tout réinitialiser » n'est pas choisi. L'avertissement à côté de chaque catégorie dit ce qui sera remis au style et ce qui sera conservé.
- Vos objets ne sont jamais touchés, y compris leur place relative dans l'ordre. « Tout réinitialiser » les conserve par défaut (case **Conserver mes objets**) ; décochée, une confirmation chiffrée précède leur suppression.
- Un style peut porter `ordre_calques` (jetons des calques du modèle) et `verrous` (`{instance: false}` pour les calques déverrouillés). « Enregistrer comme style… » les enregistre ; les styles existants restent valables.
- Test : `tests/test_style_placement.py`.

## P5.14 — Historique de session (chantier 2)
- Nouvel onglet **Historique** : « Cette carte » (versions : chaque enregistrement, restauration, état à l'ouverture) et « Deck » (opérations touchant plusieurs cartes : génération de série, modification appliquée à toute la série, et leurs annulations).
- **Revenir à cet état** (carte) et **Annuler cette opération** (deck) n'effacent rien : la restauration est une nouvelle entrée, on peut donc revenir en avant. Une carte modifiée depuis l'opération est **conservée** par défaut ; la case « Écraser quand même » force (avec confirmation).
- Annuler une génération supprime les cartes créées si elles n'ont pas été modifiées depuis ; annuler une régénération restaure les cartes supprimées ; le modèle de la série suit.
- Mémoire de session (vidée à l'ouverture d'un autre deck / pack). Limites réglables dans l'onglet : 50 versions par carte, 200 opérations (`historique_versions`, `historique_operations` du config utilisateur).
- Code : `yacm_engine/journal.py` (sans Qt), `Workspace.journaled(...)` / `undo_op`, `yacm_app/historique.py`. Tests : `tests/test_journal.py`, `tests/ui_historique.py`.

## P5.14.1
- **Enregistrer sans deck ouvert** : le nom du deck est demandé, le deck naît en session temporaire, puis la question « Importer dans mes projets / Rester en session temporaire » est posée une seule fois par session (Annuler referme le deck vide). Test : `tests/ui_enregistrer_sans_deck.py`.
- **Historique** : versions et opérations peuvent être **verrouillées / déverrouillées** (protégées de la limite et de la suppression, une opération verrouillée protège aussi les versions qu'elle cite) et **supprimées** (sélection multiple ; la version la plus récente et les verrouillées sont protégées).

## P5.15 — Appliquer à d'autres cartes (chantier 3)
- Bloc **« Appliquer aux autres cartes »** en haut de l'onglet Contenu (visible dès qu'un deck est ouvert) : *La série entière…*, *Le deck entier…*, *Une sélection de cartes…*.
- La fenêtre liste les réglages de la carte ouverte par **champs identiques** (même adresse « instance.entrée » sur le même type d'élément : un trésor et un équipement partagent `titre.peinture`). ● = modifié depuis le dernier enregistrement ; « Afficher tous les réglages » ajoute les champs communs non modifiés. Groupes : Apparence (cochée d'office pour ce qui est modifié), Textes et contenus, Éléments activés / désactivés, Ordre et verrous des calques, Objets ajoutés (décochés d'office). Chaque ligne indique « N / M » cartes qui ont ce champ.
- Cartes : série entière (modèle + cartes, sans écart), deck entier, sélection avec raccourcis Tout / Aucune / Même type / Même style ; compteur en direct. Les réglages propres d'une carte de série (◆) sont protégés (case pour les écraser) ; une carte de série qui reçoit un réglage hors portée « série » le garde comme réglage propre.
- Les objets copiés sont **liés** (`lien`) : une nouvelle application met à jour les copies sans les dupliquer ; « Remplacer les objets existants » (décochée, avertissement + confirmation chiffrée) supprime d'abord les objets ajoutés sur les cartes visées. L'ordre de dessin de l'objet suit celui de la carte source quand elle a un ordre propre.
- La carte source est enregistrée au passage ; l'opération est journalisée (onglet Historique) et un bouton **« ↩ Annuler l'application »** apparaît dans la barre d'état.
- Code : `yacm_engine/appliquer.py` (sans Qt), `Workspace.apply_candidates / apply_plan / apply_to_cards`, `yacm_app/appliquer_dialog.py`. Tests : `tests/test_appliquer.py`, `tests/ui_appliquer.py`.

## P5.15.1
- **Enregistrer le deck** (barre d'outils, à côté de « Enregistrer dans le deck », et Fichier › Enregistrer le deck) : enregistre la carte modifiée au passage ; un deck temporaire est importé dans vos projets sans seconde question. Test : `tests/ui_enregistrer_deck.py`.
- Les boutons « Appliquer à d'autres cartes… » (pleine largeur, menu) et « Annuler l'application » (barre d'état) reprennent le style des autres boutons.

## P5.16 — Correctifs de l'audit
- Dos de carte (simple / valeur) : ajout d'un calque d'objets « dessous » ; les images ajoutées sur un dos sont enfin dessinées et listées.
- Le journal de session repart de zéro à chaque nouveau deck, deck d'exemple ou fermeture de deck.
- Supprimer une carte depuis la galerie est journalisé (opération « Suppression d'une carte », annulable) : plus d'historique hérité par une carte du même nom.
- Supprimer un objet nettoie l'ordre de dessin de la carte (`ordre.normalize`).
- Test : `tests/test_audit_p516.py`.

## P5.17 — Style « Événements — Simple »
- Nouveau style `evenement_simple` (groupe Événements) d'après les gabarits GIMP fournis : cadre brun à médaillons « E » (`FONDS/evenement_simple_cadre.png`, extrait des calques XCF, recadré 768×1152 : la marge de 10 px du gabarit n'est pas reprise), parchemin `FONDS/parchemin.png`, titre et pied en dégradé « Or antique » (dégradé existant du pack), corps gras, ligne « Tirez immédiatement une carte Évènement » (élément `haut`, option activée par défaut) et pied sur deux lignes.
- Type `evenement` : `valeurs_style` étendues (taille_max, interligne, extension_h, etend_si_absents, gras du haut) pour que le style règle les tailles ; le style Donjon est inchangé (comparaison V3.6 identique).
- Quand « Tirez… » est désactivé, le corps de texte s'étend vers le bas (`flux.etend_si_absents = ["haut"]`).
- Deck exemple `exemple_evenements_simple` (Herse, Cadavre, Éboulement) ; illustrations `herse.png`, `eboulement_cailloux.png`.
- Correctif découvert au passage : l'export d'un deck (mode « minimal ») plantait si un texte dépassait 255 caractères (il était testé comme nom d'image).
- Tests : `tests/test_evenement_simple.py`.

## P6.E1 — Registre de confiance unifié (extensions : lot 1)
- Nouveau module `yacm_engine/confiance.py` (sans Qt) : une seule logique d'autorisation du code Python pour les packs (scripts `.py` des nœuds) et, au lot E2, pour les extensions (tous leurs fichiers, bibliothèques et binaires compris).
- Mêmes règles pour tous : source livrée = de confiance ; sinon autorisation par source (empreinte SHA-256, un fichier modifié redemande l'accord) ; « pour tous les packs » ne vaut jamais pour une extension.
- Décisions mémorisées dans la configuration sous la clé `confiance` (`autorise`, `tous_les_packs`) ; les anciennes clés `code_approuve` / `code_risques_acceptes` sont reprises une fois.
- `Workspace.confiance` donne accès au registre ; `code_info`, `code_trusted`, `allow_code`… gardent leurs noms et leur comportement (aucun changement visible).
- Tests : `tests/test_confiance.py` (nouveau), `test_securite_code.py` et `ui_code_pack.py` adaptés aux nouvelles clés.

## P6.E2 — Extensions : découverte, activation, menu (lot 2)
- **Format** : un dossier `extensions/<id>/` dans un pack, ou `USERDATA/EXTENSIONS/<id>/` (globale), avec un `extension.json` (`id` = nom du dossier, `nom`, `version`, `auteur`, `description`, `entree` = script .py, `actions` [id, libelle, fonction, portee : aucune | carte | selection | deck]). Un pack lui-même n'en dépend pas : `yacm_engine/extensions.py` (sans Qt).
- **Aucun code importé à la découverte** : seul `extension.json` est lu et validé (id, entrée dans le dossier, actions, liens symboliques refusés). Une extension n'est importée que lorsqu'on lui demande une action.
- **Interrupteur général** « Autoriser les extensions » : désactivé par défaut (Extensions › Gérer les extensions…). Coupé : rien ne se charge et tout ce qui est chargé est déchargé.
- **Autorisation par extension** : fenêtre d'avertissement (fichiers, bibliothèques `lib/` embarquées, binaires signalés, empreinte). L'empreinte porte sur **tous** les fichiers : un fichier modifié, ajouté ou retiré redemande l'autorisation, et le code modifié est déchargé.
- **Exemption (liste blanche)** : une extension n'est dispensée d'autorisation que si (1) son pack est livré avec l'application, (2) elle est listée dans `extensions_exemptees` du `pack.json` **avec l'empreinte totale actuelle**. L'interrupteur général prime toujours. L'outil `tools/extension_hash.py <dossier> --ecrire` met l'empreinte à jour ; un test échoue si elle est périmée. La liste est vide pour l'instant.
- **Chargement isolé** : `lib/` et le dossier de l'extension sont ajoutés au chemin d'import seulement pendant qu'elle est chargée ; un nom de module qui existe déjà (bibliothèque standard, application, autre extension) est refusé avec un message ; rien ne reste après un échec.
- **Menu « Extensions »** (à côté de « Fichier ») : une entrée par extension, ses actions en sous-menu ; « Autoriser… » pour celles à autoriser ; « Gérer les extensions… » (liste, états, détails, autoriser / retirer, ouvrir le dossier).
- **Jamais de code dans les fichiers** : `pack_files` n'emporte plus `extensions/` (decks et cartes exportés). Une extension d'un pack installé arrive désactivée.
- Les erreurs d'une extension sont rattrapées (message + journal) ; le journal dédié et la désactivation après erreurs répétées arrivent au lot E3.
- Tests : `tests/test_extensions.py`, `tests/ui_extensions.py`.

## P6.E3 — Appel protégé, journaux d'extensions

- `Gestionnaire.appeler_protege` : aucune erreur d'extension (chargement, action, `sys.exit`) ne remonte ; elle est renvoyée dans un `Resultat`.
- Journal par extension : `USERDATA/JOURNAUX/extensions/<uid>.log` (rotation à 512 Ko → `.log.1`). Trace dans la console si `YACM_DEBUG` est défini.
- Interface : message d'erreur avec chemin du journal et bouton « Ouvrir le journal » ; après 3 erreurs de suite, proposition de désactiver l'extension (sauf extensions exemptées).
- Actions `deck` / `selection` : exécutées dans une entrée d'historique (annulable, même en cas de plantage) ; carte modifiée non sauvegardée → question avant exécution.
- Correction : réautoriser une extension modifiée la décharge de la mémoire.

## P6.R — Robustesse post-audit

- **deck.json illisible** : avant qu'un enregistrement ne l'écrase, une copie est conservée (`deck.json.corrompu`, `.corrompu2`…) et un message prévient l'utilisateur.
- **Styles** : `write_user_style` écrit dans un fichier temporaire puis le renomme (jamais de style à moitié écrit).
- **Carte illisible** : l'état est « absent » sans exception ; une annulation ne la supprime jamais (si elle devait l'être, elle est mise de côté en `.corrompu`).
- **Nettoyage** : imports et variables inutilisés retirés (pyflakes propre, hors lignes `noqa`).
- **Test de robustesse** `tests/ui_fuzz_leger.py` : actions aléatoires sur la fenêtre (20 s, graine affichée, `YACM_FUZZ_SEED` / `YACM_FUZZ_SECONDES` pour rejouer ou allonger). Tests : `test_robustesse_p7.py`.

## P6.E4a — Extension « Importeur XCF » (pack Warhammer Quest)

Première extension livrée : `PACKS/warhammer_quest/extensions/importeur_xcf/` (menu **Extensions → Importeur XCF → Importer des cartes GIMP (XCF)…**). Exemptée d'activation par la liste blanche du `pack.json` (empreinte totale ; l'interrupteur général « Autoriser les extensions » doit rester activé).

- `xcf_lecture.py` : lecteur XCF v0–v19 (GIMP 2.10 et 3), bibliothèque standard seule : calques et groupes, visibilité héritée, textes (contenu, gras, italique, taille, couleur), pixels 8 bits (RLE ou sans compression).
- `xcf_extraction.py` : reconnaissance du gabarit (profils) et extraction. **Gabarit pris en charge : Événement** ; Trésor et Monstre viendront avec leurs XCF. Nettoyage des retours à la ligne manuels du corps, balises `<b>`/`<i>` seulement quand le style diffère du style de base, mention du pied reprise si elle diffère de la mention par défaut.
- `xcf_conversion.py` : cartes format 4 (style « Événements — Simple »), illustrations écrites dans `<deck>/ressources/images/ILLUSTRATIONS/` sans jamais écraser un fichier ; position = centre de l'illustration, fond perdu de 10 px retiré.
- `xcf_fenetre.py` : fenêtre d'import (ajout de fichiers ou d'un dossier, tableau Fichier / Gabarit / Titre / Illustrations / Remarques, cases à cocher, aperçu = vrai rendu de la carte, option de contour). Un fichier illisible ou non reconnu est signalé sans bloquer les autres.
- Sans deck ouvert, l'import en crée un (temporaire jusqu'à l'enregistrement). L'import est une opération du deck : annulable depuis l'historique.
- Vérifié sur vos 3 XCF Événement : rendus identiques au pixel près à ceux validés. Tests : `tests/test_importeur_xcf.py` (XCF fabriqués par `tests/xcf_fabrique.py`, `YACM_XCF_REELS=<dossier>` pour contrôler vos fichiers), `tests/ui_importeur_xcf.py`.
- Après toute modification d'un fichier de l'extension : `python tools/extension_hash.py PACKS/warhammer_quest/extensions/importeur_xcf --ecrire` (un test échoue sinon).

## P6.E4b — Importeur XCF : Trésors et Équipement acheté

Version 0.2.0 de l'extension `importeur_xcf` : nouveau profil « fiche » (même structure de calques pour les cartes Trésor classique / salle du donjon / salle d'objectif et Équipement acheté). Le style du pack est déduit du calque visible du groupe « TEXTE HAUT » (CLASSIQUE, DONJON, OBJECTIF, EQUIPEMENT_ACHETE, ou son texte).

- Titre (retours à la ligne voulus conservés), pastille d'or (une ou deux valeurs : `30/5`, `500/200` ; masquée si le calque l'est), restriction de classe (initiales `B-E-N-S Uniquement`, noms `Barbare uniquement`, ou texte libre ; case décochée si absente), corps (**ambiance = passage italique de tête, règles = le reste**, balises `<b>`/`<i>` seulement pour l'écart au style de base).
- Pied : la mention est remplacée par celle du pack quand elle correspond (retours à la ligne canoniques) ; si la couleur du groupe `TEXTE BAS_<couleur>` diffère de celle du style, le dégradé du pack du même nom est appliqué.
- Illustrations : calques image du groupe de contenu (les encadrés `FOND_INFO TEXTE` sont ignorés), **rognés à la carte puis à la partie opaque** (un calque GIMP peut dépasser du canevas), position = centre.
- **Marge de contour automatique** : la plus petite marge (8 à 48 px) qui évite qu'une ligne de texte saute sous l'illustration (règle des 120 px de `layout_flow`) ; signalée dans les remarques.
- Reconnaissance durcie : un simple « MODIFIABLE + REGLES » n'est plus pris pour un événement (événement avec monstre : non pris en charge pour l'instant).
- Vérifié sur les 24 XCF Trésor / Équipement fournis (rendu comparé aux PNG fournis). Tests : `tests/test_importeur_xcf.py` (section 4b), `YACM_XCF_REELS=<dossier>` lit aussi tous les `.xcf` d'un dossier (récursif).

## P6.E4c — Importeur XCF : Équipement de base et Événement de donjon (D66)

Version 0.3.0 de `importeur_xcf`.

- **Équipement de base** (`EQP_BASE`, 62 cartes lues) : profil « fiche » ; le nom de la classe (calque texte au pied du groupe de contenu, ex. `GLADIATEUR`) devient la mention du pied (`bas.texte`).
- **Événement de donjon D66** (`EVENT_DONJON`) : style `evenement_donjon` (bandeau « E … E »), corps unique (en gras non italique → bloc règles, en italique → bloc ambiance, avec l'état du bloc activé), pied « ÉVÈNEMENT N - Livre Jeu de Rôle » reconstruit avec le numéro (le calque est une image dont le nom est tronqué).
- Les cartes `EVENT_DONJON_MONSTRE/FRONT/13` et `14` (événements classiques) sont reconnues comme événements simples (rendu identique à ceux déjà validés). Les `1` et `2` (événement + monstre, `MONO MONSTRE`), les sorts (`SORTS`), les présentations de monstre (`MONSTRE_PRES`), le bestiaire (`BESTIAIRE`) et les dos (`BACK`) restent « non reconnus » (signalés sans bloquer l'import).
- Nouveau : `Extrait.etats` (états des options du style, appliqués à la carte).

## P6.E4d — Couleur du cadre des événements

- Nœud générique `image_plein_cadre` : nouvelle entrée `teinte` (peinture ; un dégradé n'utilise que sa première couleur), exposée dans l'onglet Style (section « Fond », « Couleur du cadre »). La couleur dominante de l'image est remplacée par la couleur choisie (gain par canal : les lettres noires « E » / « M » restent noires) ; une image presque noire est remplie de la couleur choisie (alpha conservé). Résultat mis en cache (8 entrées). Sans valeur : rendu inchangé.
- Style `evenement_simple` : `bordures.teinte` = `#3f3124` (brun d'origine, rendu identique).
- Importeur : la couleur du calque « Arrière-plan » du XCF devient `bordures.teinte` quand elle diffère du brun d'origine (cartes `EVENT_DONJON_MONSTRE/13` et `14` : brun, donc inchangées).
- Les cartes 13 et 14 s'importaient déjà avec le cadre à médaillons « E » (style Événement — Simple) : constat vérifié sur le rendu.
- Correctif : sur un cadre noir (événement D66), seuls les pixels reliés au bord de l'image prennent la couleur ; les lettres « E » isolées au centre des médaillons restent noires.  Le style `evenement_donjon` n'a pas de teinte par défaut (rendu identique à la V3.6).

## P6.G — Audit de généricité moteur / application / pack

Contrôle que `yacm_engine` et `yacm_app` ne contiennent rien du pack Warhammer Quest (pour pouvoir créer d'autres packs).
- **Nouveau test `tests/test_generique.py`** : (1) garde statique — mots du jeu, identifiants de styles / types / nœuds du pack, police « Garamond », dimensions 768 / 1152, adresses `titre.` / `bas.`… interdits dans le moteur, l'application et `DATA/` ; (2) pack factice (format carré 800×800, autres noms d'éléments, autre police) : rendu, vérification du pack, fenêtre principale, barre d'état, dossiers de langue.
- **Corrigé** : barre d'état (libellés des tailles automatiques tirés du pack au lieu de « Titre / Ambiance / Règles / Bas » en dur) ; police par défaut des objets texte, des zones de saisie et de l'aperçu de dégradé = celle du pack (`defauts.police`) ; carte au type introuvable rendue au format du pack ; schéma de planche d'export au format de référence du pack ; titre d'une carte : `champ_titre` déclaré par les types du pack (repli générique : premier champ texte) ; `sheet_plan` exige le format.
- **Traductions du pack** : le dossier `LANG/` du pack (nouveau, chargé entre `DATA/LANG` et `USERDATA/LANG`) contient ses noms de types, styles et champs (94 entrées déplacées de `DATA/LANG/en.json`) ; copié dans les exports « pack complet » et « minimal ».
- **Constat laissé tel quel (à discuter)** : nœud moteur `flux_texte` (clés `lore` / `regles`, libellés « Ambiance » / « Règles ») ; dossiers de bibliothèque `ILLUSTRATIONS` et `FONDS` ; extensions de fichier `.wqcard` / `.wqdeck` et dossier de cache `.wqcardmaker_cache` (« WQ » = Warhammer Quest) ; outils de migration V3.6 dans `tools/`.

## P6.G2a — Extensions de fichiers et rangement des outils

- **Fichiers** : les cartes s'écrivent en `.yacmcard`, les decks en `.yacmdeck` (le « WQ » de `.wqcard` / `.wqdeck` désignait Warhammer Quest). Les anciens `.wqcard` / `.wqdeck` restent lus partout (ouverture, glisser-déposer, projets, import de deck) et ne sont jamais renommés d'office. Un nom de carte déjà pris par une ancienne carte n'est pas réutilisé (`hache.wqcard` → la nouvelle devient `hache_2.yacmcard`). Constantes et aides dans `yacm_engine/fichiers.py` (`EXT_CARTE`, `EXT_DECK`, `cartes_dans`, `nom_libre`).
- **Menu Fichier → « Convertir le deck aux nouvelles extensions… »** : renomme les `.wqcard` du deck ouvert en `.yacmcard` et met à jour l'ordre du deck ; une carte dont le nouveau nom existe déjà est laissée telle quelle.
- Dossier de cache de l'interface : `.yacm_cache`. Decks d'exemple du pack renommés en `.yacmcard`.
- **Outils** : ceux qui sont propres à Warhammer Quest et à la V3.6 (`make_migration_table`, `migrate_v36`, `convert_styles_v36`, `p1_compare`, `p4_compare`) sont déplacés dans `tools/warhammer_v36/` avec un `LISEZMOI.txt` et un avertissement dans chaque script : **à ne pas inclure dans une release publique**. `tools/extension_hash.py` (générique) reste dans `tools/`.
- Test : `tests/test_extensions_fichiers.py`.

## P6.G2b — Nœud de texte à blocs libres

- **`flux_texte`** (« Blocs de texte ») : N blocs de texte riche déclarés par le **type du pack** (`"blocs": [{id, libelle, indice, hauteur, gras, italique, ratio}]` sur l'instance du graphe) ; sans déclaration, un seul bloc « texte ». Pour chaque bloc `<id>` : contenu `<instance>.<id>`, police `police_<id>`, taille `taille_<id>`, gras / italique de base `<id>_gras` / `<id>_italique`, rapport de taille `ratio_<id>`, état oui / option / non par bloc (`etats: {"<instance>.<id>": …}`), zone propre facultative `zone_<id>` (valeur de style ; le bloc coule alors seul dans cette zone ; pas de calque déplaçable pour l'instant). Les blocs sans zone propre coulent ensemble dans la zone commune (`zone`).
- **Moteur** : `nodes.expandre` développe la spécification d'un nœud à blocs (groupes `@contenu`, `@police`, `@taille`, `@reglages`) ; `Pack.node_of(instance)` donne le nœud d'une instance (avec ses blocs) et remplace `pack.nodes.get(inst["noeud"])` partout.
- **Pack Warhammer** : deux blocs `lore` (« Ambiance », gras + italique) et `regles` (« Règles », gras) dans les types `standard`, `evenement`, `piece` et `pouvoir` — **les clés existantes ne changent pas** (`flux.lore`, `flux.regles`, `flux.police_lore`, `flux.taille_regles`, `flux.lore_gras`…), donc aucune carte ni style à migrer ; rendu identique à la V3.6 (parité vérifiée).
- **Bibliothèque des fonds** : le dossier est déclaré par le pack (`bibliotheques.fonds` dans `pack.json`) ; le nœud `fond` ne connaît plus « FONDS » (bouton désactivé si le pack n'en déclare pas). Dossier des illustrations : inchangé.
- Pack 0.3.1. Le test `test_generique` couvre un pack factice à trois blocs (dont un à zone propre).
- Les archives livrées contiennent de nouveau `ref_v36` (tests de parité V3.6 possibles chez l'utilisateur).

## P6.E4e — Importeur XCF : monstres (+ molette protégée)

- **Molette** : un filtre d'événements (`GardeMolette`, `yacm_app/widgets.py`) empêche les listes déroulantes de changer de valeur à la molette ; la molette fait défiler la zone qui les contient. Test `tests/ui_molette.py`.
- **Profil « monstre »** de l'importeur (extension 0.3.2, pack 0.3.2) : fiches `MONSTRE_PRES` et événements avec monstre (`EVENT_DONJON_MONSTRE 1/2`), un ou plusieurs monstres (`MONO MONSTRE` / `MULTI MONSTRE`).
  - Style `monstre_parchemin` par défaut, `monstre_degrade` si le calque `FOND_DEGRADE_BLEU` est visible.
  - Lecture : titre (retours à la ligne gardés), règles (gras de base, intertitres soulignés sur leur ligne), 10 statistiques, pièces d'or (« VAUT / 100 / OR »), jets pour toucher (« 2 3 3 4… » ou « 4455666666 »), nom de chaque monstre des fiches multiples, illustrations.
  - **Contrôle des jets** : comparés à `tables/jets_pour_toucher.json` d'après le Combat. Identiques → jets calculés par le style. Différents → colonne « Jets pour toucher » de la fenêtre d'import avec deux choix, « Conserver l'importé » (défaut) / « Utiliser le calculé », et détail dans « Remarques ».
- Test : `tests/test_importeur_xcf.py` (section 4b).

## P6.E4e-bis — Ordre des illustrations de monstre et case à cocher par extension

- **Correctif** : sur une fiche de monstre, le dégradé inférieur était dessiné **par-dessus** l'illustration importée (qui devenait invisible). Le type `monstre` a maintenant sa propre `pile` : fond, dégradé, illustrations (dessous), cadre, textes, illustrations (dessus). Test dans `test_importeur_xcf`.
- **Case à cocher par extension** (Extensions › Gérer les extensions…) : cocher « Autoriser les extensions » n'active plus aucune extension, même livrée avec le pack. Chaque extension a sa case (décochée par défaut) : cocher l'active (avec la fenêtre d'autorisation si elle n'est pas déjà autorisée ; un refus la laisse décochée), décocher la désactive et la décharge de la mémoire. Nouvel état « Désactivée (case décochée) » ; entrée « Activer… » dans le menu Extensions. Les cases sont des réglages (elles survivent à « oublier les autorisations » ; retirer une autorisation ne les change pas). `Registre.extension_activee`, `Gestionnaire.activee / set_activee`.
- Pack 0.3.3.
- Parité V3.6 : seul écart voulu, illustration devant le dégradé inférieur (cas « objet » des styles à dégradé ignorés dans p4_compare).

## P6.E4f-prélude — Titre des fiches : retour à la ligne et coupure automatique

- **Titre de `fiche`** (monstres, bestiaire, trésors, équipements) : champ **multiligne** (Entrée = retour à la ligne forcé, qui désactive la coupure automatique) et **coupure automatique sur deux lignes** quand la police gagne au moins 15 %. Les types `standard`, `evenement`, `piece` et `pouvoir` utilisent les mêmes réglages.
- **Défaut du pack** : `pack.json › defauts` (`deux_lignes_auto`, `gain_deux_lignes`), lu par les instances `titre` via `$defauts.…` ; un type ou un style peut le redéfinir (valeur d'instance, ou `titre.gain_deux_lignes` dans un style).
- **Onglet Style › Tailles du texte** : case « Couper le titre sur deux lignes si utile » et champ « Gain de taille minimal pour couper » (en %, stocké en rapport : 15 % = 1,15). Nouveau widget générique `pourcentage` et option de widget `herite` : la valeur n'est enregistrée dans la carte que si elle diffère de celle du pack (sinon la carte suit le pack ou le style).
- Tests : `tests/test_titre_deux_lignes.py`, `tests/ui_titre_deux_lignes.py`. Pack 0.3.4.

## P6.E4f-bis — Importeur XCF : barre de progression

- **Lecture** des fichiers XCF dans un fil de travail (le lecteur et l'extraction n'utilisent pas Qt) : la fenêtre reste vivante, une barre « Lecture de … (k/n) » avance, « Annuler » garde les fichiers déjà lus.
- **Création des cartes** : barre « Carte i/n : titre » (le rendu reste dans le fil principal, la fenêtre est rafraîchie entre deux cartes) ; « Annuler » arrête l'import et garde les cartes déjà créées (annulable depuis l'Historique comme tout import).
- `conversion.importer(..., progression=None)` : rappel `progression(i, n, titre)`, False = arrêt. Extension 0.3.3 (empreinte du pack mise à jour). Test : section 4c de `test_importeur_xcf`.

## P6.E4f / E4g — Importeur XCF : bestiaire et sorts

- **Bestiaire** (profil `bestiaire`) : même structure de calques que les monstres ; ce qui le distingue est le groupe numéroté **visible** sous `NIVEAU › RENCONTRE_MONSTRES` (calque « 9 » = niveau 9, de 1 à 10) → `niveau.niveau`. Styles `bestiaire_parchemin` / `bestiaire_degrade` (selon `FOND_DEGRADE_BLEU`), même contrôle des jets pour toucher et même colonne « Jets pour toucher » que les monstres. Le nom du fichier (`13_PART_1`, `14-15-16`…) n'est pas utilisé : une carte par XCF. Les cartes « passage de niveau » (calque `PASSAGE_DE_NIVEAU`) ne sont pas reconnues.
- **Correctif** : le type `bestiaire` avait sa propre `pile` où le dégradé inférieur passait encore devant les illustrations ; corrigé comme pour `monstre` (fond, dégradé, illustrations dessous, cadre…).
- **Sorts** (profil `sort`, style `pouvoir_parchemin`, type `pouvoir`) : famille = groupe `TYPE …` visible (soins / attaque / défense / spécial → `type.choix`), niveau = calque visible du groupe `NIVEAU` (1 à 12 → `niveau.choix`), titre (retours à la ligne gardés), corps → ambiance (passage italique du début) + règles. Canevas 768×1152 sans fond perdu géré. Les dos (`BACK`) restent reportés.
- `nettoyer_corps` : une ligne qui commence par un intitulé souligné (« Cible : », « Durée : ») garde son saut de ligne.
- Extension 0.4.0, pack 0.3.5. Tests : sections 4d et 4e de `test_importeur_xcf`.

## P6.E4g-bis — Police du titre, tri naturel

- **Police du titre** : le lecteur XCF décode la table de polices de GIMP 3 (`markupfont "font135" … (family "CasablancaAntique")`) et les noms GIMP 2.10 (« CasablancaAntique Regular 67 » → famille « CasablancaAntique »). L'importeur compare la police du titre à celle du style : identique → rien ; différente et disponible dans le pack (ou installée sur le système) → `titre.police` de la carte ; absente → avertissement « Police du titre … absente du pack » (colonne Remarques), police du style conservée.
- **Sorts** : le style `pouvoir_parchemin` et le titre du type `pouvoir` utilisent `CasablancaAntique` par défaut (police fournie par le pack).
- **Fenêtre d'import** : les fichiers de chaque ajout sont triés dans l'ordre naturel (1-1, 1-2, 2-1, …, 10-1, 11-1) ; cet ordre est celui de la création des cartes.
- Extension 0.4.1, pack 0.3.6.
- Parité V3.6 : second écart voulu, le titre des sorts en CasablancaAntique (le test de styles neutralise cette police pour `pouvoir_parchemin`).

## P6.E4h — Pièces de donjon (couloir, salle du donjon, pièce d'objectif)

- **Profil `piece`** : reconnu par le groupe `BANDEAU` (sous-groupes `COULOIR` / `DONJON` / `OBJECTIF`) et `MODIFIABLE`. Le style (`piece_couloir`, `piece_donjon`, `piece_objectif`) est celui du sous-groupe de bandeau visible. Titre = calque texte du titre dans `MODIFIABLE` ; corps = texte le plus long (ambiance italique puis règles) ; illustration = calques image visibles de `MODIFIABLE`, `ILLUSTRATIONS_BASE`, `PIECE OBJECTIF`, `COULOIRS`, `SALLE_DONJON`.
- **Échelle** : un XCF de 1024×1536 (sans fond perdu) est converti à ×0,75 vers la carte 768×1152 (`facteur_xcf`). L'illustration est **copiée dans le deck** (PNG réduit à l'échelle de la carte, objet à l'échelle 1) ; pas de contour pour les pièces.
- **Texte vertical « Placez la porte sur une des 3 positions »** : importé, s'il est visible, comme un encart de texte libre (objet « texte », rotation −90°, au-dessus). Il se déplace, se tourne ou se supprime comme tout encart ajouté à la main (le fonctionnement d'ajout d'un encart est inchangé).
- **Exemplaires** : `1-2-3-4.xcf`, `5-6-7.xcf`, `9-10-11.xcf` créent une carte identique par numéro (`couloir_1` … `couloir_4`). Il n'y a pas de champ « quantité » dans YACM.
- **Calques recouverts (toutes familles)** : un calque image dont au moins 98 % des pixels visibles sont cachés par des pixels opaques placés au-dessus est ignoré et signalé dans « Remarques » (ex. 19 et 20 : couloir sous la pièce d'objectif).
- **Écart voulu avec la V3.6** : `taille_max` du titre des pièces portée de 64 à 90 px (zone de 110 px).
- Extension 0.5.0, pack 0.3.7. Tests : section 4g de `test_importeur_xcf`.

## P6.E4h-bis — Molette

- `GardeMolette` : la molette ne change un champ numérique ou un curseur qu'après un **clic sur ce champ** (le focus seul ne suffit pas : il peut venir de Tab, de l'activation de la fenêtre ou du programme), tant qu'il garde le focus et que le curseur est dessus. Le curseur peut sortir sans que le champ perde le focus clavier ; en y revenant, il faut recliquer pour que la molette agisse. Sinon le panneau qui le contient défile. Les listes déroulantes restent insensibles à la molette.
- La molette ne donne plus le focus au champ survolé (politique de focus `WheelFocus` de Qt remplacée par `StrongFocus` pour champs numériques, curseurs et listes).
- Mode debug : chaque molette acceptée par un champ est consignée dans le journal (`molette acceptée : QSpinBox …`) pour retrouver un comportement inattendu. Test : `tests/ui_molette.py` (vrais clics, sortie du curseur, focus clavier).

## P6.E4i — Importeur XCF : fiabilité (suite de l'audit du 09/11)

- **Numéros du nom de fichier (tous les types)** : `12-65.xcf` crée les cartes 12 et 65 (`titre_12`, `titre_65`), `1-2-3-4.xcf` quatre cartes ; `14.xcf`, `1-1.xcf`, `13_PART_1.xcf`, `0001_HOMME.xcf` : une seule. Case de la fenêtre « Une carte par numéro du nom de fichier » (cochée par défaut).
- **Fichiers déjà importés** : la carte garde l'origine de l'import (clé `import` : nom et empreinte SHA-1 du XCF). Réajouté, le fichier apparaît décoché avec « DÉJÀ IMPORTÉ (cartes …) ».
- **Cartes à vérifier** : donnée obligatoire introuvable (titre, texte, niveau d'un sort, type de pièce, illustration d'une pièce…) → ligne décochée par défaut, « À VÉRIFIER » dans Remarques. Le choix de l'utilisateur (case cochée ou non) survit au rafraîchissement de la liste.
- **Texte visible non importé** : tout calque texte visible placé directement dans `MODIFIABLE…` dont le texte n'est retrouvé nulle part dans la carte est signalé (« Texte visible non importé : … »). Vérifié sans faux positif sur les XCF réels.
- **Police du calque** : la police définie pour tout le calque texte (attribut `font` du parasite GIMP) est lue quand le balisage n'en donne pas.
- **Balises** : `<b> <i> <u>` toujours bien imbriquées ; un texte qui contient lui-même « <b> » ou « &lt; » est protégé (aller-retour exact avec le moteur).
- **Noms de fichiers** : un seul algorithme (`yacm_engine.fichiers.nom_sur`) pour decks, cartes et images : 60 caractères au plus, noms réservés de Windows évités (`con_`, `nul_`, `com1_`…).
- **Dossier** : « Ajouter un dossier… » parcourt les sous-dossiers et accepte `.xcf` / `.XCF`.
- Extension 0.6.0, pack 0.3.8. Tests : section 4h de `test_importeur_xcf`, 4b de `ui_importeur_xcf`.

## P6.E4j — Robustesse de l'application (lot 2 de l'audit du 09/11)

- **Verrou d'instance** : `USERDATA/instance.lock` (QLockFile, repris tout seul si le processus est mort). Une seconde instance lancée sur le même dossier ne purge plus `USERDATA/TEMP` (elle effaçait la session ouverte dans la première) et n'écrit aucune sauvegarde de secours.
- **Sauvegarde de secours** (`yacm_app/secours.py`) : toutes les 30 s, si la carte ouverte est modifiée et non enregistrée, copie atomique dans `USERDATA/RECUPERATION/carte.json` (contenu synchronisé sur le disque). Effacée dès que la carte est enregistrée et à la fermeture normale.
- **Récupération** : si la copie existe au démarrage (arrêt anormal), YACM propose de rouvrir la carte (deck d'origine rouvert s'il existe, carte marquée « modifiée » : à enregistrer). Répondre « Non » efface la copie.
- **Journal debug** : `debug.log` tourne à 5 Mo (`debug.log.1`, `debug.log.2`), pendant la session et au démarrage ; trois fichiers au plus.
- **Objet libre mal formé** (sans `x`/`y`, fichier édité à la main) : seul cet objet est ignoré, avec un avertissement ; les autres sont dessinés.
- **Écritures** : les fichiers `.yacmcard` / `.yacmdeck` sont synchronisés sur le disque avant le remplacement atomique.
- Test : `tests/ui_secours.py`.

## P6.E4k — Tests et nettoyage (lot 3 de l'audit du 09/11)

- **Lecteur XCF** : les pixels décodés d'un calque sont gardés en cache (la reconnaissance relit plusieurs fois les mêmes calques ; cache borné à 96 Mo) ; un calque dont l'en-tête annonce plus de 64 millions de pixels est refusé proprement (pas d'allocation géante). Correction d'une référence à un nom indéfini (code mort) dans `echapper_texte`.
- **Tests** : les deux assertions neutralisées par `or True` sont réelles (pixels opaques de l'illustration conservés à l'identique ; couches du pack) ; imports inutilisés retirés de l'application, de l'outil `p1_compare` et des tests (pyflakes propre) ; `tests/test_lot3.py` : cache, plafond, noms réservés et chemin le plus long simulé façon Windows (< 260 caractères).
- `_wheel_scaled` annoté `@Slot(str, float)` (plus d'avertissement PySide au démarrage).
- Extension 0.6.1, pack 0.3.9.

## P6.E4l — Correctif : numéros de fichier avec suffixe

- `52-53-54_PART_3.xcf` crée maintenant les cartes 52, 53 et 54 (avant : une seule carte, car tout suffixe faisait rejeter le nom). Règle : le nom commence par au moins deux numéros différents reliés par « - », éventuellement suivis d'un séparateur (`_` ou espace) et d'un suffixe libre.
- **Noms des cartes** : avec suffixe, le nom suit le fichier (`52_part_3`, `53_part_3`, `54_part_3`) ; sans suffixe, titre + numéro comme avant (`couloir_1`, `gobelin_12`). `13_PART_1.xcf` (un seul numéro) reste une carte unique.
- Les cartes de pouvoir (nom `NIVEAU-NUMERO`) se traitent comme avant en décochant « Une carte par numéro du nom de fichier ».
- Extension 0.6.2, pack 0.3.10. Test : section 4h de `test_importeur_xcf`.

## P6.E4n — Correctif : texte qui saute des lignes autour d'une image à droite
- **Bug** : une image à contour collée au bord droit, mais étroite par endroits (crochet d'un pendentif, anneau), faisait sauter des lignes de texte là où elle s'amincit : la décision « image au milieu » (lignes passant dessous) était prise ligne par ligne, avec 120 px de chaque côté. À gauche, l'espace était toujours trop petit d'un côté : aucun problème.
- **Correction** : la décision se prend sur la silhouette entière (`ArtMask.au_milieu`). Une image collée à un bord fait toujours couler le texte de l'autre côté, en suivant son contour ; une image réellement au milieu garde le comportement d'avant. L'importeur utilise la même règle pour calculer la marge de contour (extension 0.6.3, pack 0.3.11).
- Test : `tests/test_flux_contour.py` (reproduit le bug avec l'ancienne règle).

## P6.E4o — Grande image au milieu : le texte peut couler à côté
- **Cas** : une grande image (épée de « Perce-cœur ») qui laisse 120 px de chaque côté faisait passer tout le texte dessous ; le texte, rétréci jusqu'à la taille minimale, débordait encore sur la pastille et le pied.
- **Règle** : le nœud `flux_texte` cherche d'abord la plus grande taille pour laquelle le texte tient avec le mode habituel (lignes sous l'image). Si une image « au milieu » est en cause, il cherche aussi la plus grande taille pour laquelle le texte tient en coulant à côté de l'image (côté le plus large de la silhouette entière, contour suivi). Ce second mode n'est retenu que si le premier ne tient à aucune taille, ou s'il permet une taille au moins 15 % plus grande (`GAIN_COTE`). Sinon le mode habituel est gardé : petit objet comme l'anneau, parité V3.6 inchangée.
- Test : `tests/test_flux_contour.py` (option `cote=True` de `layout_flow`).

## P6.E4p — Mode de contour par image (test de concept validé le 11/11, fusionné)
- Onglet Calques, réglage **Contour** par image (actif quand « Le texte contourne cet objet » est coché) : **Auto** (comportement de E4o, rien dans le fichier), **Texte dessous**, **Texte à côté (côté auto)**, **Texte à gauche**, **Texte à droite**, **Texte des deux côtés**. Enregistré dans l'objet (`contour_mode`).
- **Chaque image pose ses propres restrictions** : une silhouette, un mode et une marge par image (`MaskSet`) ; pour chaque ligne, la mise en page calcule les intervalles libres en combinant les restrictions de toutes les images. « Deux côtés » remplit la ligne à gauche de l'image puis continue à droite (ordre de lecture conservé).
- Avec un mode choisi à la main, une colonne étroite est acceptée (largeur minimale ramenée à 160 px au lieu de celle du type, 300 à 340 px).
- Tests : `tests/test_contour_modes.py`, `tests/ui_contour_mode.py`.

## P6.G1 — Généricité : nettoyage (audit du 11/11, lot G1)
- **Format de pack obligatoire** : un `pack.json` sans `format` (ou invalide) est signalé comme erreur claire ; le moteur n'hérite plus du format du pack Warhammer Quest (secours neutre 800×800 pour ne pas planter).
- **Police de repli unique** : `POLICE_REPLI` (moteur) et `Pack.police_defaut` remplacent quatre « Arial » dispersés.
- **Objets créés selon le format** : position, marge et taille par défaut d'une image ou d'un encart de texte sont des fractions du format de la carte (valeurs identiques sur 768×1152). Sur une petite carte (63×88), l'image n'est plus placée hors de la carte.
- Commentaire du moteur sans référence à un jeu.
- Test : `tests/test_g1.py` (utilise le pack de preuve `tests/packs_preuve/cartes_classiques`, `tests/test_pack_preuve.py`).

## P6.G2 — Généricité : seuils de mise en page (audit du 11/11, lot G2)
- Les seuils de la mise en page du texte autour des images (« image au milieu » : 120 px libres de chaque côté ; largeur minimale d'une ligne : 150 px ; colonne minimale en mode de contour choisi à la main : 160 px) sont désormais des **fractions de la largeur de la carte** : identiques sur 768 px, proportionnels sur un autre format. Le gain minimal du texte « à côté » (1,15) est aussi un seuil réglable.
- Un pack peut les fixer en pixels dans `pack.json` : `"defauts": {"mise_en_page": {"milieu_min": 120, "ligne_min": 150, "colonne_min": 160, "gain_cote": 1.15}}` (toute clé absente ou invalide garde la valeur proportionnelle).
- Nouveau réglage de pack `"defauts": {"compter_jambages": true}` (vrai par défaut) : les jambages (j, g, p, q, y) comptent dans la hauteur ajustée du texte. Avant, c'était un drapeau interne nommé d'après la V3.6 ; les outils de comparaison V3.6 le désactivent après le chargement du pack.
- Nœuds : `flux_texte` et `regles_monstre` lisent les seuils via `c.seuils()` ; `layout_flow(..., seuils=)`. Sans `seuils`, les valeurs en pixels d'origine s'appliquent (extensions existantes).
- Test : `tests/test_g2.py` ; parité V3.6 inchangée (p1_compare, p4_compare).

## P6.G3 — Généricité : profils d'export de planche (audit du 11/11, lot G3)
- La case « Réduire automatiquement pour TTS (8064 px) » devient une liste **Profil d'export** dans la fenêtre d'export. Deux profils sont fournis : **Libre (sans limite)** et **Tabletop Simulator** (8064 px, 7 lignes × 10 colonnes, grille 7×10, fond noir) ; WHQ garde donc exactement son comportement par défaut.
- Un pack peut ajouter ou remplacer des profils dans `pack.json` : `"export": {"profil_defaut": "impression", "profils": [{"id", "nom", "max_px"?, "max_lignes"?, "max_colonnes"?, "grille"?, "fond"?, "aide"?}]}`. Choisir un profil dans la liste applique sa grille et son fond ; l'ouverture de la fenêtre ne modifie pas les réglages du deck.
- Le deck enregistre `grille.profil` (et continue d'écrire `limite_tts` pour les versions antérieures) ; un deck ancien sans `profil` garde son réglage « limite TTS », sinon le profil par défaut du pack.
- Avertissements et récapitulatifs sans « TTS » en dur : limites et aide viennent du profil. `sheet_plan` accepte un profil (ou l'ancien booléen) et renvoie `hors_limites` (ancien `hors_tts`).
- Le pack de preuve déclare un profil « Impression (planches de 3 × 3) » par défaut.
- Test : `tests/test_g3.py`.

## P6.G7 — Généricité : sorties liables et `{style}` dans les noms de séries (audit du 11/11, lot G7)
Trois capacités découvertes en écrivant le pack de preuve (cartes à jouer), sans effet sur WHQ :
- **`texte_ajuste` publie sa sortie `texte`** : une autre instance peut reprendre le texte d'un champ (`"texte": {"lien": ["rang", "texte"]}`), par exemple un rang répété dans un autre coin. La sortie existe même si le nœud est caché.
- **`image_choix` publie sa sortie `valeur`** (valeur de l'option retenue), à brancher sur un nœud `choisir` : image de coin, couleur du texte, etc. selon le choix.
- **Un lien déclaré par le type l'emporte sur une valeur de carte** pour la même entrée (jusqu'ici la valeur de carte gagnait, ce qui aurait figé un champ lié).
- **`{style}` et `{style_id}`** (style de la carte modèle) utilisables dans `nom_carte` et `fichier` d'une série ; une variable du type du même nom garde la priorité. `plan_series(..., card=)`.
- Le pack de preuve passe à un seul style : la couleur est un choix de la carte (`image_choix`), la série génère les 52 cartes d'un coup (`A coeur` … `K trefle`, fichiers `A_coeur` …).
- Reste à discuter : la rotation d'un nœud ou d'un objet texte (rang tête en bas).
- Test : `tests/test_g7.py`.

## P6.G8 — Audit de généricité, passes 4 et 5
- **Correctif** : un pack sans `defauts.police` (ou sans `deux_lignes_auto` / `gain_deux_lignes`) faisait échouer les nœuds de texte (texte non dessiné, erreur au journal). Les jetons `$defauts.x` absents prennent maintenant la valeur du moteur ; `make_font(None)` retombe sur la police de repli.
- **Documentation** : nouveau guide `docs/ecrire_un_pack.md` (suit le pack de preuve) ; `SPEC_V4_WORKFLOW.md` §7 réécrite (elle décrivait des clés et des fonctions jamais réalisées) ; README mis à jour.
- Test : `tests/test_pack_robuste.py` (8 packs incomplets : rendu sans avertissement, fenêtre principale).
- Rapport complet : `claude/audit_genericite_2026-11-11.md` (passes 1 à 5, constats F1 à F5 restants).

## P6.E4q — Les encarts de texte évitent les images
- **Cas** : le texte d'un encart ajouté à la main (onglet Calques) était mis en page sans aucun obstacle ; il passait par-dessus les images dont la case « Le texte contourne cet objet » était cochée (seule la zone de texte du type de carte les contournait).
- **Nouvelle case** sur l'encart : **« Le texte évite les images »**, décochée par défaut (rien dans le fichier : les cartes existantes ne changent pas ; clé `evite` dans l'objet quand elle est cochée). L'encart reste figé, libre à déplacer et à orienter comme une image ; son texte s'écarte des images (et des autres encarts) dont la case « contourne » est cochée, avec leur marge et leur mode de contour (dessous, côté, gauche, droite, deux côtés).
- Encart tourné : les silhouettes sont ramenées dans son repère. La taille automatique cherche la plus grande taille qui tient dans les espaces libres ; sans place, l'avertissement « le texte déborde de l'encart » apparaît. Avec obstacles, le texte n'est plus centré verticalement (les lignes suivent les espaces libres).
- Moteur : `draw_object(..., objets, largeur_carte)`.
- Tests : `tests/test_encart_evite.py`, `tests/ui_encart_evite.py`.

## P6.E4r — Rotation des champs déverrouillés
- **Besoin** : un champ déverrouillé se déplaçait et se redimensionnait, mais ne pouvait pas tourner comme les objets libres.
- **Moteur** : un nœud déclare `"calque": {"rotation": "rotation"}` sur sa zone et une entrée `rotation` (nombre, catégorie « placement », donc gérée par le style). `Ctx.rotation()` lit l'angle, `Ctx.tourne(cx, cy)` fait pivoter le dessin autour du centre du champ (sans effet à 0°). Le calque de `uimodel.calques` expose la clé `rotation`.
- **Nœuds concernés** : `texte_ajuste` (générique), et pour Warhammer Quest `restriction_classe` et `piece_or` (pack 0.3.12). `flux_texte` et `regles_monstre` restent sans rotation (leur texte coule autour des images).
- **Interface** : poignée de rotation sur le canvas, champ numérique et boutons ±90°, actifs seulement si le champ est déverrouillé. 0° n'écrit rien dans le fichier ; « Remettre à la position du style » remet aussi l'angle.
- Test : `tests/test_rotation_champs.py` (le style du pack de preuve fournit désormais les zones).

## P6.U1 — Menu Fichier allégé et « Enregistrer le projet »
- **Vocabulaire** : « projet » = ce qu'on garde dans sa bibliothèque ; « deck » = le fichier `.yacmdeck` qui sort du programme. Titre de fenêtre, infobulles et messages d'enregistrement alignés.
- **Un seul bouton Enregistrer** : « Enregistrer le projet » (Ctrl+S) remplace « Enregistrer dans le deck » et « Enregistrer le deck ». Il écrit la carte en cours et le projet ; un projet temporaire propose toujours l'import.
- **Menu Fichier en trois blocs** : ouvrir (Récents, Bibliothèque, Ouvrir un fichier, Fermer) ; enregistrer (projet, copie de la carte, deck dans un fichier — provisoire jusqu'au lot U2) ; **Avancé** (ancien deck V3, convertir les extensions, changer de pack, autorisations de code, installer le pack). « Dupliquer la carte » quitte le menu (Ctrl+D et menu de la galerie).
- Test : `tests/ui_menu_fichier.py`. **À suivre (U2)** : « Enregistrer sous… » (carte ou projet, minimal ou complet) avec bouton à flèche.

## P6.U2 — « Enregistrer sous… »
- **Barre d'outils inchangée** (comme U1) : pas de bouton dédié. **Fichier › Enregistrer sous…** (Ctrl+Shift+S) remplace les deux entrées provisoires de U1.
- **Une seule fenêtre** : « Que voulez-vous enregistrer ? » — la carte en cours seule (`.yacmcard`) ou tout le projet (`.yacmdeck`, grisé sans projet ouvert) — puis « Minimal (par défaut) » (cartes, images utilisées, types/styles/polices nécessaires) ou « Complet » (tout le pack), chacun avec sa description. Les deux choix sont retenus (`enregistrer_sous`, `embarque` dans `config.json`).
- Le projet n'est jamais modifié par cette action (un projet temporaire reste temporaire).
- Test : `tests/ui_enregistrer_sous.py`.

## P6.P1 — Cartes « passage de niveau » (lot 1 : type et rendu)
- **Nouveau type** `passage_niveau` du pack Warhammer Quest (0.3.13), rangé dans « Nouvelle carte › Fiche de bestiaire » avec deux styles : **Passage de niveau** (titre « DONJON PLUS PROFOND… », ligne « Piochez une Carte Monstre de Niveau N+1 ») et **Relancer sur le même niveau** (titre « Relancez sur cette table », sans ligne).
- **Illustration** : un objet libre ordinaire (déplaçable, redimensionnable, tournable) posé sous un cadre noir à fenêtre arrondie (`FONDS/passage_cadre.png`, disque M compris), avec une marge noire de 10 px autour de la fenêtre comme dans les fichiers d'origine. La carte elle-même n'est pas arrondie.
- **Titre** : liste (« DONJON PLUS PROFOND… », « Relancez sur cette table ») ou texte libre. **Ligne** : niveau suivant (N+1, borné à 10), même niveau (N), texte libre ou aucune ligne. Pastille de niveau avec les couleurs du bestiaire.
- **Moteur** : nœud générique `texte_choix` (liste déroulante + texte libre + `{n}`, `{n+1}`, `{n-1}`) ; clé de type `menu` (variantes rangées dans le sous-menu d'un autre type). `pastille_niveau` expose maintenant sa sortie `niveau`.
- Test : `tests/test_passage_niveau.py`. **À suivre (lot 2)** : importeur XCF (calque `PASSAGE_DE_NIVEAU`).

## P6.P2 — Cartes « passage de niveau » (lot 2 : importeur XCF)
- **Extension Importeur XCF 0.6.4** (pack 0.3.14) : nouveau gabarit `passage` reconnu par le groupe visible `PASSAGE_DE_NIVEAU`. Niveau lu sur le groupe numéroté visible (« 4 » ou « 4 #1 »), titre et ligne lus dans les calques texte du bandeau (réparties ou non sur plusieurs calques) et rapprochés des choix de la liste ; sinon texte libre avec avertissement. Style « Relancer sur le même niveau » quand le titre est « Relancez sur cette table ».
- **Illustration** : le calque image visible, opaque au centre de la carte (les cadres à fenêtre transparente sont écartés), devient un objet libre sous le cadre, sans contour de texte. Nom de la carte : « Passage de niveau N carte NUMÉRO ».
- Contrôles : niveau, titre ou illustration introuvables = carte « à vérifier ». Vérifié sur les six XCF d'exemple (écart moyen de 2 à 7 sur 255 avec les PNG d'origine, hors texte).
- Docs : `docs/calques_requis.md`. Test : section 4f de `tests/test_importeur_xcf.py`.

## P6.D1 — Dos de sorts
- **Quatre styles** du type « Dos de carte (SIMPLE) », groupe « Dos de carte » : Sort — Attaque (rouge), Défense (bleu), Soins (vert), Spécial (blanc). Fond noir, « SORT » en haut (titre) et retourné en bas (sous-titre tourné de 180° grâce à la rotation des champs), police Caslon Antique, couleur selon la famille.
- **La roue des vents de magie est un objet libre** fourni par le style (`ILLUSTRATIONS/roue_sorts.png`, centrée) : verrouillée au départ, déplaçable, redimensionnable et tournable une fois déverrouillée, image remplaçable par « Changer l'image ». Changer de famille conserve l'illustration choisie.
- **Moteur** : un style peut fournir des objets libres (clé `objets`), copiés dans chaque nouvelle carte créée depuis ce style.
- Les exemples fournis étaient des PNG (768×1146), sans XCF : la roue en est extraite et recentrée sur une carte de 768×1152. Aucun importeur nécessaire.
- Test : `tests/test_dos_sorts.py`. **À suivre** : dos des autres cartes (`BACK`, `BACK-EVENT-DONJON`).

## P6.I1 — Impression (lot 1 : tailles physiques et fond perdu)
- **Nouveau module `yacm_engine/impression.py`** (sans rien de propre à un jeu) : plan physique d'une carte (coupe, fond perdu, total en px et en mm, déformation éventuelle), rendu vectoriel à la résolution voulue (300 dpi par défaut, 600 possible, sans agrandissement), et **fond perdu calculé depuis les bords de la carte**.
- **Fond perdu d'une seule couleur unie** (jamais un prolongement de la carte) : moyenne des couleurs médianes du bord haut et du bord bas (Événement Donjon : noir, Événement Simple : #3f3124). Un médaillon qui touche le bord ne la fausse pas. Une couleur peut aussi être imposée.
- Dos fournis en PNG : amenés à la taille de la carte sans déformation (couvrir + rognage centré).
- `pack.json` : `export.impression {taille_mm, fond_perdu_mm, dpi}` (WHQ : 60×90 mm, 5 mm, 300 dpi → 70×100 mm avec fond perdu). Tout est modifiable à l'export.
- Test : `tests/test_impression.py`. **À suivre** : sources de dos et appariement, PDF imprimeur et A4 maison, fenêtre « Export impression », aperçus.

## P6.I2 — Impression (lot 2 : dos, appariement, quantités)
- **Nouveau module `yacm_app/dos_impression.py`** (pas encore d'interface) : sources de dos = un projet (ordre du deck, projet actif ou autre), un dossier de PNG (ordre alphabétique naturel : dos2 avant dos10) ou « Sans dos ».
- **Appariement proposé** : aucun dos → sans dos ; un seul dos → pour toutes les cartes ; autant de dos que de cartes → par ordre ; sinon premier dos partout, à corriger dans le tableau.
- **Quantités par carte** (1 par défaut, 0 permis) enregistrées dans le deck (`impression.quantites`) ; `sequence` fabrique la liste de tirage (cartes décochées omises, quantités répétées).
- **Image de dos** : une carte est rendue comme un recto, un PNG est amené à la taille de la carte sans déformation ; même fond perdu et mêmes dimensions que le recto.
- Test : `tests/test_dos_impression.py`. **À suivre** : PDF imprimeur et A4 maison, fenêtre « Export impression » avec le tableau, aperçus.

## P6.I3 — Impression (lot 3 : PDF imprimeur et feuilles A4)
- **Nouveau module `yacm_engine/mise_en_page.py`** (pas encore d'interface) : écriture du PDF avec QPdfWriter (images compressées : environ 1 Mo pour une feuille de 3 cartes).
- **Format « imprimeur »** : une carte (fond perdu compris, 70×100 mm) par page, Recto 1 – Verso 1 – Recto 2 – Verso 2… Si aucune carte n'a de dos : rectos seuls. Si seules certaines en ont, une page blanche garde la parité recto/verso.
- **Format « feuille »** (A4 par défaut, autres standards ou taille libre) : cartes jointives, orientation choisie automatiquement pour en placer le plus (A4 paysage : 4×2 = 8 cartes avec 5 mm de marge et 5 mm de fond perdu), grille centrée. Une page de rectos puis une page de versos **en miroir** (1-2-3 / 3-2-1), selon l'axe de retournement : par le bord long ou le bord court (`axe_depuis_bord`).
- **Repères de coupe** : tirets juste à l'extérieur de la ligne de coupe, noirs ou blancs selon le fond sur lequel ils tombent ; posés sur les rectos seulement ; désactivés par défaut pour l'imprimeur, activés pour la feuille.
- **Calage du verso** : décalage X/Y en mm, 0 par défaut.
- Test : `tests/test_mise_en_page.py`. **À suivre** : fenêtre « Export impression » (réglages, tableau des dos et quantités, aperçu), aperçus des autres exports.

## P6.I4 — Impression (lot 4 : fenêtre « Export impression »)
- **Bouton « Exporter » = un seul menu** : « Cartes et planches (PNG, Tabletop Simulator)… » (Ctrl+E, inchangé) et « Impression (PDF)… » (Ctrl+Shift+E).
- **Nouvelle fenêtre `yacm_app/dialog_impression.py`** : format (imprimeur ou feuilles), projet des rectos (actif par défaut), source des dos (sans dos, cartes d'un projet, dossier de PNG), carte coupée, fond perdu, résolution (150/300/600), couleur du fond perdu (automatique ou imposée), papier (A4, A3, A5, Lettre, Légal ou taille libre), marge de l'imprimante, orientation, bord de retournement, repères de coupe (cochés d'office pour les feuilles seulement), calage du verso X/Y.
- **Aperçu en direct** page par page (rectos puis versos en miroir), résumé (nombre de pages, cartes par feuille), avertissement si les proportions sont modifiées ou si la carte ne tient pas sur la page.
- **Tableau** : miniature, nom, dos (liste avec « Sans dos »), case Inclure, quantité par carte. L'appariement est proposé automatiquement, avec un message quand il faut choisir à la main. Les quantités sont enregistrées dans le deck, les réglages mémorisés d'une fois sur l'autre.
- Tests : `tests/ui_impression.py`. **À suivre** : aperçu dans la fenêtre d'export des PNG / planches (TTS), puis mise à jour du README.

### P6.I4b (retours)
- **Le projet ouvert est choisi d'office** pour les rectos (et proposé en premier pour les dos), même quand il s'agit d'un fichier ou d'un deck temporaire qui n'est pas dans la bibliothèque.
- **Un fichier `.yacmdeck` peut servir de source** pour les rectos comme pour les dos (entrée « Un fichier .yacmdeck… » des deux listes) : il est lu dans un dossier temporaire, sans ouvrir de session ni toucher au projet ouvert, et supprimé à la fermeture de la fenêtre. Son pack doit être le pack actif.
- Les images embarquées dans un autre projet ou dans un fichier sont désormais retrouvées au rendu (couches de ressources des rectos et des dos). Les quantités d'un deck lu depuis un fichier ne sont pas enregistrées.

## P6.D2 — Dos de trésor et dos de bestiaire (type, styles, importeur XCF)
- **Nouveau type « Dos de carte (TRÉSOR) »** (`dos_tresor`, hérite de `dos_simple`) : titre, salle, ligne 3 facultative, valeur D et coffre. Il garde la série D11 à D66 comme les autres dos de valeur. Deux styles : **Salle du donjon (bleu)**, avec ligne 3 « OBJETS MAGIQUES », et **Salle d'objectif (rouge)**. Dégradés du pack (Or vif, Bleu, Rouge), Garamond. Le **coffre est une image libre fournie par le style** : verrouillée au départ, déplaçable, redimensionnable et remplaçable une fois déverrouillée. Calé sur les XCF fournis à 1-2 px près.
- **Importeur XCF, deux nouveaux gabarits** :
  - `dos_tresor` (fichiers `GLOBAL`, `11` à `14`…) : style Donjon ou Objectif d'après le groupe visible, titre, salle, ligne 3, valeur D (aucune visible = valeur désactivée). Le coffre du XCF est comparé à celui du style : identique, on garde le coffre verrouillé du style ; différent, l'image du XCF le remplace, position conservée. Une carte par fichier.
  - `dos_valeur` (`BACK.xcf`) : titre, sous-titre, valeur D, partie, niveau lus dans les groupes visibles ; style Catacombes ou Donjon.
- **Style `dos_valeur_catacombes` recalé sur `BACK.xcf`** (1014×1534 ramené à 768×1152) : tailles du titre, de la valeur D et du niveau, positions de la valeur, de la partie et du niveau. Les textes tombent à 1-4 px de ceux du XCF.
- Moteur : une extraction peut demander que ses illustrations remplacent les images libres du style (`remplace_objets`). Extension 0.6.5, pack 0.3.18.
- Tests : section 4g de `tests/test_importeur_xcf.py` (XCF fabriqués). **À suivre** : dos des événements de donjon (`BACK-EVENT-DONJON`).

## P6.U3 — Dégradés et couleurs personnalisés
- **Un dégradé du pack n'est plus jamais écrasé.** « Modifier ce dégradé… » ouvre une copie nommée « … (perso) » et n'enregistre rien d'office (case « Enregistrer dans mes dégradés » décochée) ; « Nouveau dégradé… » enregistre d'office. Si tu modifies l'un de *tes* dégradés, l'éditeur propose de le remplacer ou d'en créer un nouveau.
- **Identifiants générés** : nom donné par l'utilisateur, tiret, court identifiant unique (`mon_or-925f15`). Deux dégradés du même nom coexistent.
- **Menu en trois sections** : « Dégradés du pack », « Mes dégradés », « Dégradés de ce fichier ». Clic droit sur l'un des tiens : Modifier, Renommer, Supprimer (les cartes qui l'utilisent ne changent pas). Ceux du pack ne peuvent être ni modifiés ni supprimés.
- **Réparation automatique** : un ancien fichier perso qui portait l'identifiant d'un dégradé du pack ne le masque plus. Il apparaît dans « Mes dégradés » sous le nom « … (perso) », et l'original est de retour.
- **Les dégradés voyagent** : le projet ouvert garde une copie des tiens qu'il utilise (`ressources/degrades`) ; l'export minimal emporte ceux utilisés par les cartes, l'export complet tous. Ouverts chez quelqu'un d'autre, ils apparaissent sous « Dégradés de ce fichier ».
- **Couleurs unies : Favoris et Récentes** (30 couleurs chacune, dans le menu des couleurs). Clic = appliquer ; clic droit = ajouter aux favoris ou retirer ; les favoris sont entourés d'or. Toute couleur unie choisie passe en tête des récentes (sans doublon). Mémorisées dans les réglages de l'utilisateur.
- Tests : `tests/ui_degrades.py`.

## P6.R1 — Renommer les cartes, identifiant et nom d'export
- Chaque carte porte deux champs facultatifs à la racine : `nom` (libellé libre, affiché dans la galerie à la place du titre ; sans nom, le titre) et `id` (6 caractères a-z 0-9, créé une fois). Le fichier de la carte et sa place dans `deck.json` ne bougent jamais : renommer ne touche que le champ `nom`.
- Galerie → clic droit → « Renommer… » : la recherche de la galerie porte aussi sur le nom ; l'éditeur ouvert est rechargé ; le renommage est journalisé (annulable depuis l'historique). Une nom vide rend le titre.
- Identifiants : créés à la création d'une carte, nouveaux pour une copie (Dupliquer) et pour chaque carte d'une série ; une carte plus ancienne reçoit un repli stable (dérivé du nom de son fichier) enregistré à sa prochaine sauvegarde. Les cartes d'une série sont nommées comme leur fichier (« D11 », « D12 »…).
- Export des PNG : `RANG_NOM_IDENTIFIANT.png` (rang dans le deck complet, complété par des zéros ; nom simplifié, 40 caractères au plus). Modèles communs dans `yacm_engine/nommage.py` : `pos_nom_id` (défaut), `pos_nom`, `nom_id`, `nom` ; le pack choisit son défaut avec `export.nommage` (une clé, ou un modèle libre avec `{pos}`, `{nom}`, `{id}`) ; la fenêtre d'export propose la liste et mémorise le choix dans le deck. Pack WHQ 0.3.19 (`export.nommage`).
- Tests : `tests/test_nommage.py`, `tests/ui_renommer.py`.

## P6.F1 — Mise en forme du texte et recherche de polices
- Barre **G / I / S** (gras, italique, souligné) ajoutée sur **Texte du haut** et **Texte du bas** des types `standard` et `evenement` (le titre l'avait déjà) : même barre, même fonctionnement que sous Ambiance et Règles. Pack WHQ 0.3.20.
- Le choix d'une police s'ouvre avec un champ **« Rechercher une police… »** au-dessus de la liste : elle se réduit pendant la frappe (sans tenir compte de la casse ni des accents, plusieurs mots possibles) ; Entrée choisit la première correspondance, flèches haut/bas pour naviguer. Chaque police est écrite dans sa propre police ; l'infobulle donne ses variantes (Regular, Bold, Italic…). Valable partout où l'on choisit une police (champs texte, objets texte libres).
- Arial Bold : la liste montre des **familles** (« Arial »), comme Windows ; le gras réel d'une famille se choisit avec le bouton G (Arial + G = Arial Bold, Garamond + G = Garamond Bold).
- Test : `tests/ui_polices_format.py`.

## P6.F2 — Option « Sans accents » des champs texte
- Case **« Sans accents »** à côté de la barre G / I / S de **Texte du haut**, **Titre** et **Texte du bas** (types `standard` et `evenement`) et du titre des fiches, pièces et pouvoirs. Décochée par défaut. La saisie garde ses accents : seul le dessin les retire (É→E, Ç→C…, Œ→OE, Æ→AE) ; décocher les ramène. Sans effet sur la galerie, les noms d'export et la recherche.
- Générique : entrée `sans_accents` (widget `format`) du nœud `texte_ajuste`, `draw.sans_accents()` ; un type l'offre pour un champ en l'exposant (`"expose": {"sans_accents": "contenu"}`), comme gras / italique / souligné ; un style peut la fixer par défaut. Pack WHQ 0.3.21.
- Tests : `tests/test_sans_accents.py`, `tests/ui_polices_format.py`.

## P6.F3 — Interligne auto des champs texte
- Nœud `texte_ajuste` : le pas des lignes d'un texte sur plusieurs lignes se calcule sur **l'encre réelle** (capitales, accents, jambages) : l'espace entre le bas d'une ligne et le haut de la suivante vaut au moins `espace_lignes` × la hauteur des capitales (**14 %** par défaut). Le même pas sert pour toutes les lignes (le plus exigeant des couples) ; il est calculé avant l'ajustement de la taille, qui s'en trouve un peu réduite. Une ligne seule n'est pas concernée.
- Case **« Interligne – <champ> — auto »** (onglet Style) sur Texte du haut, Titre et Texte du bas des types `standard` et `evenement` ; cochée par défaut. Décochée, un champ en % de la taille apparaît (`<instance>.interligne`, ex. 68 % = l'ancien rapport). Cocher la case retire la clé de la carte : elle suit alors le pack.
- Réglages du pack : `defauts.interligne_auto` (true) et `defauts.espace_lignes` (0,14), redéfinissables par type, style ou carte comme les autres entrées. Un type offre la case en exposant `interligne_auto` (`"style"`) ; les types qui ne l'exposent pas suivent le défaut du pack. Pack WHQ 0.3.22.
- **Écart voulu avec la V3.6** (qui n'est plus la référence absolue) : les comparaisons `test_styles_equal_v36`, `p1_compare` et `p4_compare` mettent `interligne_auto` à faux.
- Tests : `tests/test_interligne_auto.py`, `tests/ui_polices_format.py`.

## P6.F4 — Galerie : position de défilement et pas de la molette
- **Bug corrigé** : changer de carte après une modification (fenêtre « Enregistrer ? ») faisait remonter la galerie. Cause : la liste est reconstruite à chaque enregistrement et à chaque ouverture, et Qt borne la position de l'ascenseur tant que la liste n'est pas remise en page ; la restauration unique était donc perdue (et un second rafraîchissement juste derrière reprenait la valeur déjà fausse). La position gardée est maintenant réappliquée à chaque changement de hauteur de la liste, jusqu'à ce qu'elle soit retrouvée (600 ms au plus).
- **Molette** : défilement au pixel près, un cran = 60 px (3 × 20) au lieu d'un déplacement par rangée.
- Test : `tests/ui_galerie_defilement.py` (vrai clic sur une carte, deck de 40 cartes, « Enregistrer » puis « Ne pas enregistrer »).

## P6.D3 — Dos de trésor « Classique » (décor en variante)
- Nouveau style `dos_tresor_classique` (type `dos_tresor`, variante) : le décor du donjon est l'image de fond du style (`image_fond`, `FONDS/dos_tresor_classique.png`, remplaçable par carte) ; titre « TRÉSOR » en position milieu, contour noir de 10 px, sans salle ni coffre libre, valeur D facultative.
- Importeur XCF 0.6.6 (pack 0.3.23) : sans salle ni coffre visibles, le dos est reconnu « Classique » ; zone et contour du titre lus dans les calques ; décor aplati puis comparé au fond du style (importé en `FONDS/fond_<fichier>.png` s'il diffère).
- Tests : `test_importeur_xcf` (classique, titre en haut sans contour, décor différent).
- Correctif (extension 0.6.7, pack 0.3.24) : plantage à l'import du dos classique, l'aplatissement du décor (QPainter) tournait dans le fil de lecture ; il est fait à la création de la carte, dans le fil principal.
- Correctif 2 (extension 0.6.8, pack 0.3.25) : violation d'accès sous Windows dans l'aplatissement du décor (copie des octets d'une image temporaire) ; l'image convertie est gardée dans une variable.

## P6.G8 — Audit de généricité de fin de P6
- Le dossier d'images libres de l'utilisateur est lu dans le pack (`bibliotheques.illustrations`, repli neutre `IMAGES`) : plus de nom `ILLUSTRATIONS` en dur dans l'application (`Workspace.dossier_images`).
- Interligne automatique : le repli du moteur est « désactivé » (le pack Warhammer l'active dans ses `defauts`).
- Exemples et commentaires du pack retirés du moteur et de l'application (D11-D66, « Partie », GIMP, XCF) ; traduction « Pouvoir — parchemin » déplacée dans `PACKS/warhammer_quest/LANG`.
- Garde `test_generique` renforcée (ILLUSTRATIONS, D11/D66, GIMP, XCF, parchemin) et test du dossier d'images (pack factice et pack livré). Pack 0.3.26.

## P6.I5 — Impression à la maison, lot 1 : bord blanc
- Bord blanc ajouté à l'export (jamais pris sur le visuel : proportions gardées, le bord s'ajuste — 4,5 mm sur les côtés, 6,75 mm en haut et en bas pour 60 × 90 mm). Coins « Simple » (angle droit) ou « Arrondi » (arc guide de 3,5 mm réglable à chaque coin, pour la pince à arrondir). Même habillage pour les dos (cartes ou PNG).
- Réglages dans l'export impression (Bord blanc, Coins, rayon), mémorisés ; déclarés par le pack : `export.impression.bord_blanc_mm`, `coins`, `rayon_coin_mm` (pack Warhammer : 4,5 / arrondi / 3,5 ; moteur : aucun bord). Pack 0.3.27.
- Tests : `test_impression`, `ui_impression`. Suite : modes de repères de coupe (pointillés, croix, aucun ; verso / recto / les deux).

## P6.I5b — Marge des cartes
- Marge du dessin dans la carte (le format ne change pas) : `{"px", "couleur": "auto" | "#rrggbb"}`, déclarable pour le pack (`defauts.marge`), le type, le style, puis la carte (section « Marge » de l'onglet Style : héritée ou propre à la carte ; copiée dans un style perso). Couleur automatique = moyenne des bords haut et bas, comme le fond perdu de l'export. L'aperçu de l'éditeur convertit les coordonnées (sélection, poignées, glissement).
- Pack Warhammer : 10 px sur tous les styles (comme le canevas 788 × 1172 des XCF) ; pack 0.3.29. Écart voulu avec la V3.6 neutralisé dans `test_styles_equal_v36`. Tests `test_marge`, `ui_marge`.
- **Correctifs P6.I5d** : (1) aperçu de l'import : fine barre claire en bas de la carte avec marge, due au lissage des bords du dessin ; le dessin est maintenant rendu seul à taille entière puis posé sur la marge (`render_card`) ; (2) Événement Donjon : cadre noir refait sur le modèle du cadre des événements simples et des monstres (parchemin à coins arrondis, médaillons « E » détachés) ; (3) trésors et équipements : zone de texte du corps à y = 140 (bas inchangé) ; importeur 0.6.9, pack 0.3.30.

## P6.I6 — Texte du bas : taille qui suit le texte principal, coupure automatique
- Nœud `texte_ajuste` : nouvelles entrées `taille_max_suit`, `suit_actif`, `suit_rapport` (en %) ; `Ctx.v_de` lit une entrée d'une autre instance. Défauts moteur neutres (désactivé) ; le pack Warhammer l'active (`suit_taille_max: true`, `suit_rapport: 100`).
- Types `evenement` et `standard` : le bas suit `flux`, avec la coupure sur deux lignes (`deux_lignes_auto`, `gain_deux_lignes`) ; réglages dans « Tailles du texte », héritables pack › type › style › carte. Monstres et bestiaire n'ont pas de pied de page : inchangés.
- Retours à la ligne en dur retirés des mentions prédéfinies et des styles ; l'importeur recolle les lignes du pied (extension 0.6.10, pack 0.3.31). Les cartes existantes ne sont pas migrées (à reconstruire depuis les XCF).
- Test `tests/test_pied_suit.py`.

## P6.V1 — Passe de vérification du code
- Pack de preuve (cartes à jouer) : le nombre de symboles suit le rang (2 à 10), un grand symbole pour A, J, Q, K ; symbole de coin du bas au-dessus du rang en bas à droite. Uniquement des nœuds du moteur (`choisir` + `image_fixe`) ; test `tests/test_pack_preuve_symboles.py`.
- Code mort retiré : `_obj_on_top`, `add_labeled`, `delete_user_file`, `Rows.bbox`, `Journal.forget`, `category_of` ; imports inutiles, redéfinitions d'imports et blocs `if True:` nettoyés (pyflakes propre).
- `texte_ajuste` : `suit_rapport` non numérique, négatif, nul ou infini est ramené à 100 % (auparavant : nœud en erreur et texte non dessiné).
- Vérifié : aucun terme propre au pack dans le moteur ni l'interface (hors lecture des anciens `.wqcard` / `.wqdeck`), pas de taille de carte codée en dur, écritures de fichiers atomiques, aucun `except` nu.

## P6.I6b — Texte du bas : taille maximale par défaut
- Le texte du bas prend par défaut la plus grande taille que sa zone permet (taille max 96 sur tous les types à pied de page, plus de plafond de 46 sur l'événement simple) ; « Taille max = celle du texte principal » reste disponible mais décochée par défaut (`suit_taille_max: false`). Pack 0.3.32.

## P6.I7 — Impression à la maison : repères de coupe (lot 2)
- Trois formes de repères, posées dans le fond perdu (noir ou blanc selon le fond, tronçon par tronçon) : **tirets** (défaut, comme avant), **croix** sur chaque angle de coupe (traits du côté fond perdu de la ligne, rien sur la carte), **traits courts** prolongeant la coupe à chaque angle.
- Faces : **verso seulement** (défaut du dialogue), recto seulement, recto et verso. Le verso suit le même alignement que le recto.
- Dialogue : deux listes « Forme » et « Repères sur », actives quand la case des repères est cochée ; réglages mémorisés. Le pack peut fixer `reperes_mode` et `reperes_faces` dans `export.impression`.
- Moteur : `reperes_de_coupe(..., mode)`, `dessiner_page`/`ecrire_pdf`/`apercu_page` (`mode_reperes`, `faces_reperes`, défaut moteur : rectos, comme avant). Test `tests/test_reperes_modes.py`.
- **Correctif P6.I7b** : l'aperçu d'impression était rendu à 50 dpi puis étiré : les repères (traits de 1 px) devenaient indiscernables d'une forme à l'autre, seul l'ajout ou le retrait des repères (changement de face) se voyait. L'aperçu est maintenant rendu à la résolution où il s'affiche (50 à 150 dpi) ; test de l'aperçu par forme dans `tests/ui_impression.py`.
- **Correctif P6.I7c** : (1) sans dos à imprimer, « Verso seulement » ne posait aucun repère (rien à voir dans l'aperçu ni dans le PDF) : les repères retombent alors sur le recto (`faces_effectives`) ; (2) les listes « Forme » et « Repères sur » sont grisées dès l'ouverture quand la case est décochée.

## P6.I8 — Bord blanc manuel et angles du visuel arrondis
- Bord blanc : **automatique** (comme avant : le visuel garde ses proportions, donc le bord est plus épais en haut et en bas qu'à gauche et à droite : 4,5 mm / ~6,7 mm pour 60 × 90) ou **manuel** (gauche, haut, droite, bas en mm ; le visuel est étiré dans le cadre restant et la déformation est signalée). Le dialogue indique le bord réel.
- Case « Arrondir les angles du visuel » + rayon (mm) : le visuel perd ses angles avant le bord, le blanc apparaît derrière. L'arc guide gris des coins de découpe reste un réglage à part.
- Pack : `bord_blanc_mm` accepte un nombre ou 4 nombres ; nouvelle clé `visuel_rayon_mm`. Réglages mémorisés (`bord_mode`, `bord_cotes_mm`, `visuel_arrondi`, `visuel_rayon_mm`). Tests dans `tests/test_impression.py` et `tests/ui_impression.py`.

## P6.V2 — Enregistrer une carte neuve dans le deck
- Correctif : « Enregistrer le projet » (Ctrl+S) n'enregistrait la carte en cours que si elle avait été modifiée ; une carte neuve (ou importée) non touchée n'entrait jamais dans le deck, alors que le message annonçait « Projet enregistré ». Une carte neuve est maintenant toujours enregistrée, dans un deck permanent comme dans un deck temporaire (qui est alors importé). Tests dans `tests/ui_enregistrer_deck.py`.

## P6.V3 — Enregistrer la carte / enregistrer le projet
- Menu Fichier : nouvelle commande **Enregistrer la carte** (Ctrl+S), juste au-dessus de « Enregistrer le projet » (sans raccourci) puis « Enregistrer sous… » (Ctrl+Maj+S). Dans un deck temporaire, la carte pose la question « importer ou rester temporaire » une seule fois, puis garde le choix : le deck reste temporaire. Avant, Ctrl+S était « enregistrer le projet » et importait d'office le deck temporaire dans les projets.
- Dans un deck temporaire, « Enregistrer le projet » devient « Importer le projet dans mes projets » (le deck devient permanent, la carte en cours y est enregistrée).
- Test `tests/ui_carte_temporaire.py`.

## P6.V4 — Mise à jour des docs et nettoyage des tests
- `README.md`, `BILAN_ETAT.md`, `SPEC_V4_WORKFLOW.md` (section 14) mis à jour : enregistrer la carte / le projet, marge, texte du bas, export pour l'impression, dégradés, familles de l'importeur, comptes de tests.
- Imports inutilisés retirés des tests (pyflakes propre sur tout le dépôt).

## P6.T1 — Tabulation dans le texte
- Dans les zones de texte riche (ambiance, règles, encarts), **Tab** insère une vraie tabulation, **Maj+Tab** la retire (sur toute la sélection si elle couvre plusieurs lignes). **Entrée** garde le retrait de la ligne ; **Entrée sur une ligne de tabulations seules** met fin au retrait (comme Word / GIMP).
- Rendu (`draw.layout_flow(..., tabulation=)`) : les tabulations en début de paragraphe mettent tout le paragraphe en retrait (les lignes coupées par la mise en page gardent ce retrait) ; au milieu d'une ligne, la tabulation saute au taquet suivant ; le retrait n'est ignoré que s'il mange plus de la moitié de la place libre de la ligne (correction : à côté d'une image, la zone étroite faisait perdre le retrait).
- Largeur d'une tabulation en **cadratins** (1 cadratin = taille du texte), 2 par défaut : `defauts.tabulation` du pack, entrée `tabulation` du nœud `flux_texte`, réglable par type, style et carte (Style › Tailles du texte, nouveau widget `decimal`). Valeur invalide → 2.
- Titre et texte du bas (centrés) : une tabulation devient une espace.
- Test : `tests/test_tabulation.py`.

## P6.C1 — Conformité des decks officiels
- Les 8 decks officiels de l'utilisateur (trésors classiques, salles d'objectif et de donjon ; fronts et dos, 247 cartes) se rendent sans exception ni avertissement avec le pack du dépôt et leurs ressources embarquées. Aucune tabulation n'y est encore utilisée. Texte principal le plus petit : 32 px (≈ 7 pt à 60 mm de large), sinon ≥ 39 px.
- Correction : un export en pack minimal ou complet n'embarque plus de `__pycache__` ni de `.pyc` (`fichiers._files_under`). Test : `tests/test_embarque_sans_pyc.py`.
- Nouvel outil : `python tools/verifier_decks.py fichier.yacmdeck ...` rend chaque carte et signale exceptions, avertissements, tabulations, code compilé embarqué et la plus petite taille du texte principal.

## P6.T2 — Marques de texte visibles (¶)
- Bouton **¶** dans la barre de chaque zone de texte riche (comme dans Word) : il affiche les tabulations (→), les espaces (·) et les fins de paragraphe, sans rien changer au texte. Le réglage est commun à tous les éditeurs et mémorisé (`config.json`, clé `marques_texte`).
- Test : `tests/test_tabulation.py` (§ 8).

## P6.A1 — Numéro de version et « À propos »
- Fichier › Avancé › **À propos de YACM…** : version du logiciel, pack actif, et mention que le code est écrit par une intelligence artificielle sous supervision humaine, toutes les fonctionnalités étant systématiquement contrôlées par un humain.
- Numéro de version = horodatage de l'assemblage `AAAAMMJJ-HHMM` (heure de Paris), lu dans le fichier `VERSION` à la racine ; sans ce fichier (copie de travail) : « dev ». Il s'écrit avec `python tools/horodater.py [dossier]` au moment de fabriquer l'archive (`yacm_app/version.py`). Test : `tests/ui_a_propos.py`.

## P6.P1 — Feuilles à plier (impression)
- Nouveau format d'impression « **Feuilles à plier** » : recto et verso sur une seule face de la feuille, à plier puis coller, puis à découper ; aucun alignement recto-verso, pas d'imprimante recto-verso. Chaque carte est une paire verso + recto de part et d'autre de la ligne de pli. **Pli horizontal** : verso au-dessus, tourné de 180° (comme les planches de fan-made) ; **pli vertical** : verso à gauche. Deux petits traits dans la marge marquent chaque pli ; écart au pli réglable (compense l'épaisseur du papier).
- Le fond perdu est symétrique de part et d'autre du pli : après pliage, les bords des deux faces coïncident. Une carte sans dos garde sa moitié verso blanche.
- Moteur (`mise_en_page`) : format `plie`, `cellule_plie`, `mise_en_forme(..., pli, ecart_pli_mm)`, `ecrire_pdf(..., pli=, ecart_pli_mm=)`. Dialogue : sens et écart du pli ; retournement de la feuille, faces des repères et calage du verso masqués dans ce format.
- Tests : `tests/test_pli.py`, `tests/ui_impression_plie.py`.

## P6.F1 — Fin du format V3
- Le moteur et l'application ne lisent plus les anciens fichiers V3 (`.wqcard` / `.wqdeck`, JSON brut sans `format`) : un tel fichier est refusé (« format de fichier non reconnu »). Seuls `.yacmcard` et `.yacmdeck` (format 4) existent.
- Supprimés : `yacm_engine/legacy.py`, la table `migration_v3.json` du pack, l'outil `make_migration_table.py`, les entrées de menu « Importer un ancien deck (dossier V3) » et « Convertir le projet aux nouvelles extensions », `Workspace.import_legacy_deck` / `convertir_extensions` / conversion à l'ouverture, et les filtres `*.wqcard` / `*.wqdeck` des boîtes de dialogue ; tests `test_legacy*` retirés, `test_extensions_fichiers` réécrit.
- Conservés : `ref_v36` et les comparaisons de rendu avec la V3.6 (`tools/warhammer_v36/`), qui ne touchent pas aux fichiers de l'utilisateur.

## P6.F2 — Migrations de formats de fichiers
- Nouveau `yacm_engine/migrations.py` : chaque format porte un numéro de version et une chaîne d'**étapes** (`n → n+1`). Version plus récente que celle du logiciel : refus clair (« créé par une version plus récente de YACM… mettez le logiciel à jour ») ; version abandonnée ou étape manquante : refus clair.
- **.yacmcard / .yacmdeck** (`contenu.json`, format 4 aujourd'hui) : `fichiers.read` amène le contenu au format courant (`fichiers.ETAPES`, vide pour l'instant) ; à l'enregistrement, l'ancien fichier est copié en `nom.v4.bak` (la première copie n'est jamais écrasée), et un fichier d'un format plus récent n'est **jamais écrasé**.
- **config.json** et **deck.json** : clé `schema` (absente = 1, écrite au premier enregistrement). Fichier plus récent : lu tel quel, numéro conservé, avertissement affiché ; fichier plus ancien : migré et copié en `.v1.bak`.
- Test : `tests/test_migrations.py` (étapes factices, copies, refus, jamais d'écrasement).

## P6.R1 — Corbeille des decks
- Supprimer un deck (Projets › Supprimer…) le déplace dans `USERDATA/CORBEILLE/` au lieu de le détruire ; il y reste **30 jours** (réglable : clé `corbeille_jours` de `config.json`), puis est supprimé définitivement au démarrage suivant (purge faite par l'instance principale seulement).
- Nouveau bouton **Corbeille…** dans la boîte des projets : restaurer (sous son nom, ou « … (restauré) » si le nom est pris), supprimer définitivement, vider la corbeille. Un deck ouvert ne peut toujours pas être supprimé.
- Moteur/app : `Workspace.corbeille / restaurer_projet / supprimer_definitivement / vider_corbeille / purger_corbeille`, `CorbeilleDialog`. Test : `tests/test_corbeille.py`.

## P6.R2 — Non-régression sur un vrai deck
- Nouveau jeu d'essai `tests/data/deck_reel_allege.yacmdeck` (≈ 0,9 Mo ; positions des images retouchées par l'utilisateur pour se rapprocher du deck d'origine) : 8 cartes de production (trésors de salle d'objectif, d'armes et armures, d'objets magiques, plus deux dos), images réduites à 160 px, polices et ressources embarquées. `tests/test_deck_reel.py` les rend avec le pack du dépôt et les compare à des images de référence réduites (`tests/data/ref_deck_reel/`), avec tolérance (écart moyen ≤ 1,5, moins de 0,5 % de pixels très différents) et aucune alerte de rendu tolérée. Mise à jour volontaire des références : `python tests/test_deck_reel.py --maj`, puis relecture des images.
- Nouvel outil `python tools/alleger_deck.py sortie.yacmdeck source1.yacmdeck ... [--par-deck N] [--cote-max PX]` : fabrique un deck allégé à partir de vrais decks (cartes aux textes le plus long / le plus court, illustrations inutiles écartées, code compilé retiré).
- Le test et l'outil demandent Pillow (développement seulement ; sans lui, le test est ignoré).

## P6.S1 — Niveau des sorts dynamique, « n+ » et réglages des trésors
- **Pastille de niveau reconstruite** : le niveau d'un sort n'est plus choisi parmi 12 médaillons (`niveau_1.png` … `niveau_12.png`, supprimés) mais dessiné par le nœud `pastille_niveau` (celui du bestiaire) sur un médaillon vierge `MEDAILLONS/pouvoir/base.png` (calque `BASE POUVOIR` du gabarit) : champ **Niveau de 1 à 99** + case **« n+ »** (affiche « 4+ »). Chiffre en Arial Black blanc (repli Arial si la police manque), qui rapetisse pour rester dans le disque (« 12 », « 99+ »). Position et taille des chiffres à 1–3 px de l'ancien rendu.
- Nœud `pastille_niveau` (pack) : nouvelles entrées `plus`, `diametre`, `police`, `police_secours`, `largeur_max` ; valeurs par défaut inchangées, le bestiaire et le passage de niveau se rendent comme avant.
- **Cartes de sorts déjà enregistrées** : l'ancienne clé `niveau.choix` est encore lue (le niveau est conservé).
- **Réglages des trésors** : essayés puis **retirés** à la demande de l'utilisateur — le modèle de sort n'a ni texte du haut, ni texte du bas, ni pastille d'or, ni restriction de classe (ni bordure noire). Le type `pouvoir` hérite tout de même du type commun `standard` (interligne automatique, etc.) ; ordre de dessin : fond, objets du dessous, type, niveau, titre, texte, objets du dessus.
- **Texte du niveau trop large** (« 15+ », « 99+ ») : le chiffre rapetisse selon la largeur de l'encre (et non de la chasse), et reste centré en hauteur (premier essai : il descendait). Test de centrage ajouté.
- **Importeur XCF 0.6.11** : lit les calques de niveau `4`, `4+`, `13+`… (plus de plafond à 12 ; avant, `4+` était ignoré et la carte passait au niveau 1). Les deux XCF fournis (`4-1-acide`, `4-2-tombe_glace`) donnent niveau 4 avec « + ». Champs `niveau.niveau` et `niveau.plus`.
- Pack Warhammer 0.3.33. Tests : `tests/test_pastille_pouvoir.py` (nouveau), `ui_pieces`, `test_importeur_xcf`.
- Audit à part (aucun changement de code) : sur les 108 trésors de production, la taille automatique du titre est toujours la plus grande permise par les réglages ; six titres restent sur une ligne parce que la coupure en deux lignes gagnerait moins que le seuil de 15 %.

## P6.D4 — Dos des événements de donjon et test d'installation
- **Importeur XCF 0.6.12 — dos « simples »** : le gabarit réduit des dos d'événements de donjon (`BACK_DONJON_NO_NUMBERV2.xcf`) est reconnu comme **dos simple** (types `dos_simple`, styles « Dos — Donjon (simple) » / « Dos — Catacombes (simple) ») : titre `EVENEMENT` ou `BESTIAIRE`, sous-titre, aucune valeur. Le même dos sert de dos aux fiches de monstre à dégradé inférieur : la carte importée se choisit comme dos de ces decks, sans code en plus.
- **Dos à valeur D66 / D11** (`11.xcf`) : gabarit réduit avec seul le groupe `VALEUR D` (sans `PARTIE` ni `NIVEAU`) reconnu comme dos à valeur ; partie et niveau restent désactivés. Un gabarit complet sans valeur visible reste un dos à valeur.
- Une carte dont le titre n'est ni `EVENEMENT` ni `BESTIAIRE` n'est pas reconnue. Test : `tests/test_importeur_xcf.py` (dos simple, dos à valeur réduit, dos complet, titre inconnu).
- **Test d'installation** : `TESTER_INSTALLATION.bat` (ou `python tools/verifier_installation.py`) à lancer sur la machine de l'utilisateur. Huit contrôles — versions (application, Python, Qt, système), packs valides, polices Arial / Arial Black, rendu de 8 cartes d'un vrai deck comparé à des références (OK / ATTENTION / ÉCHEC selon l'écart mesuré), enregistrement et relecture d'un deck et d'une carte, dossier de données inscriptible, espace disque, export PDF. Rapport écrit dans `USERDATA/RAPPORT_INSTALLATION.txt`. Un contrôle qui plante devient un échec lisible.
- La comparaison des images n'utilise plus Pillow (Qt seul, même méthode pour le test d'installation et `tests/test_deck_reel.py`) ; références `tests/data/ref_deck_reel/` régénérées (`python tools/verifier_installation.py --maj-refs`). Test : `tests/test_verifier_installation.py`.
- Correctif : sous Windows le test d'installation utilise la plateforme Qt native (la plateforme « offscreen » ne trouvait ni Arial ni Arial Black, d'où deux ATTENTION à tort ; rapport du 24/11 sur Windows 11). Sous Linux sans écran, « offscreen » reste utilisée.
- Le test d'installation garde les 8 rendus de la machine (`USERDATA/RAPPORT_IMAGES/NN_rendu.png`) pour pouvoir les comparer aux références.
- Seuils du test d'installation calés sur un rendu Windows 11 réel (écarts de 0,6 à 2,2 / jusqu'à 1,8 % : lissage du texte, images jugées identiques à l'œil) : OK jusqu'à 2,5 / 2,5 %, ATTENTION jusqu'à 5 / 5 %. Le test de développement `tests/test_deck_reel.py` reste strict (1,5 / 0,5 %).

## P7.T1 — Types personnels (socle et fenêtre de copie)
Premier lot de la personnalisation : créer un type de carte **à partir d'un type existant**, sans écrire de JSON. Décisions : copie totale et indépendante (un « merge » viendra peut-être plus tard), toujours dans `USERDATA`, origine et compatibilité déclarées, retour au type d'origine si la copie est cassée.
- **Moteur** (`yacm_engine/types_perso.py`, générique) : `dupliquer` copie le graphe **résolu** du type (héritage aplati) et toutes ses variantes dans `USERDATA/DONNEES/<pack>/types/` et `…/styles/` (tout ou rien, écriture atomique) ; identifiant `perso_…`, toujours nouveau (jamais de remplacement d'un type du pack ni d'une copie précédente) ; fiche `perso` : `origine` (pack, version, type, style, empreinte de la source) et `compatible` (calculé : « tous » si seulement nœuds du moteur et aucune ressource du pack, sinon « pack » ; modifiable). `supprimer` retire le type et ses styles.
- **Chargement** (`Pack.reload`) : les types du dossier utilisateur s'ajoutent à ceux du pack. Un type personnel qui ne peut pas servir (nœud absent, pack non prévu, `pile` invalide, fichier illisible, identifiant déjà pris par un type du pack) est **mis de côté** avec ses raisons (`Pack.types_indisponibles`, message dans `Pack.errors`), ses styles aussi ; ses cartes retombent sur le type et le style d'origine (`Pack.upgrade`). Images ou polices absentes : avertissement seulement.
- **Fenêtre** *Fichier › Avancé › Types personnels…* : choisir un type du pack (ou l'un des vôtres), le copier sous un nom, voir l'état (grisé si indisponible, avec raisons et compatibilité), supprimer (confirmation ; les cartes ne sont pas effacées). Le type copié apparaît aussitôt dans « Nouvelle carte » avec ses variantes.
- Les decks embarquent déjà les types utilisés : un type personnel voyage avec le deck (testé : réouverture depuis le pack embarqué).
- Tests : `tests/test_types_perso.py` (copie, indépendance, rendu, identifiants, collisions, nœud absent, repli, fichier illisible, compatibilité, deck embarqué, suppression), `tests/ui_types_perso.py` (fenêtre, menu, carte enregistrée et relue, type mis de côté), `ui_menu_fichier` (nouvelle entrée). Guide : `docs/ecrire_un_pack.md`.
- Pas encore : modifier les blocs d'un type copié depuis l'interface (activer / retirer / déplacer), créer des styles personnels complets, ajouter un bloc depuis le catalogue, réutiliser un type d'un pack à l'autre (la fiche de compatibilité est prête), fusion avec l'original.

### P7.T1b — Copier une seule variante
- La fenêtre *Types personnels…* propose, pour le type choisi, « Toutes les variantes » ou **une variante précise** : la copie est alors un nouveau type (graphe complet) qui ne contient que cette variante (et les styles propres qui en dérivent). Nom proposé : « Type — Variante (perso) ». La fiche d'origine note la variante (`origine.variante`). Une variante qui n'appartient pas au type est refusée. Tests : `test_types_perso`, `ui_types_perso`.

## P7.T2 — Types autonomes (un dossier par type) et éditeur de type
- **Stockage autonome** : un type personnel est un dossier `USERDATA/DONNEES/<pack>/types_perso/<nom>_<code>/` (nom du type + code calculé de 6 caractères, qui est aussi l'identifiant du type) contenant `type.json`, `styles/` (ses variantes), `images/` et `polices/`. À la copie, les images et polices dont le type a besoin sont **copiées dans son dossier** : supprimer le dossier supprime tout, rien n'est orphelin. La compatibilité n'est plus « réservée au pack » que si le type utilise un nœud propre au jeu (le code n'est jamais copié). Les copies du premier format (`types/` et `styles/` à plat) sont migrées au chargement, identifiants conservés (les cartes les citent).
- **Chargement** : les images et polices des dossiers de types font partie des ressources du pack ; leurs variantes s'ajoutent aux styles (jamais en remplacement d'un style existant) ; un dossier dont l'identifiant est celui d'un type du pack est mis de côté (le type du pack reste).
- **Decks** : un type personnel utilisé voyage dans le deck comme un type ordinaire (`types/<id>.json`, variantes, images, polices) ; relu dans le pack embarqué, il fonctionne sans le dossier de l'utilisateur.
- **Éditeur de type** (*Fichier › Avancé › Éditeur de type…*, réservé aux types personnels) : « modifier le modèle de cette carte » ouvre le modèle de la variante, **tous les calques déverrouillés**, avec un bandeau orange et « ÉDITEUR DE TYPE » dans le titre. Ce que vous changez devient la valeur par défaut : réglages gérés par le style (zones, polices, couleurs, états des blocs comme la pastille d'or, ordre des calques, marge, objets libres) → **dans la variante** ; textes par défaut des champs → **dans le type**. Ctrl+S = « enregistrer dans le modèle » (rien n'est écrit dans un projet) ; les verrous du style ne sont pas touchés (réservés au lot « définitif ou modifiable »). **Ajouter un bloc de texte** (toutes les variantes l'ont, placé sous les objets du dessus) et **supprimer un bloc** (graphe, pile et réglages des variantes ; les cartes déjà créées ne sont pas effacées) enregistrent d'abord le modèle puis le rechargent. Ouvrir une autre carte quitte l'éditeur.
- Tests : `tests/test_types_perso.py` (dossier autonome, ressources copiées, migration, éditeur, ajout / suppression de bloc, deck embarqué), `tests/ui_types_perso.py` (éditeur dans la fenêtre), `ui_menu_fichier`.
- Pas encore : interrupteurs « définitif / modifiable » par élément, fond et calques d'images dans l'éditeur, ajout d'un bloc image, réordonner les blocs, réutiliser un type d'un pack à l'autre, fusion avec l'original.
- Correctif (retour d'essai) : le bandeau de l'éditeur de type porte maintenant les boutons **« Enregistrer dans le modèle »** et **« Quitter l'éditeur »** (la sortie n'était que dans le menu Avancé, introuvable).
- Correctif (retour d'essai) : un bloc de texte ajouté dans l'éditeur ne pouvait être ni déplacé ni réglé (sa zone, sa couleur et sa police n'étaient enregistrées dans aucune variante, la carte n'avait donc rien à déplacer). `ajouter_bloc` écrit maintenant ces réglages dans chaque variante ; un bloc ajouté auparavant est réparé à l'ouverture du modèle (`reparer_blocs`).
- **Deux sortes de blocs à ajouter** : **texte riche** (`flux_texte` à un bloc : éditeur multiligne, mise en forme, tabulations, taille automatique, comme Ambiance / Règles) et **titre / ligne** (`texte_ajuste`). Boutons « ＋ Texte riche », « ＋ Titre / ligne » et « Supprimer un bloc… » dans le bandeau de l'éditeur ; dans l'éditeur, « ＋ Image » et « ＋ Encart de texte » (objets libres de la carte) sont désactivés. Tests : `test_types_perso`, `ui_types_perso`.
- Correctif (retour d'essai) : le champ d'un bloc ajouté n'apparaissait pas dans l'onglet **Contenu** : les panneaux de l'interface ne se reconstruisaient que si l'identifiant du type changeait, pas quand ses blocs changeaient. Ils se reconstruisent maintenant dès que la structure du type change (`Workspace.type_signature`). Un texte riche ajouté a le même éditeur que Ambiance / Règles. Tests : `ui_types_perso` (champ présent après ajout, absent après suppression).

## P7.T3 — Éditeur de type, lot 1 : versions de sécurité, bibliothèque « ＋ », pastille générique, engrenage
Cahier des charges : `claude/cahier_editeur_de_type_2026-11-25.md`. Vocabulaire de l'interface : « élément » (et non « bloc »).
- **Versions de sécurité** (`types_perso.sauvegarder / versions / restaurer`) : avant chaque changement de structure (ajout, suppression, réglage d'un élément, enregistrement du modèle), copie automatique du dossier du type dans `USERDATA/DONNEES/<pack>/versions_types/<type>/AAAAMMJJ-HHMMSSmmm_<motif>/` ; **les 10 dernières sont gardées**, rien n'est copié si rien n'a changé ; **jamais dans le dossier du type et jamais embarquées dans un deck** (exclues de `fichiers.pack_files`, même en embarquement complet). *Avancé › Éditeur de type : restaurer une version précédente…* (et bouton du bandeau) : la fenêtre liste les versions (date, motif) ; restaurer remet le type dans cet état après avoir gardé l'état actuel comme « avant restauration » (rien n'est perdu ; échange du dossier avec retour arrière en cas d'échec).
- **Bibliothèque d'éléments** : bouton **« ＋ Ajouter un élément… »** du bandeau (et menu Avancé) → fenêtre à deux colonnes (familles et recettes / description et questions). Les **recettes** sont des fichiers JSON (`yacm_engine/recettes/`, et `<pack>/recettes/` pour un pack ; `yacm_engine/recettes.py`) : questions (texte, lignes, image, images), instances à écrire dans le graphe du type (`{id}`, `{nom}`, `{ordre}`, `{clé}`). Neuf recettes : texte libre, texte riche, **texte prédéfini** (liste déroulante, élément de service `<id>_sel`), **champ sans affichage**, **pastille**, image fixe, image activable, image au choix, rectangle / bande. Les images choisies sont copiées dans `images/PERSO/` du type. Chaque élément est écrit dans **toutes les variantes** (position ou zone, couleur, police, tailles) pour être déplaçable ; il est placé juste sous les objets du dessus (le réordonnancement viendra au lot 3). Un élément de service est retiré avec son élément.
- **Nœuds du moteur** : `pastille` (un fond image + un texte posé dessus, taille automatique, sortie `texte` ; sur-ensemble de la pastille de niveau du pack, qui reste pour les cartes existantes) et `champ` (valeur saisie, rien de dessiné). `image_fixe` (position déplaçable, case d'activation) et `degrade_rect` (rectangle déplaçable) peuvent être exposés en calque par l'instance (`expose: {"pos": "calque"}`) ; `managed_map` en tient compte (catégorie « placement »).
- **Engrenage** : l'onglet Contenu de l'éditeur commence par la liste **« Éléments du type »**, chaque ligne avec un ⚙ : nom, **ce qui reste modifiable sur les cartes** (texte, style, position ; décoché = **définitif**, pour toutes les variantes ; `fixe: [...]` sur l'instance, appliqué par `uimodel.instances` sauf dans l'éditeur), verrou de calque par défaut (toutes les variantes), suppression de l'élément.
- Tests : `tests/test_bibliotheque.py` (9 recettes, déplaçables dans chaque variante, `check_pack`, erreurs claires, 10 versions, restauration exacte, versions absentes des decks), `tests/ui_types_perso.py` (bibliothèque, restauration, engrenage définitif / modifiable), `ui_menu_fichier`.
- Pas encore (lots suivants) : tables et sélecteurs (lot 2), recettes du pack, panneau et réordonnancement des éléments (lot 3), état par défaut d'un élément dans l'engrenage, texte vers image et image dynamique (en pause).
- Correctif (retour d'essai) : une image, une pastille ou un rectangle ajouté ne se déplaçait pas à la souris et ne pouvait être ni redimensionné ni tourné (le nœud n'inscrivait aucun objet dans le rapport de rendu). `image_fixe`, `pastille` et `degrade_rect` ont maintenant une `zone` / `rect` exposée en calque avec `rotation` : objet du rapport, déplaçable, **redimensionnable** (proportions gardées pour l'image et la pastille) et **tournant** ; la taille de départ d'une image est la sienne (au plus 400 px). Les pastilles faites avant ce correctif (position `pos` seule) restent affichées comme avant : les supprimer et les recréer pour les rendre déplaçables.
- **Corbeille rouge 🗑** à côté de l'engrenage de chaque élément (liste « Éléments du type ») : confirmation, version de sécurité, retrait.
- Correctif (retour d'essai) : le redimensionnement **à la souris** d'une image ou d'un rectangle ajouté l'affichait trop grand / déformé (la molette marchait). Cause : `_geometry_from_preview` corrigeait la hauteur d'après l'écart entre le rapport de rendu et la zone enregistrée, prévu pour les textes qui s'étendent, mais le rapport a toujours un rendu de retard pendant un glissement. La correction ne s'applique plus qu'aux nœuds qui s'étendent (`extension_h`).
- Correctif (retour d'essai) : une **image au choix** ne pouvait être ni déplacée, ni redimensionnée, ni verrouillée. `image_choix` a maintenant une `zone` (calque, rotation) : l'image choisie y est ajustée (proportions gardées, centrée) ; la recette l'expose. Les images au choix faites avant ce correctif restent telles quelles : les recréer.
- **Emplacement de la case d'activation** (retour d'essai : l'image activable n'avait pas sa case dans Contenu) : une instance peut déclarer `emplacement: {"actif": "contenu" | "style"}` (`uimodel.instances` place la case dans l'un ou l'autre onglet ; `fixe` suit l'emplacement). L'engrenage a une ligne « La case qui affiche ou masque cet élément apparaît dans l'onglet : Contenu / Style » (seulement pour un élément qui a une case), valable pour toutes les variantes. Les recettes **image activable** et **rectangle** mettent la case dans Contenu ; les éléments du pack et les types existants gardent Style. Correctif lié : une case d'activation sans valeur enregistrée s'affichait décochée alors que le rendu appliquait le défaut du nœud (élément affiché) ; elle prend maintenant le même défaut que le rendu. `content_defaults` ignore la case d'activation placée dans Contenu.
- **Textes affichés** (engrenage) : le nom de l'élément (listes, calques) est séparé de ses libellés. La fenêtre de l'engrenage liste chaque champ et la case d'activation de l'élément (« Contenu · saisie », « Style · couleur », « Contenu · case d'affichage »…) avec son libellé, modifiable ; vide = texte d'origine. Stockage : `ui.champs.<entrée>.libelle` de l'instance (déjà lu par `uimodel.instances`, qui lit aussi `ui.champs.actif.libelle` pour la case), donc commun à toutes les variantes ; `types_perso.libelles_element` / `regler_element(libelles=…)` (champ inconnu refusé, version de sécurité faite d'abord). Valable aussi pour les éléments copiés du pack. Pas encore : libellés des choix d'une liste et des images d'une image au choix (avec les tables).

## P8.Q1 — Fiabilisation, lots 1 et 2 (audit qualité du 25/11)

Chantier de remise à plat : aucune nouvelle fonction, aucun changement de rendu (comparaisons V3.6 vertes).
- **`check_pack` contrôle les styles** (A1 de l'audit) : valeur de style qui vise une entrée ou une instance absente, image introuvable (entrées `IMAGE` et `FOND`, objets libres), état invalide ou visant un élément absent ; les images des entrées de type sont vérifiées aussi. Le validateur est découpé en petites règles (une fonction par règle, plus de bloc de complexité 76). Le générateur de série n'attrape plus que ses erreurs propres.
- **Import de type interrompu** (A2) : un dossier `.import_*` n'est plus lu comme un type ; les orphelins de plus d'une heure sont nettoyés à l'import suivant.
- **Nom d'image déterministe** dans une liste de choix (A7) : `<élément>_choix_<n>`, jamais d'écrasement.
- **Exceptions** : 8 `except: pass` de plus journalisés, 5 `except Exception` précisés ; plus de paramètres inutilisés (`from_bar`, `from_key`, `stretch_after`, `space_px`) ni de méthode morte.
- **Garde-fou** `tests/test_qualite.py` + `tools/qualite.py` (cliquet : taille des fichiers 400 lignes, fonctions 50 lignes / complexité 15 / 7 paramètres, pas de nouvel `except Exception` ni `except: pass`, aucun import de l'interface dans le moteur, pyflakes propre). La dette actuelle est figée dans `tests/qualite_base.json` ; elle ne peut que diminuer (`python tools/qualite.py --ecrire` après simplification).
- **Tests d'affichage** (A3) : `tests/ui_affichage_editeur.py` agit sur de vrais boutons et relit les widgets affichés ; `tests/test_check_pack.py` (une règle = un cas).

## P7.T7 — Éditeur de type : menu unique, ordre d'affichage, onglets

- **Menu Avancé** : les six entrées « Éditeur de type : … » sont remplacées par une seule bascule « Passer en mode édition du type de carte » / « Quitter le mode édition du type de carte » (les autres actions restent dans le bandeau).
- **Ordre d'affichage séparé de l'ordre de dessin** : les flèches ▲▼ de « Éléments du type » règlent l'ordre dans les onglets Contenu ET Style (`ui.ordre` de chaque élément, pour toutes les variantes) ; le dessin se règle dans l'onglet Calques ; la pile (ordre de calcul) ne bouge plus, donc plus de refus « doit rester après ». Les éléments de service et les nœuds d'objets libres ne sont plus listés.
- **Ordre des champs dans un élément** : liste avec ▲▼ dans l'engrenage (`ui.ordre_champs`, onglet Contenu).
- **Onglets** : le panneau et l'onglet actif ont le même fond et une bordure continue (plus de bloc flottant).
- API : `types_perso.elements_ordonnes`, `regler_element(ordre_champs=…)`.

## P7.T6 — Éditeur de type, lot 4a : partage d'un type

- **Exporter / Importer** dans *Avancé › Types personnels…* : un type devient un fichier `.yacmtype` (archive zip : type, variantes, images, polices, tables ; sans les versions de sécurité) que l'on peut envoyer ; l'import ajoute le type sans jamais rien remplacer : il garde son identifiant d'origine s'il est libre (les decks qui le citent retrouvent leurs cartes après un « exporter, supprimer, réimporter »), sinon un identifiant neuf est attribué (styles renumérotés, fiche `importe`).
- Archive vérifiée avant toute écriture : chemins (pas de `..`), extensions autorisées (json, images, polices), taille, JSON, identifiant ; un type qui ne peut pas servir ici (autre pack, nœud absent) est refusé avec ses raisons, sans rien laisser.
- API : `types_perso.exporter`, `types_perso.importer`. Test : `tests/test_partage_type.py`.

## P7.T5 — Éditeur de type, lot 3

- **Recettes du pack** (`PACKS/warhammer_quest/recettes/`) : « Pastille d'or » et « Restriction de classe » (nœuds du pack, optionnels, déplaçables, fond du pack). Le moteur reste générique.
- **Panneau des éléments** : un clic sur le nom sélectionne l'élément sur la carte (onglet Calques) ; flèches ▲▼ qui changent l'ordre de dessin (et d'affichage des onglets). Un élément et ses éléments de service bougent ensemble ; un ordre qui ferait lire un élément placé après lui est refusé avec un message clair.
- **Engrenage** : « Affichage par défaut » (toujours / optionnel / absent ; « optionnel » seulement si l'élément a une case) pour toutes les variantes ; **liste de choix modifiable** (ajouter, retirer, réordonner ; image au choix : fichier du nouveau choix). Une valeur existante garde son identité, donc les cartes déjà faites.
- Correctif : la liste des éléments se reconstruisait pas après un changement d'ordre (l'empreinte du type ignorait la pile) ; boutons de taille fixe, alignés à droite.
- Aperçu pendant un glissement : la résolution n'est plus réduite que si le plein rendu est lent (> 60 ms : 75 %, > 150 ms : 50 %) ; plein rendu au lâcher.
- API : `types_perso.deplacer_element`, `regler_element(etat=…, choix_liste=…)`. Test : `tests/test_lot3.py`.

## P7.T4 (suite) — Mise en forme des tables de valeurs

- `rangee_valeurs` : nouvelle entrée `contour` (onglet Style) ; la recette `ligne_table` expose gras / italique (Contenu). Couleur, police et taille étaient déjà réglables.
- Engrenage d'un élément qui lit une table : bouton « Mise en forme… » qui enregistre les réglages puis ouvre l'onglet Style.
- Non fait (option ultérieure) : format par colonne, alignement, ligne de titres.

## P7.T4 — Éditeur de type, lot 2 : tables et sélecteurs
Cahier des charges : `claude/cahier_editeur_de_type_2026-11-25.md` §5.
- **Nœuds du moteur** : `table_valeur` (lit une ligne d'une table d'après une clé ; `table` = `{colonnes: [noms], lignes: [{cle, valeurs}]}` rangée dans le `type.json` de l'élément, donc embarquée avec le type ; clé comparée comme texte nettoyé, exactement : « 4 » n'est ni « 4+ » ni « 04 » ; sorties `texte` (colonne choisie), `valeurs` (toute la ligne), `trouve` ; **clé absente : rien n'est affiché et le rapport de rendu porte un avertissement** précis, clé vide : aucun avertissement) et `rangee_valeurs` (une liste de valeurs écrite en rang dans une zone déplaçable et redimensionnable, toutes à la même taille).
- **Recettes** « Valeur d'après une table » (une colonne) et « Ligne de valeurs d'après une table » (toute la ligne), famille Dynamique : questions = sélecteur (un élément du type qui a un texte en sortie), table, colonne, saisie. L'élément de service `<id>_tab` porte le lien vers le sélecteur ; la table n'est jamais saisie à la main en JSON.
- **Sélecteur = un rôle** : l'élément qui sert de clé garde sa nature ; son champ de Contenu prend la **saisie** choisie sur la table : **libre**, **liste déroulante** des clés, ou **sélecteur numérique** borné par les clés (clés non numériques : liste). Valeur de départ = la première clé. Si plusieurs tables lisent le même sélecteur, la première (dans l'ordre du type) décide de la saisie. Dans Contenu, un élément calculé montre **une ligne grisée** « calculé d'après « Combat » » (widget `info`), sans saisie.
- **Éditeur de table en grille** (`TableDialog`) : clés et colonnes nommées (double-clic sur le titre pour renommer), ajout et retrait de lignes et de colonnes, **coller depuis un tableur** (avec ou sans ligne de titres), **reprise d'une table du pack** (`tables/*.json`), validation avec messages clairs (colonne sans nom ou en double, ligne sans clé, clé en double, table vide).
- **Engrenage** : un élément qui lit une table montre sa table (« Modifier la table… »), la colonne affichée et la saisie du sélecteur ; refus clair si une colonne lue disparaît. **Choix renommables** : image au choix (nom affiché dans la liste, saisi dès la bibliothèque : double-clic sur le nom) et texte prédéfini (nom dans la liste et texte affiché sur la carte) ; la valeur interne ne change pas, les cartes déjà faites gardent leur choix.
- **Protection** : un élément lu par un autre (un sélecteur) ne se retire pas (« retirez d'abord … ») ; retirer l'élément calculé retire sa table.
- Tests : `tests/test_tables.py` (scénario de référence : champ « Combat » + ligne de dix valeurs des jets pour toucher + valeur contre Combat 5 ; clés exactes ; avertissements ; saisies ; réglages ; tables invalides ; protection ; choix renommés), `tests/ui_tables.py` (grille, collage, bibliothèque, engrenage), `tests/ui_types_perso.py` (sélecteur borné, ligne grisée).
- Pas encore : changer le sélecteur d'une table existante (supprimer et recréer), plusieurs tables pilotées par une seule entrée avec réglages séparés, ajouter / retirer / réordonner les choix d'une liste, mise en page fine de la rangée (espacement par colonne), panneau et réordonnancement des éléments (lot 3).
- **Changer le sélecteur depuis l'engrenage** (retour d'essai) : un élément qui lit une table propose « Élément dont la valeur choisit la ligne de la table » (liste des éléments qui ont un texte en sortie, hors lui-même, ses éléments de service et tout ce qui le lit déjà : pas de cycle ; `types_perso.selecteurs_possibles`, `regler_element(selecteur=…)`). Un lien ne vise que des éléments évalués plus tôt : le nouveau sélecteur et ce qu'il lit sont remontés juste avant la table dans la pile (`placer_avant`) ; si le sélecteur dessine quelque chose, il passe donc plus bas dans l'ordre de dessin. La saisie du sélecteur (liste, flèches) suit le nouveau sélecteur ; l'ancien retrouve sa saisie d'origine.
- **Aperçu des images au choix** (retour d'essai) : le champ de Contenu d'une image au choix montre une icône par choix dans la liste déroulante et un aperçu de l'image choisie à côté ; la fenêtre de la bibliothèque (liste des images ajoutées) et la section « Choix de la liste » de l'engrenage montrent une miniature en face de chaque nom.


## Corrections après tests manuels (25/11)
- **Import d'un type** : l'identifiant d'origine est conservé s'il est libre (avant, un type réimporté prenait un identifiant neuf et les decks affichaient « Type de carte inconnu dans ce pack »). Le contrôle de l'archive est dans `yacm_engine/partage_type.py`.
- **Ctrl+B / Ctrl+I / Ctrl+U** : traités directement par la zone de texte (`yacm_app/touches_format.py`) au lieu d'un raccourci de fenêtre qui ne réagissait pas.

## Fiabilisation — lot 3 : `types_perso` en paquet (26/11)
Aucun changement visible : mêmes fonctions, mêmes rendus (comparaisons V3.6 vertes), 106 scripts verts.
- **`yacm_engine/types_perso/`** remplace le fichier unique de 1 046 lignes par 12 petits modules ; `types_perso/__init__.py` garde l'API publique (`tp.regler_element`, `tp.importer`…), donc le reste du code ne change pas : `fichiers` (dossier, JSON, identifiants, copie des images), `analyse` (dépendances, compatibilité, vérification), `cycle` (copie, suppression, migration), `partage` + `archive` (export / import `.yacmtype`), `versions` (versions de sécurité, repli), `modele` (carte-modèle), `ordre` (ordre d'affichage), `lecture` (lecture d'un élément), `elements` (ajout / retrait), `reglage` (réglages), `modification` (voir ci-dessous).
- **`modifier_type(pack, id, motif)`** : un seul endroit qui lit le type, garde une version de sécurité, l'écrit (et ses variantes) puis recharge le pack. Une erreur dans le bloc n'écrit rien et ne fait pas de version (avant, une version était faite même quand le réglage échouait, ce qui pouvait user les 10 versions gardées). Utilisé par `regler_element`, `ajouter_element`, `supprimer_bloc`, `deplacer_element`.
- **`regler_element`** (116 lignes, 16 paramètres, complexité 64) devient un dispatcher de 4 paramètres (`**reglages`, un réglage inconnu est refusé) et une petite fonction par réglage (nom, fixe, sélecteur, table, choix, liste, ordre des champs, état, libellés, emplacement, verrou).
- **`EDITION` (variable globale de `uimodel`)** remplacée par `pack.edition` : les types ouverts dans l'éditeur appartiennent au pack, `tp.fin_edition(pack)`.
- **Tests** : `tests/test_modifier_type.py` ; `tests/run_all.py` range les dossiers temporaires des scripts dans un dossier propre à l'exécution, effacé à la fin (ils s'accumulaient : 26 Go après quelques exécutions).
- Cliquet resserré : `types_perso` n'a plus de fichier > 400 lignes ; `importer`, `supprimer_bloc` et `regler_element` ne sont plus hors seuils.

## Corrections après tests manuels du lot 3 (26/11)
- **Flèches ▲ ▼ d'un texte prédéfini** : la liste déroulante (élément de service `<nom>_sel`) se déplace maintenant dans l'onglet Contenu avec son élément (avant, seule la liste « Éléments du type » changeait). La liste « Éléments du type » suit l'ordre réellement affiché.
- **« Modifiable sur les cartes » (définitif)** : s'applique aussi à l'élément de service, donc la liste déroulante d'un texte prédéfini peut devenir définitive ; la catégorie « contenu » est proposée pour cet élément. Nouvel assistant `auxiliaires_de(g, iid)`.
- **Texte libre d'une liste de textes** : la fenêtre de réglage propose une case « Proposer aussi un texte libre, nommé : … » (réglage `texte_libre`) ; sans ce choix, le champ « texte libre » est ignoré par la carte, comme avant. Le choix libre est conservé quand on modifie la liste.
- `ElementDialog` : la partie « choix » est sortie dans `yacm_app/liste_choix.py` (première étape du lot 4).
- **Champ « texte libre »** : n'est affiché que si le choix « texte libre » de la liste est sélectionné (`visible_si_libre` sur l'entrée `libre` du nœud `texte_choix` ; `FW.maj_dependances`). Test : `tests/ui_texte_libre.py`.

## Fiabilisation — lot 4 : `dialogs` en paquet (26/11)
Aucun changement visible, sauf le titre de la liste déroulante d'un texte prédéfini (voir plus bas). 108 scripts verts, rendus V3.6 inchangés.
- **`yacm_app/dialogs/`** remplace le fichier unique de 2 656 lignes par 11 modules (aucun > 400 lignes) : `degrade`, `apercus`, `bibliotheque_styles`, `appliquer_style`, `export`, `fichier_pack` (packs, enregistrement, corbeille), `projets`, `series`, `types_perso_dialog`, `table_dialog`, `element_dialog`. `dialogs/__init__.py` garde les noms : `from .dialogs import ExportDialog` ne change pas. Les tests qui remplaçaient une classe du module visent maintenant le bon sous-module (`dialogs.degrade.QMessageBox`).
- **`yacm_app/erreurs.py` : `afficher_erreur(parent, titre, erreur)`** — un seul endroit pour montrer une erreur (fenêtre + trace dans le journal) ; remplace 34 copies de `QMessageBox.warning(self, tr("…"), str(exc))`. Avant, ces erreurs n'étaient pas toutes journalisées. Test : `tests/ui_erreurs.py`.
- **`ElementDialog`** : le constructeur de 155 lignes (complexité 28) est découpé en sections (`_section_nom`, `_section_categories`, `_section_emplacement`, `_section_table`, `_section_choix`, `_section_ordre_champs`, `_section_libelles`, `_section_boutons`).
- **Renommer un élément** renomme aussi ses éléments de service : le titre de la liste déroulante d'un texte prédéfini suit le nom de l'élément (avant, il gardait le nom d'origine).

## Fiabilisation — lot 5, première moitié : `Workspace` par responsabilités (26/11)
Aucun changement visible ; aucun appel ne change (`ws.save_card(...)` etc.). 108 scripts verts.
- **`yacm_app/espace/`** : les 193 méthodes de `Workspace` (1 997 lignes) sont rangées en 8 fichiers par responsabilité, aucun > 400 lignes : `packs` (pack actif, code de confiance, extensions, langues, réglages), `ressources` (images, polices, dégradés, couleurs, mentions), `types_carte` (types personnels), `cartes` (valeurs, styles, objets libres, fichiers de carte), `sessions` (fichier ouvert hors projet, récents), `projets` (decks, corbeille, export / import de deck), `series` (séries et application à d'autres cartes), `historique` (journal et annulation) ; `commun` : constantes et petites fonctions partagées.
- **`yacm_app/workspace.py`** (73 lignes) assemble la classe `Workspace` à partir de ces « mixins » et garde les mêmes noms importables (`CARD_EXT`, `slugify`, `IMG_EXTS`…).

## Fiabilisation — lot 5, seconde moitié : `MainWindow` par responsabilités (26/11)
Aucun changement visible, sauf le point ci-dessous. 109 scripts verts, rendus V3.6 inchangés.
- **`yacm_app/fenetre/`** : les ≈ 160 méthodes de `MainWindow` (2 957 lignes dans `ui.py`) sont rangées en 15 fichiers, aucun > 400 lignes : `construction` (barre d'outils, menus, raccourcis), `panneaux` (corps de la fenêtre et onglets), `etat` (accès à la carte, titre, styles), `calques`, `objets`, `rendu`, `galerie`, `sessions_ui`, `projets_ui`, `fichiers_ui`, `packs_ui`, `editeur_type`, `series_ui`, `extensions_menu`, `historique` (annuler / rétablir, sauvegarde de secours). `commun` : `slugify`.
- **`yacm_app/ui.py`** (≈ 220 lignes) ne garde que le thème Qt et la classe `MainWindow`, qui assemble les mixins et construit la fenêtre. `from yacm_app.ui import MainWindow, apply_theme` ne change pas. Les tests qui remplaçaient un dialogue visent maintenant le bon module (`fenetre.editeur_type`).
- **« Appliquer à d'autres cartes » compare à l'ouverture** : les réglages repérés « ● modifié » le sont depuis l'ouverture de la carte, et non plus depuis le dernier enregistrement. Enregistrer avant d'appliquer ne fait donc plus perdre la détection. Une carte neuve (jamais ouverte depuis un fichier) garde l'ancien comportement. Test : `tests/ui_appliquer_ouverture.py`.

## Fiabilisation — lot 6 : documentation (26/11)
Aucun changement de code. `docs/qui_fait_quoi.md` (où regarder pour chaque besoin, les deux objets `Workspace` / `MainWindow` et leurs mixins, trois parcours : rendu, enregistrement, modification d'un type) ; `docs/contribuer.md` (seuils, erreurs, interface, tests, livraison d'un lot) ; README : architecture à jour.

## Dette du pack — lot 2 : ordre de dessin explicite (26/11)
Aucun changement de rendu. Pack Warhammer Quest 0.3.34.
- `pile` écrite sur les 6 types qui n'en avaient pas (`standard`, `evenement`, `piece`, `dos_simple`, `dos_valeur`, `dos_tresor`) ; `tresor` et `equipement` la reçoivent de `standard`. Avant, 7 types sur 13 dépendaient de l'ordre d'écriture du fichier. L'ordre effectif de chaque type est identique à celui d'avant (vérifié avant / après).
- **Décision (utilisateur)** : sur `dos_valeur` et `dos_tresor`, le texte reste dessiné après les objets « dessus » ; c'est désormais écrit, pas accidentel.
- Test `tests/test_pile_explicite.py` ; `docs/ecrire_un_pack.md` : « écrivez toujours `pile` ».

## Correctif : glisser-déposer dans la galerie (26/11)
- Pendant le glissement d'une carte pour changer l'ordre, le défilement automatique au bord de la galerie ralentissait de plus en plus jusqu'à s'arrêter. `ReorderList` (déplacée dans `yacm_app/reorder_list.py`) fait maintenant son propre défilement (minuterie de 16 ms, 3 à 26 px par pas selon la proximité du bord, repère d'insertion suivi), arrêté à la fin du glissement ; celui de Qt est désactivé. Cause exacte non reproduite hors écran (un vrai glissement souris n'est pas simulable) : à confirmer à la main. Test : `tests/ui_galerie_glisser.py`.

## Dette du pack — lot 3 : `evenement` et `piece` héritent de `standard` (26/11)
Aucun changement de rendu ni d'interface (les types effectifs et les modèles d'interface sont identiques avant / après, comparés champ par champ). Pack Warhammer Quest 0.3.35.
- `evenement.json` (313 lignes) → 59 lignes ; `piece.json` → 74 lignes : chacun ne déclare plus que ses différences avec `standard`.
- Moteur : dans un type qui hérite, une clé à `null` **retire** la clé héritée (comme une instance à `null` retirait déjà l'instance entière). Nécessaire pour dire « pas de `etats.lore` ici ». Aucun type existant n'utilisait un `null` dans une instance fille.
- Effet de bord : une carte d'événement ou de pièce enregistrée avec le pack « minimal » embarque aussi `standard` (un type hérité a besoin de ses parents).
- Test `tests/test_heritage_types.py`.

## Impression : « Identique au recto » (26/11)
Pour les cartes sans dos propre, le verso reproduit le recto (formats imprimeur, feuilles et feuilles à plier ; en plié : recto des deux côtés du pli, on plie et on colle).
- Fenêtre « Export impression » : nouvelle source de dos **« Le recto (identique) »**, bouton rapide **« Recto identique pour toutes les cartes »**, et entrée **« Identique au recto »** dans la liste des dos de chaque carte du tableau (on peut mélanger avec de vrais dos). Les repères de coupe, le calage et le retournement restent ceux du verso. Choix mémorisé avec les réglages d'impression.
- Un seul rendu par carte : le verso réutilise l'image du recto (même clé dans le cache de la mise en page).
- Code : `dos_impression.RECTO`, `apparier(..., recto)`, `cle_verso` ; le tableau des cartes est sorti de `dialog_impression.py` vers `impression_tableau.py`. Tests : `tests/ui_impression_recto.py` (trois formats, un rendu par carte, PDF réel : page de verso identique au recto), `ui_impression` mis à jour (la liste des dos compte une entrée de plus).

## Dette du pack — lot 4 : héritage des styles (`etend`) (26/11)
Aucun changement de rendu ni d'interface : les 28 styles résolus sont identiques, valeur par valeur, avant et après (comparés), ainsi que les types et leurs modèles d'interface. Pack Warhammer Quest 0.3.36.
- **Moteur** (`yacm_engine/heritage.py`, nouveau ; `_deep_merge` y est déplacé) : un style peut en étendre un autre (`etend`) et reprend ses `valeurs` et `etats` ; `abstrait: true` = parent seulement, jamais proposé ; chaînes permises ; parent introuvable ou boucle = erreur du pack. Chaque style résolu porte `_ancetres`. Un `null` dans un style fils est une valeur (contrairement aux types, où il retire la clé héritée).
- **Pack Warhammer Quest** : 11 styles parents `<type>_commun.json` (dont `dos_sort_commun` → `dos_simple_commun`) ; les 28 styles ne gardent que ce qui les distingue : 608 valeurs → 370 (−39 %).
- **Embarquement** : un fichier qui utilise un style hérité emporte aussi ses parents (`fichiers._avec_parents_de_style`).
- Tests : `tests/test_heritage_styles.py` (règles de fusion, pack, embarquement) ; `docs/ecrire_un_pack.md` : « Ne répétez pas ce qui est commun : `etend` ».
- Rappel : le lot 4 de l'audit prévoyait des « valeurs par défaut du type » ; l'héritage de styles (déjà prévu à la spécification, section 6) a été préféré : même économie, fonctionne aussi pour les styles de l'utilisateur, et ne mêle pas le style au type.

## Traductions — lot 1 : fondations (27/11)
Premier lot du chantier « le logiciel et le pack en plusieurs langues » (anglais d'abord). Aucun changement de rendu pour les cartes en français.
- **Langue des cartes**, séparée de celle de l'interface : un deck porte `langue_cartes` (`deck.json`) ; chaque carte du deck la reçoit au chargement (`langue`). Le rendu (`graph.py::_en_langue`) traduit les textes imprimés d'après la section **`cartes`** de `PACKS/<pack>/LANG/<code>.json` : graphe du type, valeurs de la carte reprises du style, valeurs par défaut des nœuds. Ce que l'utilisateur tape n'est jamais traduit. Français, ou langue que le pack ne fournit pas : rendu d'origine (avec un avertissement dans le second cas). Moteur : `yacm_engine/langues.py` (mixin `LanguesPack` de `Pack`). Menu du deck › « Langue des cartes ».
- **`pack.json`** peut déclarer `langues` (code, nom, état : complète / partielle / à relire) ; sans déclaration, les fichiers `LANG` qui ont une section `cartes`.
- **`tools/langues.py`** : couverture par langue (interface, pack, cartes), `--manquants`, traductions orphelines ; **`tests/test_langues.py`** : cliquet (`tests/langues_base.json`) contre les nouveaux textes visibles hors `tr()` et les nouveaux `tr(variable)`.
- Refactor sans effet : la branche « carte sur sa marge » de `render_card` devient `_rendu_avec_marge`.
- Tests ajoutés : `test_langue_carte.py` (moteur), `ui_langue_carte.py` (deck, menu, cartes nouvelles et rechargées), `test_langues.py`.
- Mesure de départ (anglais) : interface 269 / 948 textes, pack 48 / 155, cartes 0 / 47 ; 46 textes visibles hors `tr()` et 46 appels `tr(variable)` à reprendre aux lots suivants.

## Traductions — lot 2 : interface en anglais complète (27/11)
- **`DATA/LANG/en.json`** : toute l'interface est traduite (1 272 textes, dont les textes demandés dynamiquement) ; **`PACKS/warhammer_quest/LANG/en.json`** : tous les noms, libellés et descriptions du pack (155) et les messages de l'importeur XCF. Marqué `"_etat": "complete"` : `tests/test_langues.py` échoue désormais si un nouveau `tr()` n'a pas sa traduction anglaise, ou si une traduction perd les variables (`{n}`…) de son texte.
- **Textes passés dans `tr()`** : messages du pack et des nœuds (contrôle du pack, héritage, polices), formats d'impression (« {d} dpi », « {nom} ({w} × {h} mm) » : Lettre → Letter, Légal → Legal), importeur XCF (fenêtre, remarques, avertissements, gabarits), « Aucun pack disponible ». Le français ne change pas.
- **Outils** : `YACM_TR_AUDIT=<fichier>` relève les textes réellement demandés à `tr()` pendant une exécution (les tests, par exemple) ; `python tools/langues.py en --releve <fichier>` s'en sert pour compter les traductions orphelines ; le relevé de lot a trouvé 324 textes que l'analyse statique ne voit pas (`tr(variable)`).
- **Test** `tests/ui_langue_interface.py` : fenêtre principale, menus, impression, export, bibliothèque de projets et types personnels en anglais ne montrent plus aucun texte en français.
- Importeur XCF : empreinte de l'extension mise à jour (`pack.json › extensions_exemptees`). Pack 0.3.37.
- Reste : la section `cartes` (textes imprimés) et la déclaration de la langue dans `pack.json` — lot 3.


## Traductions — lot 3 : cartes du pack en anglais (27/11)
- `PACKS/warhammer_quest/LANG/en.json › cartes` : 55 textes imprimés (vocabulaire des cartes officielles : Wounds, Move, Weapon Skill, TO HIT FOE, VALUE/GOLD, TREASURE CARD, DUNGEON ROOM, USE ONCE PER ADVENTURE…). `pack.json › langues` déclare l'anglais (`complete`) ; pack 0.3.38. Le menu « Langue des cartes » propose donc English.
- **Images traduites** : une clé de `cartes` qui est un chemin d'image (« FONDS/x.png ») le remplace par sa variante (« FONDS/x.en.png »), sans code moteur. 7 images portaient du lettrage français (bandeaux de pièce, médaillons de type de pouvoir) : variantes anglaises créées.
- **Restrictions de classe** : noms et initiales via les clés `classe.nom.<id>` / `classe.initiale.<id>` (B-E-N-S → B-E-D-W : Barbarian, Elf, Dwarf, Wizard) ; suffixe « Only ».
- Dos « ÉVÈNEMENT / DONJON » : l'ordre des mots anglais est obtenu en permutant les deux clés (« DUNGEON / EVENT »).
- Outils : `tools/langues.py` attend les clés de classes et ne signale plus les images traduites comme orphelines ; `tests/test_langues.py` §6 (cartes complètes si déclarées `complete`, images traduites présentes). Rendu comparatif FR/EN des 28 styles vérifié (aucun avertissement).

## Traductions — langue des cartes « automatique » (27/11)
- Par défaut les cartes suivent la langue de l'interface (si le pack la fournit, sinon français) ; un choix manuel dans le menu du deck › « Langue des cartes » (Français compris) l'emporte et reste dans `deck.json`. Nouvelle entrée « Automatique (langue de l'interface : …) ». S'applique aux decks existants (sans choix) et aux cartes hors deck ouvert ; l'interface change toujours au lancement suivant.
- `Workspace.langue_choisie()` (choix du deck), `langue_cartes()` (langue effective), `set_langue_cartes("auto")`. `tests/ui_langue_carte.py` couvre automatique / manuel / langue non fournie.

## Traductions — espagnol (28/11), à relire
- `DATA/LANG/es.json` (1 236 textes d'interface, `_etat: a_relire`) et `PACKS/warhammer_quest/LANG/es.json` (275 textes du pack, 55 textes de carte, 7 images `*.es.png`) ; `pack.json › langues` déclare `es` (`a_relire`) ; pack 0.3.39. Vocabulaire tiré du livret de règles officiel espagnol (Heridas, Movimiento, Habilidad de Armas / de Proyectiles, Fuerza, Resistencia, Iniciativa, Ataques, HA ENEMIGO / PARA IMPACTAR, Estancia de Objetivo, Corredor, Mazmorra, Cartas de Hechizo, Bárbaro / Hechicero / Enano / Elfo) et des livrets de règles avancées et de jeu de rôle (« Tira de nuevo… Carta de Evento », « utilizable una vez por aventura »).
- Initiales de classe B-E-N-H (Bárbaro, Elfo, eNano, Hechicero) : à valider. Les sorts s'appellent Hechizo (type de carte « Pouvoir » = Hechizo).
- Corrections annexes : étiquettes des marges d'impression distinctes de « G » (gras) ; info-bulle « Langue des cartes » mise à jour (suit l'interface par défaut). `tests/ui_langue_es.py`.

## Première utilisation : choix de la langue (28/11)
- Au tout premier lancement (aucune `langue` dans `USERDATA/config.json`), une boîte « Language · Langue · Idioma » propose les langues sous leur propre nom (« beta » si le fichier LANG n'est pas `complete`) ; la langue du système est présélectionnée (anglais à défaut). Le choix est enregistré, l'interface démarre dans cette langue et les cartes la suivent (langue des cartes automatique). La question n'est plus posée ; le bouton « Langue » de la barre d'outils permet de changer.
- `yacm_app/dialogs/langue.py` (`LangueDialog`), `i18n.etat()`, `APP.py::_langue_choisie`, `tests/ui_premier_lancement.py`.

## Documentation réécrite (28/11) — lots 1 et 2
- Anciens documents déplacés dans `docs/archives/` (avec `INDEX.md`) ; `README.md` réduit à une porte d'entrée.
- Nouvelles pages : `docs/demarrer/` (4 pages), `docs/utiliser/` (13 pages), `docs/glossaire.md`, gabarit `docs/_modele.md`, ordre dans `docs/parcours.json`.
- `tools/doc_site.py` (site HTML sans dépendance, recherche), `tools/doc_captures.py` (captures hors écran dans `docs/images/`), `tests/test_documentation.py` (en-têtes, liens, images, longueur, libellés cités présents dans l'application).

## Documentation — lot 3 (28/11)
- `docs/creer/` : comprendre un pack, copier et adapter un type, éléments et tables, écrire un pack, ajouter une langue, extensions. Correction de la page « Importer depuis GIMP » (chemin de menu réel).

## Documentation — lot 4 (28/11)
- `docs/contribuer/` (architecture, règles et tests, publier une version) et `docs/reference/` (menus et raccourcis, formats de fichiers et dossiers, `pack.json`, types / styles / éléments, limites connues, questions fréquentes). Le test de documentation vérifie aussi les libellés de la page des menus.

## Documentation — lot 5 (29/11)
- `docs/agent/` : guide pour un agent IA (`SKILL.md` : vocabulaire, règles de sécurité, outils en ligne de commande, méthode) et quatre recettes (ajouter une langue, créer un pack, importer des XCF, diagnostiquer). Même pages que le site : un nouveau parcours « Pour un agent IA ».

## Rangement des exemples (29/11)
- `tests/packs_preuve/cartes_classiques` → `exemples/cartes_classiques` ; `tests/data` → `exemples/installation` (deck allégé et images de référence du test d'installation). Tests, outils, documentation et `CREER_RELEASE.bat` mis à jour : la release USER n'embarque plus `tests/`.
- `CREER_RELEASE.bat` : menu (nettoyer, release USER / DEV).

## Image personnalisée dans une liste d'images (30/11)
- Réglages ⚙ d'une liste d'images (type personnalisé) : case « Proposer aussi une image personnalisée, nommée : ». Sur la carte, le choix correspondant affiche « Choisir une image… » (bibliothèque d'images) ; l'image voyage dans un deck. Nœud `image_choix` : option `libre: true` + entrée `perso`. Réglage `image_libre` de `regler_element`. Tests : `test_image_perso`, `ui_image_perso`.

## Cohérence des écrans, lots 1 et 2 (30/11)
- Fenêtre « Ajouter un élément au type » : case « Proposer un choix « Autre » » pour les listes de textes et d'images (nouveau type de question `autre` dans les recettes), identique à celle des réglages ⚙. Nom par défaut « Autre… » pour les deux.
- Nouvelle recette « Texte fixe » (contenu définitif, `fixe: ["contenu"]`). Libellés : « Liste de textes », « Liste d'images », « Champ de texte (titre, ligne) ». Identifiants internes inchangés.
- Tests : `test_autre_creation`, `ui_autre_creation`.

## Cohérence des écrans, lot 3 (30/11)
- Un seul éditeur de liste (`yacm_app/editeur_choix.py`) pour la fenêtre « Ajouter un élément au type » et les réglages ⚙ : nom affiché, texte ou aperçu de l'image, ▲ ▼ ✕, ajout de plusieurs images à la fois. À la création, une liste de textes peut maintenant avoir un nom affiché distinct du texte.
- Moteur : la question `lignes` d'une recette accepte aussi une liste de `{libelle, texte}` (`recettes._preparer_lignes`) ; les noms en double sont dédoublés.
- Allègement de `recettes.preparer` et de `BibliothequeDialog` (une méthode par type de question) : la base de la mesure de qualité est resserrée.
- Test : `ui_editeur_choix`.

## Cohérence des écrans, lot 4 (30/11)
- Fenêtre ⚙ : ce qui est propre à l'élément (liste de choix et « Autre… », ou table, colonne, saisie) vient juste après le nom ; « Modifiable sur les cartes », verrou et affichage par défaut suivent. Zone des choix plus haute. Les autres éléments gardent l'ordre habituel. Test : `ui_ordre_engrenage`.

## Impression : bord blanc symétrique (30/11)
- Fenêtre « Export impression » : nouveau mode de bord blanc « Symétrique (horizontal / vertical) » (gauche = droite, haut = bas), entre Automatique et Manuel. Valeur envoyée au moteur : `[h, v, h, v]` (aucun changement de moteur) ; mémorisée dans `bord_hv_mm`.
- La partie bord blanc de la fenêtre est extraite dans `yacm_app/impression_bord.py` (`BordBlancMixin`). Test : `ui_impression` (mode symétrique, mémorisation).

## Cohérence des écrans, lot 5 (30/11)
- Éditeur de type : sous chaque élément de la liste « Éléments du type », une ligne de résumé (« 3 texte(s) · « Autre » autorisé », « définitif : texte », « optionnel »…). Calcul dans `types_perso.resume_element` ; ligne extraite dans `yacm_app/ligne_element.py`. Test : `ui_resume_element`.

## Audit du code et résolutions d'export (02/12)
- Correctif : deux boucles de dédoublonnage de noms de choix (`recettes._preparer_images`, `types_perso/reglage._regler_liste`) pouvaient tourner sans fin quand le nom « suffixé » existait déjà (ex. choix `a`, `a_3`, `a`). Le suffixe avance désormais à chaque tour. Test : `test_dedoublonnage`.
- Export PDF : résolutions 800 et 1200 dpi, et « Personnalisé… » (72 à 2400 dpi). Le moteur borne la résolution (`impression.borner_dpi`), refuse une carte de plus de 120 Mpx, et réduit le nombre de cartes gardées en cache à haute résolution. Tests : `test_impression`, `ui_impression`.
- Export : la remontée des types parents s'arrête sur un cycle d'héritage.

## Impression : traits de coupe prolongés (02/12)
- Fenêtre « Export impression » : case « Prolonger les traits de coupe jusqu'aux bords de la page ». Chaque ligne de coupe (gauche/droite de chaque colonne, haut/bas de chaque ligne) continue dans la marge jusqu'au bord de la feuille ; le verso suit le calage, une colonne ou une ligne incomplète est prolongée depuis sa dernière carte. Réglage mémorisé ; sans objet pour les feuilles à plier.
- Moteur : `yacm_engine/traits_page.py` (`prolonger_traits`), paramètre `prolonger` de `mise_en_page.dessiner_page` / `apercu_page` / `ecrire_pdf`. Tests : `test_traits_page`, `ui_impression`.

## Première publication GitHub (v0.0.1, 02/12)
- Ajout de `LICENSE` (MIT) et `MENTIONS.md` (projet de fans non officiel, contenu du pack hors licence MIT, procédure de retrait, polices et dépendances), mentions dans le `README`.
- Ajout d'un `.gitignore` ; étapes de publication GitHub dans `docs/contribuer/publier-une-version.md` (tag `v0.0.1+<horodatage>`).

- Documentation d'installation corrigée (Python à installer soi-même ; le dossier `PYTHON` n'est plus supposé fourni) dans le `README` et `docs/demarrer/installer-et-lancer.md`.

- Transparence sur l'usage de l'IA dans le développement : section dans le `README` et dans `MENTIONS.md`.

## Anciens fichiers et packs mis à jour (03/12)
- Correctif : à l'ouverture d'un fichier dont le pack embarqué diffère du pack installé, ses images remplaçaient celles du pack installé même avec « Utiliser la version installée » (cas : pack « conseillers » 0.3.2 qui corrige `cadre_argent.png`, deck créé avec la 0.3.1 qui gardait l'ancien cadre, coins du bas arrondis). Une image du fichier n'est désormais copiée dans sa couche que si le pack actif ne l'a pas : « version installée » montre les images installées, « pack du fichier » celles du fichier ; les images personnalisées du fichier restent servies par le fichier. Test : `test_choix_pack_images`.

## Collections : listes de choix partagées (03/12, branche d'exploration)
- Fenêtre **Collections…** (Fichier › Avancé) : toutes les collections du pack (entrées, droits, éléments lecteurs, entrées de l'utilisateur et du fichier), « Mes entrées… », « Tout importer du fichier » ; pour un pack installé par l'utilisateur, l'auteur crée / règle (nom, description, « Autre », droits) / supprime des collections et modifie leurs entrées dans le pack lui-même (`collections_auteur.py`, `collection_auteur_dialog.py`, `collections_dialog.py`) ; un pack livré reste en lecture seule. Tests : `test_collections_auteur`, `ui_collections_gestion`.
- Packs installés : boutons **Exporter…** (archive `.zip` relue par « Importer un pack… », tout pack) et **Supprimer…** (pack installé par l'utilisateur seulement, jamais le pack ouvert ; données gardées par défaut, case pour les supprimer ; un pack livré du même nom reprend sa place) dans « Changer de pack » (`yacm_engine/gestion_packs.py`, `Workspace.export_pack` / `delete_pack`). Test : `test_gestion_packs`.
- Correction : le choix « Autre… » d'une liste de collection se règle maintenant par élément (⚙ : retirer, renommer, ou suivre la collection) ; jeton `$collections.<id>#sans_autre` / `#autre=<nom>` (`collections_pack.lire_jeton`, `ecrire_jeton`, `avec_autre`). La case « Autoriser l'utilisateur à gérer la collection » ne concerne que le bouton « … ».
- Nouveau : une **collection** est une liste de choix nommée (`collections/<id>.json` du pack : `valeur`, `libelle`, `image`, `texte`, choix « Autre… », `droits`) que plusieurs éléments lisent par `"options": "$collections.<id>"` au lieu de recopier la liste. Moteur : `yacm_engine/collections_pack.py` (lecture, fusion, jeton), `collections_edition.py` (opérations).
- Écarts de l'utilisateur dans `USERDATA/DONNEES/<pack>/collections/<id>.json` (ajouts, surcharges, masques, ordre), images dans `images/COLLECTIONS/<id>/` : le pack n'est jamais modifié, « restaurer » retire l'écart, une mise à jour du pack garde les entrées de l'utilisateur. Les `droits` du pack s'appliquent même à un fichier écrit à la main.
- Interface : bouton **…** à côté d'une liste fournie par une collection (fenêtre : ajouter, modifier, dupliquer, ordre, masquer / afficher, restaurer, supprimer, recherche) ; une entrée masquée disparaît des listes mais reste affichée sur les cartes qui l'utilisent ; une entrée ajoutée est choisie sur la carte. Éditeur de type : recettes « Liste d'images d'une collection » et « Liste de textes d'une collection », réglage ⚙ qui indique la source (la liste ne se modifie plus dans l'élément).
- « Texte au choix » : nouvelle sortie `valeur`, qu'une image au choix peut reprendre par un lien pour rester synchronisée avec le texte.
- Partage : un type qui lit une collection reste lié au pack qui la fournit (import refusé sinon).
- Lot 4 — partage et droits : les cartes / decks emportent les entrées des collections utilisées, figées dans le fichier (`collections_fichiers.py`, dossier `collections_fichier/` ; « (du fichier) », lecture seule, dupliquables ; la valeur de l'utilisateur prime) ; export / import `.yacmlib` (`collections_partage.py`, rien n'est remplacé, droits respectés, images contrôlées) ; droits affichés en clair avec infobulle sur les boutons grisés ; case ⚙ « Autoriser l'utilisateur à gérer la collection depuis la carte » (`ui.gestion_collection`). Les écarts de l'utilisateur sont maintenant dans `collections_utilisateur/` (migration automatique) ; une valeur ajoutée reçoit un suffixe aléatoire pour éviter les collisions entre utilisateurs. Reprise d'une entrée du fichier : boutons **Importer dans ma collection** / **Tout importer du fichier** (`collections_edition.adopter`, même valeur, les cartes ne changent pas). Tests : `test_collections_fichiers`, `test_collections_partage`.
- Tests : `test_collections`, `test_collections_types`, `ui_collections`. Étude : `claude/etude_bibliotheques_dynamiques_2026-12-03.md` (nom retenu : « Collection », « Bibliothèque » désignant déjà la bibliothèque d'éléments de l'éditeur de type).

## Rangée de symboles d'une collection (05/12, branche bibliothèques dynamiques)
- Nouveau nœud `symboles` : une liste de valeurs d'une collection dessinées côte à côte dans une zone (taille commune, alignement, espacement, maximum). Recette « Rangée de symboles d'une collection » dans l'éditeur de type.
- Interface : une icône par symbole (clic = changer ou retirer), « + » pour en ajouter, bouton « … » de la collection ; chaque ajout ou retrait est une étape d'historique.
- Une entrée de collection utilisée dans une liste de symboles ne peut plus être supprimée ; les entrées de l'utilisateur voyagent dans le fichier comme pour les autres listes.
- Test : `tests/ui_symboles.py`. Première brique des blocs dynamiques (étude du 05/12, lot 1).

### Correctif : fichier avec un type personnel absent (05/12)
- Un deck ou une carte faits avec un type personnel d'un autre ordinateur, ouverts avec le même pack installé, ne trouvaient pas leur type (le pack installé passait avant celui du fichier). L'ouverture le détecte et propose « Utiliser le pack du fichier » (lecture seule) ou « Importer le type dans mes types » : le type devient un de vos types personnels avec son identifiant d'origine (les cartes le retrouvent), et une collection qu'il lit et que le pack n'a pas est recréée si le pack est modifiable. Test : `tests/test_types_absents.py`.

## Conteneur de blocs : liste homogène (05/12, branche bibliothèques dynamiques, lot 2)
- Nouveau nœud `conteneur_blocs` : des blocs répétables (instances `{id, modele, actif, valeurs}` rangées dans une seule valeur de la carte), chacun décrit par un modèle JSON du type (lignes de champs : texte, texte riche, symboles d'une collection, séparateur). Mesure puis placement : taille de texte commune, modes compact / centré / réparti, avertissement de débordement, poignée de sélection par bloc.
- Éditeur : cadre par bloc (actif, monter, descendre, dupliquer, supprimer), ajout, symboles à icônes, « Comme sur la carte » ; une étape d'historique par opération, une frappe continue = une étape.
- Recettes « Liste de descriptions (blocs répétables) » et « Liste d'attaques (symboles d'une collection) ». Les collections lues par les modèles voyagent avec le fichier ; une entrée utilisée dans un bloc ne peut pas être supprimée.
- `Ctx.resoudre` (API des nœuds) lit un jeton ou un lien. Test : `tests/ui_conteneur_blocs.py`.

### Correctifs après essais (05/12)
- Import d'un type embarqué : la collection recréée reçoit aussi les entrées et les images que le fichier emporte (elle restait vide).
- Conteneur de blocs : une zone sans bloc reste sélectionnable et réglable sur la carte ; l'éditeur porte le nom de l'élément et dit qu'il n'y a pas de bloc.
- Recette « Rangée de symboles d'une collection » : la zone de départ ne dépasse plus 80 px de haut (elle reprenait la taille d'une grande image).

## Conteneur de blocs : déclarer les modèles dans l'éditeur de type (05/12, lots 3 et 4)
- L'engrenage d'un conteneur de blocs ouvre « Modèles de blocs… » : modèles (nouveau, renommer, dupliquer, supprimer), lignes et champs (texte, texte riche, symboles d'une collection, séparateur ; libellé, place dans la ligne, taille, couleur, collection, « comme sur la carte »), et réglages du conteneur (espacement, tailles de texte). Plusieurs modèles par conteneur.
- Moteur : `types_perso.blocs` (lecture, validation claire avant toute écriture, lien `contexte` et ordre d'évaluation posés automatiquement) ; réglage `blocs` de `regler_element`. Les valeurs saisies sur les cartes ne sont jamais touchées.
- Nouvelle recette « Blocs répétables (modèles à définir) ». Test : `tests/ui_blocs_modeles.py`.

### Correctifs — blocs : séparateurs et images de collection
- Éditeur de blocs : ajouter un bloc dont le modèle contient un séparateur ne plante plus (`KeyError: 'id'`).
- Rendu : un séparateur placé dans une ligne avec d'autres champs est ignoré au lieu de faire échouer le rendu.
- Une image d'entrée de collection introuvable dans le pack n'est plus une erreur bloquante (« Ce pack contient des erreurs » empêchait d'ouvrir le pack) : elle est notée dans le journal.
- Blocs : une ligne de modèle qui mêle un texte riche, un séparateur et d'autres champs se dessine correctement (le texte riche devient un texte d'une ligne, le séparateur disparaît) ; avant, le nœud « blocs » échouait (`'police'`) et seul le premier bloc apparaissait.
- Blocs : un texte riche placé à côté d'autres champs occupe le reste de la ligne et passe à la ligne automatiquement (il n'était qu'une ligne tronquée).
- Blocs : les textes riches de l'éditeur ont les boutons Gras / Italique / Souligné (Ctrl+B / I / U), comme les autres textes riches.
- Blocs : chaque champ de texte ou de texte riche peut avoir sa police (et le texte riche sa taille et sa couleur) dans « Modèles de blocs… » ; la police de l'ensemble des blocs s'intitule désormais « Police des blocs » dans l'onglet Style.
- Blocs : « Couleur du texte » dans l'onglet Style (couleur de l'ensemble des blocs, comme les autres éléments) ; dans « Modèles de blocs… », la couleur d'un champ se choisit avec le sélecteur des autres éléments (« × » : la couleur des blocs).

## Audit avant validation de la branche (05/12)
- **Sécurité** : un fichier `.yacmcard` / `.yacmdeck` piégé ne peut plus écrire hors du pack à l'import d'un type personnel : l'image d'une entrée de collection doit être `COLLECTIONS/<collection>/<nom>` (sinon elle est ignorée), l'identifiant d'une collection ne peut plus servir de chemin, et l'archive est bornée (`check_zip_limits`). Test : `tests/test_types_absents.py`.
- **Blocs** : un bloc dont le modèle a été retiré reste dans la carte (masqué) au lieu d'être effacé à la prochaine modification ; les identifiants de blocs sont toujours uniques ; valeurs de symboles, champs sans identifiant et modèles mal formés ne font plus échouer le rendu ni les réglages (refus avec un message).
- **Divers** : titre de `LibraryDialog` sans traduction figée à l'import, doublon retiré dans `tools/langues.py`, typage de `types_absents`.
- Documentation : page « Remplir une carte » (blocs et symboles), glossaire, référence des éléments.

## Couleurs nommées : favoris avec un nom, couleurs du pack (06/12)
Lot 1 des palettes (étude `claude/etude_palettes_couleurs_degrades_2026-12-06.md`, inventaire dans `claude/etude_palettes_lot0_inventaire_2026-12-06.md`) : les couleurs unies rejoignent la bibliothèque de dégradés, avec les mêmes couches (pack, utilisateur).
- **Pack** : dossier `couleurs/` (un JSON `{nom, couleur, ordre}` par couleur) ; une couleur illisible est signalée et écartée ; un ajout de l'utilisateur ne remplace jamais une couleur du pack (même identifiant avec un autre contenu : entrée à part, « (perso) »). Code dans `yacm_engine/couleurs_nommees.py`.
- **Utilisateur** : **favoris nommés** (`couleurs/` du dossier utilisateur du pack, sans limite de nombre) ; un clic droit sur une couleur récente demande le nom ; clic droit sur un favori : Renommer / Supprimer. Les anciens favoris (liste de codes sans nom dans `config.json`) sont migrés une fois, nommés par leur code.
- **Menu de la pastille** : sections Dégradés du pack / Mes dégradés / Dégradés de ce fichier, puis Couleurs du pack, Favoris (avec leur nom), Récentes. Une couleur choisie par son nom garde ce nom dans la carte (repère d'affichage ; la carte garde sa couleur en ligne).
- Code du sélecteur déplacé dans `yacm_app/widgets_peinture.py` (`widgets.py` repasse sous sa limite).
- Pas encore : droits du créateur de pack, lien carte ↔ entrée et boîte « toutes les cartes / cette carte », boîte de conflit (lots 2 à 4).
Tests : `tests/ui_couleurs_nommees.py` (nouveau), `tests/ui_degrades.py` adapté.


## Palettes : droits du créateur de pack (06/12)
- **`palettes` dans `pack.json`** : `{"degrades": {"ajouter": false}, "couleurs": {"ajouter": true}}`. `ajouter` (vrai par défaut) autorise ou non l'utilisateur à créer ses propres dégradés / couleurs nommées ; ce qu'il possède déjà reste utilisable, renommable et supprimable. Clé validée par le contrôleur de pack.
- **`"modifiable": false`** dans un fichier de `degrades/` : le dégradé du pack ne peut pas servir de point de départ à une modification (« Modifier ce dégradé… » grisé).
- Interface : « Nouveau dégradé… » grisé et case « Enregistrer dans mes dégradés » masquée si le pack interdit l'ajout (le dégradé ne vaut alors que pour la carte) ; ajout d'un favori refusé avec un message. API : `save_degrade` / `save_couleur` lèvent `PermissionError` pour une création interdite.
- Test : `tests/ui_droits_palettes.py`.


## Palettes : cartes liées à mes dégradés (06/12)
- Une carte qui utilise **un de mes dégradés** garde, avec ses repères (inchangés pour le rendu), une clé `ref` vers lui (`yacm_engine/references_palettes.py`). Les dégradés du pack ne sont pas liés.
- **Modifier ce dégradé…** depuis une carte, sur un de mes dégradés : boîte *Pour toutes les cartes* (le dégradé change et les cartes du projet ouvert suivent) / *Seulement cette carte* (copie détachée, sans `ref`) / *Créer un nouveau dégradé* / *Annuler*.
- Modifier un dégradé depuis la bibliothèque (clic droit › Modifier…) met à jour d'office les cartes du projet ouvert qui l'utilisent.
- Limites : seul le projet ouvert est parcouru ; les cartes des autres projets suivront à l'ouverture (lot suivant).
- Test : `tests/ui_references_palettes.py`.


## Palettes : conflit de dégradé à l'ouverture d'un projet (06/12)
- Si le projet ouvert porte **une autre version** d'un de mes dégradés (même identifiant, contenu différent ; le chargeur du pack la range à part sous `<id>~fichier`), une boîte montre les deux versions côte à côte : *Garder ma version* (la copie du projet est remplacée et les cartes liées suivent), *Utiliser celle du fichier* (elle remplace ma version), *Garder les deux* (celle du fichier devient une entrée « (fichier) » sous un autre identifiant, ses cartes sont détachées), *Plus tard* (rien n'est tranché). Case « Appliquer à tous les conflits de ce projet ».
- La détection a lieu à l'ouverture d'un projet de « Mes projets » **et** d'un deck ouvert depuis un fichier (`.yacmdeck`, exemples) ; pas encore pour une carte seule ouverte depuis un fichier.
- Un conflit n'existe jamais pour un dégradé du pack (le pack prime) ni quand les contenus sont identiques.
- Moteur : `yacm_engine/conflits_palettes.py` ; espace de travail : `conflits_degrades`, `resoudre_conflit_degrade` ; rappel `apres_ouverture_projet` appelé à chaque ouverture de projet.
- Test : `tests/ui_conflits_palettes.py`.


## Palettes : fenêtre « Dégradés et couleurs » et doc créateur (06/12)
- *Fichier › Avancé › Dégradés et couleurs…* (et, en bas du menu d'une pastille, « Dégradés et couleurs… ») : un onglet Dégradés, un onglet Couleurs, classés *Du pack* / *Les miens* / *Du fichier ouvert*. Nouveau, Modifier, Dupliquer, Renommer, Supprimer ; un bouton refusé est grisé et la raison s'écrit sous la liste (pack qui interdit l'ajout, entrée du pack ou du fichier, dégradé verrouillé 🔒).
- Une entrée du pack ou du fichier se **duplique** (nom « … (copie) ») pour devenir la mienne, si le pack autorise l'ajout. Modifier un de mes dégradés depuis la fenêtre met à jour d'office les cartes du projet ouvert qui l'utilisent ; modifier une de mes couleurs ne change pas les cartes (pas de lien pour les couleurs).
- Code : `yacm_app/espace/palettes.py` (`raison_refus`, `dupliquer_entree`, `modifier_couleur`), `yacm_app/dialogs/palettes_dialog.py`.
- Doc créateur : nouvelle page `docs/creer/degrades-et-couleurs.md` (écrire les entrées, `palettes`, `modifiable`, ce que voit l'utilisateur, conflits).
- Test : `tests/ui_palettes_gestion.py`. Base des textes dynamiques passée à 61 (`tests/langues_base.json`).


## Palettes : import / export CSV de dégradés, carte à jour sans changer de carte (06/12)
- **Correction** : quand un de mes dégradés change (bibliothèque ou fenêtre de gestion), la carte ouverte, ses aperçus et la galerie se mettent à jour aussitôt (avant : il fallait changer de carte). Rappel `sur_propagation` du `Workspace` ; test `tests/ui_propagation_fenetre.py`.
- **Import et export CSV** (onglet Dégradés de la fenêtre) : `NOM_DU_DEGRADE;VALEUR1;POSITION_DU_SLIDER_VALEUR_1;VALEUR2;POSITION_DU_SLIDER_VALEUR_2`, UTF-8 (BOM, s'ouvre dans un tableur) ; lecture aussi en codage Windows ; au-delà de deux repères, colonnes par paires `VALEUR3;POSITION…`. L'import ajoute à mes dégradés (doublon exact ignoré, nom pris : « (importé) »), liste chaque ligne invalide avec son numéro, et est refusé si le pack interdit d'ajouter. L'export propose « Les miens » ou « Tous (pack compris) ».
- Code : `yacm_engine/degrades_csv.py`, `PalettesMixin.importer_degrades_csv` / `exporter_degrades_csv`. Test : `tests/ui_degrades_csv.py`.


## Palettes : cases à cocher et choix à l'import (06/12)
- Chaque entrée de la fenêtre « Dégradés et couleurs » a une **case à cocher** ; « Tout cocher » / « Tout décocher ». **Supprimer** et **Dupliquer** visent les entrées cochées (à défaut, l'entrée choisie ; seules les miennes se suppriment, `supprimer_entrees`) ; **Exporter en CSV** exporte les dégradés cochés (sans case cochée : « Les miens » / « Tous »).
- **Import CSV avec choix** : une fenêtre (`ImportDegradesDialog`) liste les dégradés du fichier avec aperçu et case ; ceux qui sont déjà à moi sont décochés ; bouton « Importer (N) » ; lignes invalides rappelées. API : `lire_degrades_csv`, `importer_degrades`.
- Tests : `ui_palettes_gestion.py` et `ui_degrades_csv.py` étendus.


## Audit de robustesse et de généricité du chantier palettes (06/12)
- **Un fichier de dégradé invalide ne casse plus le chargement du pack** : un `nom` qui n'était pas du texte faisait échouer le tri des entrées (pack inutilisable) ; les dégradés sans deux repères lisibles sont maintenant signalés et écartés (`yacm_engine/entrees_palette.py`). Le tri des entrées tolère des `ordre` / `groupe` / `nom` de mauvais type pour tous les dossiers (types, styles…).
- **Identifiants sûrs** : un `id` lu dans un fichier (donc dans un deck reçu) qui contient `/`, `\`, `..` ou un octet nul est remplacé par le nom du fichier (il sert à fabriquer des chemins).
- **`palettes` mal formée** dans `pack.json` (liste, nombre…) : plus d'exception dans les menus, les droits restent ouverts, le contrôleur signale.
- **CSV hostile** : fichier limité à 5000 lignes et 2 Mo, cases démesurées, octet nul, fichier binaire refusés avec un message clair (au lieu d'une exception) ; noms nettoyés des caractères de contrôle et limités à 120 caractères.
- **Rappels de la fenêtre** (`apres_ouverture_projet`, `sur_propagation`) : une erreur est journalisée et n'empêche plus l'ouverture du projet ni la propagation.
- Généricité : aucun terme du jeu dans le code ajouté ; fenêtre, menu, import et export vérifiés sur un pack sans dossier `degrades/` ni `couleurs/`.
- Cliquet qualité : base réécrite pour les deux garde-fous `except Exception` aux frontières des rappels.
- Test : `tests/ui_robustesse_palettes.py`.

## Étape 2 : grille optionnelle, repères et aimantation (11/12)
- **Barre d'aides** au-dessus de l'aperçu : Grille (affichage), Aimanter (indépendant), pas en mm ou px (conversion en direct), Repères, Zone de sécurité (retrait en mm). Réglages mémorisés dans `config.json` (`aide_edition`) ; rien n'est écrit dans les cartes ni dessiné à l'export.
- **Aimantation** au déplacement et au redimensionnement (éléments non tournés, sans conservation de proportions) : repères d'autres éléments > bords, milieu et zone de sécurité de la carte > grille ; seuil de 6 px d'écran ; Alt suspend ; trait de repère pendant le geste ; Maj + flèche = un pas de grille quand Aimanter est actif. Remplace l'ancien collage fixe sur le milieu de la carte (maintenant un repère parmi d'autres, désactivable).
- Code : `yacm_engine/aimantation.py` (calcul pur), `yacm_app/apercu_aimant.py` (aperçu, barre, réglages), `yacm_app/fenetre/aide_edition.py` ; point d'extension `Preview._ajuster`. Tests : `test_aimantation`, `ui_aide_edition`.

## Correctifs de l'étape 1 : ordre des calques, annulation d'application (11/12)
- **Ordre des calques** (▲ ▼) : un calque verrouillé ne bloque plus les autres. Avant, il gardait sa place dans la liste et l'élément qu'on montait n'échangeait qu'avec un autre élément libre (une image pouvait « sauter » tout en haut) ; maintenant le déplacement est toujours d'un cran, devant ou derrière le voisin immédiat, verrouillé ou non. Un calque verrouillé reste non déplaçable lui-même.
- **« ↩ Annuler l'application (n cartes) »** : le bouton restait visible après la fermeture du deck ; il disparaît dès qu'on n'est plus dans le deck où l'application a eu lieu.
- **Alignement** : la liste « Aligner sur » n'est reconstruite que si elle change (un menu ouvert n'est plus perturbé) et un message explique pourquoi les boutons sont grisés (élément verrouillé, ou sans position).

## Correctif critique : « Enregistrer sous » (11/12)
Les deux questions de la fenêtre (carte seule ou projet entier ; pack minimal ou complet) étaient des boutons radio de même parent : cocher l'un décochait l'autre question, et valider sans choix pour la 2e question plantait (`StopIteration`, vu dans `debug.log`). Chaque question a désormais son propre groupe (`QButtonGroup`) ; `choice()` retombe sur « minimal » au lieu de planter. Test : `ui_enregistrer_sous`.

## Alignement des éléments et du texte (11/12)
Première étape du chantier « mode éditeur » (plan : `claude/plan_mode_editeur_2026-12-11.md`).
- **Onglet Calques** : six boutons (gauche, centre, droite, haut, milieu, bas) alignent l'élément sélectionné sur la carte ou sur un autre élément (menu « Aligner sur »). Rectangle englobant pour un élément tourné ; taille et angle inchangés ; une étape d'historique par clic ; grisé si verrouillé ou sans position. Géométrie pure dans `yacm_engine/alignement.py`, interface dans `yacm_app/fenetre/alignement.py`.
- **Texte court** (nœud `texte_ajuste`) : entrées `alignement` (gauche / centré / droite) et `alignement_v` (haut / milieu / bas), exposées dans l'onglet Style par les recettes Champ de texte, Texte fixe, Liste de textes et Valeur de table. Défaut = rendu d'avant (centré).
- **Texte riche** (nœud `flux_texte`) : entrée `alignement` (défaut : à gauche), exposée par la recette Texte riche.
- Correctif : une liste déroulante de l'onglet Style (`widget: choix`) prend maintenant la valeur par défaut de son entrée (et non la première option) quand la carte n'a pas de valeur.
- Tests : `ui_alignement`, `test_alignement_texte`, `ui_alignement_texte`.

## Fenêtres mémorisées, menus Gérer et Aide (11/12)
- **Géométrie mémorisée** (`yacm_app/geometrie.py`) : la fenêtre principale et chaque fenêtre de dialogue redimensionnable se rouvrent à la taille et à la position où on les a laissées (`config.json`, clé `fenetres`). Une position qui ne tient plus sur aucun écran est ignorée. Les fenêtres système (couleur, fichier, message) et les dialogues à taille fixe ne sont pas suivis.
- **Menu « Gérer »** dans la barre d'outils : changer de pack, types personnels, collections, dégradés et couleurs, profils d'impression (les mêmes actions que sous *Fichier › Avancé*).
- **Menu « Aide »** : documentation (F1), glossaire, menus et raccourcis, À propos.
- **« Dupliquer la carte »** apparaît en bas de la flèche de « Nouvelle carte » (Ctrl+D inchangé).
- Vocabulaire : la fenêtre s'appelle « Dégradés et couleurs » comme son menu ; « profils d'impression (PDF) » partout.
- Règles de dialogue (boutons, messages de réussite, géométrie) notées dans `docs/contribuer/regles-et-tests.md`.

## Cohérence de l'interface : images, couleurs, confirmations (11/12)

Revue du code : la même tâche doit se faire du même geste partout (`claude/revue_coherence_ui_2026-12-11.md`).
- **Choisir des images : toujours la bibliothèque d'images.** Les quatre écrans qui ouvraient le sélecteur de fichiers passent par elle : « Ajouter un élément » (image fixe, liste d'images), les réglages ⚙ des listes d'images, l'éditeur de tables et les entrées de collection. La bibliothèque accepte maintenant la **sélection multiple** (Ctrl ou Maj) ; « Importer… » y ajoute des fichiers du disque. L'option « Couleur unie… » de la bibliothèque, sans appelant, est retirée.
- **Choisir une couleur : le menu des couleurs du pack, de vos favoris et des récentes** (celui des styles) pour la couleur de la marge, le cadre et le fond d'un encart, le fond perdu et le fond de la planche, puis « Couleur unie… » pour les autres. La transparence n'est proposée que pour le fond d'un encart (elle était ignorée pour la couleur du cadre).
- **Suppressions et remplacements : « Annuler » par défaut.** 23 questions n'avaient pas de bouton par défaut (Entrée acceptait) : suppressions de dégradés, d'entrées de palette ou de collection, de profils, de types, d'éléments, d'images, de cartes, de couleurs et dégradés favoris ; remplacement d'un pack, d'un style, de fichiers exportés. Les autres questions donnent aussi leur bouton par défaut.
- **Une seule teinte d'avertissement** (`couleurs_ui.AVERTISSEMENT`) à la place de deux oranges et de 15 couleurs écrites en dur.
- Garde-fous : `tests/test_coherence_ui.py` (chaque question a son défaut, plus de sélecteur de fichiers pour les images ni de `QColorDialog` hors éditeurs, plus d'orange en dur) et `tests/ui_selecteurs_coherents.py`.

## Marge : arrondi des coins (11/12)

- Nouveau réglage « **Arrondir les coins** » (case + rayon en px) dans la section Marge de l'onglet Style. Les angles du dessin sont arrondis avant d'être posés sur la marge, dont la couleur remplit les coins ; les bords droits restent identiques au pixel près.
- Le rayon (`rayon` dans `marge`) s'hérite comme le reste de la marge (pack › type › style › carte) : une carte peut redresser les coins d'un style qui les arrondit (`rayon: 0`). Il est enregistré avec « Enregistrer comme style ».
- Sans effet quand la marge est à 0 px (case grisée) ; un rayon trop grand est ramené à la moitié du plus petit côté du dessin. Par défaut, coins droits : aucune carte existante ne change.
- Tests : `tests/test_marge_arrondie.py` (moteur) et `tests/ui_marge.py` (case, rayon, héritage).

## Dépendances déclarées, version du pack, tests ignorés (09/12)

Un audit indépendant a relevé trois points : NumPy utilisé sans être déclaré, la version du pack inchangée malgré un rendu différent, un test pouvant être ignoré sans que le bilan le dise.
- L'application n'a jamais eu besoin que de PySide6. Mais `tests/test_pastille_or.py` importait NumPy : sur une installation propre (PySide6 seul), la suite de tests échouait. Le test s'en passe désormais (lecture des pixels via Qt).
- Les outils `tools/recadrer_images_pack.py` (Pillow, NumPy) et `tools/alleger_deck.py` (Pillow) ont leurs dépendances dans le nouveau `requirements-dev.txt`, et s'arrêtent sur un message clair si elles manquent au lieu d'une trace d'erreur.
- Nouveau garde-fou `tests/test_dependances.py` : tout import tiers hors `tools/` doit figurer dans `requirements.txt`, ceux de `tools/` dans `requirements-dev.txt`.
- Le pack Warhammer Quest passe en **0.3.41** : la pastille d'or change l'aspect des cartes, et deux installations de même version doivent donner les mêmes PNG. La règle est écrite dans `docs/contribuer/publier-une-version.md`.
- Un test qui ne peut pas s'exécuter (police Arial Black absente) n'est plus compté « réussi » : il sort avec le code 77, `tests/run_all.py` l'affiche « IGNORÉ » et le liste dans le bilan. Concerne `test_pastille_or.py` et `test_deck_reel.py`.
- `test_pastille_or.py` vérifie désormais aussi le rendu avec la police de secours (police introuvable) : trois lignes sans chevauchement, centrées, dans la pièce, avec et sans paliers. Seules les mesures sur les calques d'origine dépendent d'Arial Black.

## Pastille d'or : la valeur reprend le tracé d'origine (09/12)
La valeur de la pastille d'or (cartes d'équipement et de trésor, pièces des monstres) est maintenant dessinée comme dans les XCF d'origine. Mesuré sur les calques « valeur d'or » des XCF : Arial Black **sans gras artificiel**, **interlettrage serré** (−4 px pour les valeurs longues) et une **taille par palier** selon la longueur de la valeur, au lieu d'une seule taille réduite jusqu'à 112 px de large (d'où un « 100/200 » petit et espacé, un VAUT et un OR plus lourds que l'original).
- **Paliers** (nouvelle entrée `paliers` des nœuds `piece_or` et `pieces_monstres`, une ligne par palier : longueur maximale, taille de la valeur, interlettrage, positions de VAUT, de la valeur et de OR) : jusqu'à 3 caractères (« 100 ») 50 px ; 4 ou 5 (« 40/20 ») 50 px, interlettrage −1 ; 6 ou 7 (« 300/100 ») 39 px, −4 ; 8 (« 1000/400 ») 32 px, −4. Au-delà, la valeur rapetisse pour tenir dans la pièce (`largeur_max`, 145 px au lieu de 112). Le texte est centré sur son encre, comme le calque d'origine.
- **Ancienne mise en page** : sans palier (`paliers` vide), le dessin d'avant est inchangé (gras, pas d'interlettrage, valeur réduite jusqu'à `largeur_max`) ; les comparaisons avec la V3.6 s'en servent comme écart voulu.
- Le type « standard » recopiait les réglages par défaut du nœud (police, `lignes`, `largeur_max` de 112) et les rendait ainsi impossibles à faire évoluer ; cette copie est retirée.
- Mesures (recouvrement des tracés avec les calques d'origine) : 0,92 à 0,95 pour « 100 », « 500 », « 40/20 », « 300/100 », « 500/200 », « 1000/400 » et « 3000/400 », contre environ 0,30 avant sur les valeurs à 6 caractères et plus.
- Test : `tests/test_pastille_or.py` (cadres des trois lignes mesurés sur les XCF, à 2 px près ; paliers ; ancienne mise en page ; même réglage pour la pièce des monstres).

## Audit sans a priori : collisions d'identifiants, archives et JSON hostiles (08/12)
Audit demandé après l'alerte sur les collisions d'identifiants des profils PDF. Le hasard seul n'est pas en cause (identifiant tiré sur 6 caractères hexadécimaux) ; ce sont des cas de structure, tous reproduits par une sonde avant correction.
- **Profils d'export PDF** (`bibliotheque_profils`) : un profil du fichier ouvert de même identifiant que le « Défaut du pack » implicite le masquait sans conflit signalé (l'implicite est désormais posé avant les couches suivantes : les deux existent, et c'est un conflit à trancher) ; le 3ᵉ fichier de même identifiant écrasait le 2ᵉ (`x~perso`, `x~perso2`… : aucun profil n'en écrase un autre) ; un vrai profil du deck dont l'identifiant finit par `~fichier` passait pour la version d'un des miens, et « Garder le mien » le supprimait (le conflit se reconnaît à `_jumeau_de`, posé par le chargeur, non à la forme de l'identifiant) ; renommer un profil dont le fichier déclarait un autre identifiant que son nom changeait son identifiant, et les decks qui le désignaient ne le retrouvaient plus (`_id_fichier` conservé).
- **Profils d'un deck reçu** : leur nom de fichier ne vient plus tel quel de l'identifiant (`con`, `a:b`, `x?`, point ou espace final, deux identifiants égaux à la casse près : refusés ou écrasés sous Windows et macOS) ; nom sûr dérivé de l'identifiant, unique à la casse près, l'identifiant restant écrit dans le fichier. `id_sur` refuse en plus les caractères de contrôle et plus de 120 caractères.
- **Dégradés et couleurs nommées** (`pack._load_dir`) : mêmes défauts, mêmes corrections (`entrees_palette.mettre_a_part`) ; en plus, quand le fichier du projet n'avait pas pour nom son identifiant, « Garder le mien » et « Garder les deux » ne retiraient pas la version du fichier : le conflit était reposé à chaque ouverture. La résolution agit sur le fichier réel.
- **Decks reçus (archives)** : `extract_assets` ne vérifiait pas les limites de taille (un zip de 249 Ko écrivait 250 Mo malgré la limite de 200 Mo par fichier) ; il les vérifie avant de décompresser, et écarte les ressources aux noms non portables (`yacm_engine/noms_portables.py`).
- **JSON imbriqué à l'excès** : `json.loads` lève un `RecursionError` que les appelants (qui attendent une `ValueError`) ne rattrapaient pas : lecture de la bibliothèque de profils, import `.yacmprofil`, ouverture d'un deck. `yacm_engine/json_sur.py` convertit en `ValueError` (message traduit EN/ES), utilisé là où l'on lit du contenu reçu.
- Vérifié sans changement : valeurs extrêmes d'un profil (dpi, tailles, fond perdu) bornées en aval par le moteur d'impression et les champs de la fenêtre.
- Tests : `tests/test_collisions_ids.py`, `tests/ui_collisions_ids.py` ; cliquets qualité respectés (`fichiers.py` reste à 400 lignes), mypy identique à l'état précédent.

## Bibliothèque de dégradés, lot 5 : filtre par teinte et audit de clôture (08/12)
- **Filtre par teinte** dans la bibliothèque (`yacm_engine/teintes.py`) : la couleur moyenne du dégradé (16 échantillons sur sa longueur) rangée en neuf familles ; calculée une fois par dégradé et recalculée seulement si ses repères changent ; 3 000 dégradés filtrés en quelques secondes.
- **Entrée dans l'éditeur** : appuyer sur Entrée dans le champ du code couleur (ou la position, le nom, le groupe, les étiquettes) valide le champ, plus la fenêtre (aucun bouton n'est « par défaut » ; le test rouvre le bug avec l'ancien réglage).
- **Audit de clôture** : pyflakes propre, cliquets qualité respectés, mypy sans erreur propre aux nouveaux modules (le reste est du bruit des types Qt et des mixins, comme avant), généricité (aucun terme de jeu dans le moteur), code mort retiré (branches « dégradés » de l'ancien onglet, `_sections_degrades`), typage de `annotations_palette`.
- **Sondes hostiles** (`tests/ui_robustesse_bibliotheque.py`) : 300 fichiers aux champs de tous types (nom, groupe, étiquettes, ordre… nombres démesurés, `NaN`, texte de 5 000 caractères, caractères de contrôle, JSON cassé), toutes les recherches et tous les filtres, éditeur sur chaque dégradé lisible, noms d'enregistrement et d'import hostiles, configuration abîmée : aucun plantage, aucun dégradé valide perdu.
- Reste à faire (hors chantier, cahier §8) : distinguer visuellement étiquettes d’auteur et étiquettes personnelles, ordre manuel, aperçu sur la carte, dégradés d’angle et radiaux.
- Tests : `tests/test_teintes.py`, `tests/ui_bibliotheque_degrades.py` (filtre de teinte), `tests/ui_editeur_degrade.py` (Entrée).

## Bibliothèque de dégradés, lot 4 : le nouvel éditeur (08/12)
- **Liste des repères** à côté de la barre (couleur, position, rangés par position), synchronisée avec la barre ; **Dupliquer le repère** ; Supprimer grisé à deux repères.
- **Couleur sur place** (`yacm_app/dialogs/panneau_couleur.py`) : code hexadécimal (`#abc`, `abc`, `#aabbcc`) validé à la saisie avec message clair, couleurs récentes et nommées (pack et favoris), « Autre couleur… » pour le sélecteur du système ; plus de fenêtre modale obligatoire.
- **Outils** (`yacm_engine/degrade_edition.py`, sans Qt) : Inverser, Répartir, Miroir (64 repères au plus), Dupliquer ; **Annuler / Rétablir** (Ctrl+Z, Ctrl+Y, 100 étapes ; le glissement ou la saisie d'une position compte pour une étape) ; **Partir de…** reprend les repères d'un dégradé de la bibliothèque.
- **Fiche** nom, groupe (complétion sur les groupes existants), étiquettes (complétion sur les étiquettes connues), préremplie depuis le dégradé dont on part et enregistrée avec lui ; la vider retire groupe et étiquettes.
- **Boutons explicites** : *Enregistrer* (bibliothèque), *Enregistrer et appliquer*, *Appliquer à la carte*, *Annuler les modifications*.
- `StopBar` déplacée dans `yacm_app/dialogs/stopbar.py` (toujours importable depuis `dialogs`) ; grille de couleurs réutilisable sans le clic droit « favoris ».
- Tests : `tests/test_degrade_edition.py` (moteur), `tests/ui_editeur_degrade.py` (éditeur : hex hostile, historique, outils, clic sur la barre, Partir de…, fiche, nom déjà pris).

## Bibliothèque de dégradés, lot 3 : la fenêtre (08/12)
- **Une seule fenêtre, « Bibliothèque de dégradés »**, deux modes : *gestion* (Fichier › Avancé › Dégradés et couleurs…) et *choix* (en bas du menu de la pastille, **Bibliothèque de dégradés…** : *Utiliser ce dégradé* ou double-clic applique le dégradé). Onglets Dégradés et Couleurs (`yacm_app/dialogs/palettes_dialog.py`, `bibliotheque_degrades.py`).
- **Onglet des dégradés** : grille de pastilles (même modèle virtualisé que la liste du sélecteur), recherche et filtres origine, groupe, étiquette, favoris ; détail du dégradé choisi ; sélection multiple (Ctrl/Maj, *Tout sélectionner*) pour supprimer, dupliquer ou exporter ; boutons Nouveau, Modifier, Dupliquer, Renommer, Supprimer, ★ Favori, Étiquettes… tous grisés avec leur raison quand c'est refusé ; 🔒 sur les dégradés du pack non modifiables.
- **Import CSV** : la fenêtre de choix propose, pour les noms déjà pris, d'ajouter sous « (importé) », de remplacer le mien ou d'ignorer (valable pour tout le lot) ; le bilan compte les remplacés.
- Essai avec 3 000 dégradés : ouverture et filtrage en quelques secondes, moins de 300 pastilles dessinées.
- Reste : édition du groupe depuis l'interface (prévue avec la fiche du nouvel éditeur, lot 4).
- Tests : `tests/ui_bibliotheque_degrades.py` ; `ui_palettes_gestion`, `ui_degrades_csv`, `ui_robustesse_palettes` adaptés.

## Bibliothèque de dégradés, lot 2 : liste cherchable (08/12)
- **Le menu plat des dégradés est remplacé** (il débordait de l'écran avec quelques dizaines d'entrées) par une liste avec champ de recherche dans le menu de la pastille (`yacm_app/liste_degrades.py`) : recherche sur le nom, le groupe et les étiquettes (accents et casse ignorés, tous les mots doivent correspondre), résultats à plat avec les favoris d'abord ; sans recherche, **Favoris** (★), **Récents** (8 derniers) puis les groupes, chacun dans son origine (pack, miens, fichier).
- **Clavier** : on tape dès l'ouverture ; flèches, Page haut/bas et Entrée dans le champ ; la sélection s'arrête aux bords et ignore les titres.
- **Clic droit** : ajouter aux favoris / retirer (tous les dégradés), Étiquettes… (tous : sur les miens elles sont écrites dans le fichier, sur ceux du pack ou du fichier elles restent privées), Modifier…, Renommer…, Supprimer… (les miens seulement).
- **Fluidité** : modèle de liste dessinant les pastilles à la demande ; essai avec 3 000 dégradés (ouverture et recherche en quelques secondes au plus, moins de 250 pastilles dessinées).
- Choisir un dégradé le met en tête des récents. `couleur_seule` n'affiche pas la liste.
- Tests : `tests/ui_liste_degrades.py` ; `ui_degrades` adapté.

## Bibliothèque de dégradés, lot 1 : données, recherche, nom unique (08/12)
Premier lot du chantier « Bibliothèque de dégradés » (cahier du 08/12) : la base de données et les règles, avant les nouveaux écrans.
- **Groupe et étiquettes** : un dégradé peut porter un `groupe` (une rubrique) et des `tags` (mots libres pour la recherche) ; nettoyés à la lecture (texte, 20 étiquettes de 40 caractères au plus, doublons sans tenir compte des accents ni de la casse), valeurs fausses signalées par le contrôleur de pack mais jamais bloquantes (`yacm_engine/recherche_palette.py`).
- **Enregistrer ne perd plus rien** : remplacer un de mes dégradés gardait seulement nom et repères ; il conserve maintenant groupe, étiquettes, nuancier et ordre, et la copie du projet aussi (`save_degrade`, `copier_degrade_dans_projet`).
- **Nom unique** : enregistrer ou renommer sous le nom d'un de mes dégradés (accents, casse et espaces ignorés) propose **Remplacer** (les cartes qui l'utilisent suivent), **Choisir un autre nom** ; le nom d'un dégradé du pack ou du fichier n'est jamais remplacé : on propose « … (perso) ». Fenêtre commune `yacm_app/dialogs/nom_pris.py`, utilisée par l'éditeur de dégradé, le renommage de la fenêtre Dégradés et couleurs et celui du menu de la pastille. Les dégradés déjà en double ne sont pas modifiés.
- **Dupliquer** : « … (copie) », « … (copie 2) »… (plus de doublon de nom) et la copie garde groupe et étiquettes.
- **Import CSV** : `importer_degrades(lus, conflit)` accepte « renommer » (défaut, « … (importé) »), « remplacer » ou « ignorer » pour les noms déjà pris ; un nom du pack est toujours renommé. Le bilan donne aussi le nombre de remplacés.
- **Favoris, récents, étiquettes personnelles** : dans `config.json` (clé `palette_degrades`, jamais exportée), y compris des étiquettes que l'on ajoute à un dégradé du pack ou du fichier ; 500 favoris, 30 récents ; valeurs fausses ou démesurées ignorées ; annotations d'un dégradé supprimé oubliées, celles d'un dégradé simplement absent (deck fermé) conservées (`yacm_engine/annotations_palette.py`, `yacm_app/espace/annotations_degrades.py`).
- **Recherche** : `chercher_degrades(requête)` (chaque mot dans le nom, le groupe ou une étiquette ; favoris d'abord), prête pour la liste du lot 2.
- Audit rapide : une entrée qui n'est pas un objet faisait planter la liste des étiquettes (corrigé, test) ; un nom contenant `{n}` ou `{k}` ne perturbe pas les noms « (copie) » ; flux internes (résolution de conflit de calques) sans contrôle de nom.
- Tests : `tests/test_recherche_palette.py` (moteur), `tests/ui_degrades_biblio.py` (espace de travail, valeurs hostiles, fenêtre « nom déjà pris »).

## Empreinte du code : fins de ligne indifférentes (07/12)
- `confiance.code_hash` remplace `\r\n` par `\n` dans les fichiers texte avant de calculer l'empreinte (les binaires sont lus tels quels) : une extension ou un pack copié sous Windows (CRLF) et le même en LF ont la même empreinte. Corrige l'extension « Importeur XCF » qui n'était plus reconnue comme livrée avec le pack quand deux de ses fichiers avaient des fins de ligne différentes de celles du dépôt. L'empreinte du pack Warhammer Quest ne change pas ; une autorisation d'un pack tiers dont les fichiers étaient en CRLF devra être redonnée une fois.
- Test : `tests/test_confiance.py`.

## Profils d'export PDF, lot 6 : audit complet de clôture (07/12)
- **Robustesse** : 40 profils hostiles dans « mes profils » et dans le deck (valeurs mélangées avec `Infinity`, `NaN`, `../../x`, 10³⁰, listes et objets vides), mémoire d'impression et profils joints hostiles : la bibliothèque, la fenêtre d'impression, la fenêtre de gestion, l'export et la résolution des conflits ne lèvent aucune exception. **Un défaut trouvé et corrigé** (déjà là avant le chantier) : une quantité de carte démesurée dans `deck.json` (10³⁰) faisait planter la fenêtre d'impression ; les quantités sont maintenant bornées comme le champ (0 à 999, `dos_impression.QUANTITE_MAX`) et une liste à la place de l'objet `quantites` est écartée.
- **Performance** : la fenêtre de gestion relisait la bibliothèque à chaque question de bouton ; elle la lit une fois par rafraîchissement (300 profils : supprimer tout, 0,8 s).
- **Code mort** : `profil_pdf_modifiable` et `section_de` (seulement utilisés par des tests) supprimés, constante `ORIGINES` inutilisée retirée.
- **Généricité** : aucun nom de jeu dans les modules moteur du chantier ; le profil Warhammer Quest n'est qu'un fichier du pack.
- Suite complète 158/158 ; cliquets respectés.

## Profils d'export PDF, lot 5 : partage (07/12)
- **Calage personnel** : un deck exporté (`.yacmdeck`, tous niveaux d'embarquement) n'emporte plus le calage, ni dans ses réglages ni dans ses origines. Chez l'expéditeur rien ne change.
- **Profils joints** : les profils d'origine qui sont à moi ou au fichier (pas ceux du pack) voyagent dans `impression.profils`, sans calage ; à l'ouverture (session, import, impression d'un fichier) ils deviennent des fichiers `ressources/profils_pdf/` (profils « du fichier »). `profils_pdf.pour_partage` / `embarques` (nombre borné, ids sûrs, valeurs validées), relus aussi par `deck_valide`.
- **Conflits à l'ouverture** : même identifiant, autre contenu → fenêtre « Profil d'impression en conflit » (garder le mien / celui du fichier / les deux, « pour tous », « plus tard »), sur le modèle des dégradés ; la boucle de questions est partagée (`_trancher`). Un profil du pack n'est jamais remplacé.
- Audit rapide : pyflakes, cliquets ; profils joints hostiles (types faux, `Infinity`, `../../`, 500 profils, calage seul) ignorés sans exception ; une règle de partage à un seul endroit. EN/ES ajoutés.
- Test : `tests/ui_profils_partage.py`.

## Profils d'export PDF, lot 4 : fenêtre de gestion (07/12)
- **Fenêtre « Profils d'impression »** (`yacm_app/dialogs/profils_pdf_dialog.py`), ouverte par *Fichier › Avancé › Profils d'impression…* et par le bouton **Gérer…** de la fenêtre d'impression : liste par origine, cases à cocher, dupliquer, renommer, supprimer (les miens), importer et exporter ; un bouton refusé dit pourquoi (règles dans `espace/profils.py : raison_refus_profil`).
- **Fichier d'échange `.yacmprofil`** : `bibliotheque_profils.vers_fichier` / `depuis_fichier` (nom, ordre, sections ; taille bornée, valeurs validées, nouvel identifiant à l'import).
- Audit rapide : pyflakes, cliquets, fichiers hostiles à l'import (JSON cassé, 300 Ko, `Infinity`/`NaN`, mauvais genre, identifiant `../../`) sans exception ni écriture hors du dossier ; une seule règle de droits pour les boutons et les actions. EN/ES ajoutés.
- Test : `tests/ui_profils_gestion.py`.

## Profils d'export PDF, lot 3 : fenêtre d'impression (07/12)
- **Zone « Profils »** dans la fenêtre d'impression : état par section (✓, modifié, introuvable, à la main), **Appliquer un profil…** (choix des sections), **Rétablir les sections modifiées**, **Enregistrer comme profil…** (sections cochées, remplacement d'un de mes profils, calage décoché par défaut). Code : `yacm_app/impression_profils.py`, `yacm_app/dialogs/profil_pdf.py`.
- **Mémoire par deck** : `deck.json["impression"]` garde `reglages` et `origines` à côté des `quantites` (conservées, `deck_valide` relit chaque partie sans toucher aux autres). État de départ : mémoire du deck, sinon derniers réglages (`config.json`), sinon profil par défaut du pack.
- Le profil du pack WQ fixe aussi `bord_mode: auto`, pour que l'indicateur « ✓ » soit exact. Fenêtre : les doubles enregistrements de réglages passent par `_reglages_plats()`.
- Audit rapide : pyflakes, cliquets (`dialog_impression.py` n'a pas grossi), entrées hostiles dans la mémoire du deck ; un bug trouvé et corrigé avant livraison (la mémoire écrasait les quantités par carte). EN/ES ajoutés.
- Tests : `tests/ui_profils_impression.py` ; `ui_impression*` fixent leurs propres réglages de départ.

## Profils d'export PDF, lot 2 : bibliothèque en trois couches (07/12)
- **Bibliothèque** : `yacm_engine/bibliotheque_profils.py` lit les profils `profils_pdf/*.json` du pack, de l'utilisateur et du fichier ouvert (`ressources/profils_pdf/`). Un profil de l'utilisateur ou d'un fichier ne remplace jamais celui du pack (même identifiant et autre contenu : `…~perso` / `…~fichier`, nom suivi de « (perso) » / « (fichier) ») ; un profil identique n'apparaît qu'une fois. Fichiers illisibles, sans section, trop gros (200 Ko) ou de genre inconnu : signalés et ignorés ; `Infinity` / `NaN` et valeurs de mauvais type retirés un par un.
- **Droits du pack** : `export.pdf.profil_defaut` et `export.pdf.ajouter` dans `pack.json` ; `"modifiable": false` dans un profil du pack ; contrôleur de pack (section mal formée, fichier de profil illisible, profil par défaut inconnu). Un pack sans profils en fichier garde le profil implicite « Défaut du pack » déduit de `export.impression`.
- **Espace de travail** (`yacm_app/espace/profils.py`) : lecture de la bibliothèque, création, remplacement (dans le fichier d'origine), duplication « (copie) », suppression de mes profils ; création refusée (`PermissionError`) quand le pack l'interdit.
- **Pack Warhammer Quest** : le profil « Warhammer Quest — papier » (carte, papier A4, repères) est désormais un fichier du pack (`profils_pdf/wq_papier.json`, verrouillé, profil par défaut) ; la section `export.impression` de `pack.json` disparaît : une seule source. `impression.parametres` lit le profil par défaut quand `export.impression` est absente.
- Documentation : `docs/creer/profils-impression.md`, `docs/reference/pack-json.md`. EN/ES ajoutés.
- Audit rapide du lot : pyflakes, cliquets, mypy sur les fichiers touchés ; un bug trouvé et corrigé (remplacer un de mes profils dont l'identifiant avait reçu un suffixe de conflit écrivait un second fichier) ; fichiers hostiles testés ; coût de lecture mesuré (300 appels de `parametres` : 17 ms).
- Test : `tests/ui_profils_pdf.py`.

## Profils d'export PDF, lot 1 : moteur (07/12)
Première étape du chantier « profils d'export » (cahier : `cahier_profils_export_pdf_2026-12-07.md` dans le Project). Pas encore de changement dans la fenêtre d'impression.
- **Réglages d'impression** : `yacm_engine/reglages_impression.py` est la seule définition des clés mémorisées (carte, papier, repères, calage ; dossier et dos propres au deck), avec leur validation (déplacée de l'interface vers le moteur).
- **Profils** : `yacm_engine/profils_pdf.py` : un profil est un jeu de réglages nommé en sections facultatives ; l'application ne remplace que les sections du profil, un deck garde une copie et l'origine de chaque section, indicateur « à jour / modifié / introuvable », enregistrement d'un profil depuis les réglages, retrait du calage (personnel) pour le partage, profil implicite « Défaut du pack » déduit de `export.impression`.
- **Pack Warhammer Quest** : nouveaux défauts d'impression : fond perdu 2 mm, 600 dpi, visuel arrondi (2,5 mm), coins simples, repères en tirets sur le verso.
- **Un seul contrôle des nombres** (`yacm_engine/nombres.py`) à la place de cinq copies (valeurs finies, ni booléen, ni `Infinity`, ni `NaN`).
- Audit rapide du lot : pyflakes, cliquets et mypy sans régression ; doublons de validation supprimés ; un test vérifie que chaque clé lue ou écrite par la fenêtre d'impression appartient à une section (ou au deck), pour que la liste ne dérive pas.
- Tests : `tests/test_profils_pdf.py`.

## Audit complet avant le chantier « profils d'export » (07/12)
- **Section `export` de `pack.json` mal formée** (texte, liste, `Infinity`, identifiant non textuel) : les profils, l'impression et le nommage retombent sur leurs valeurs par défaut au lieu de lever une exception (`yacm_engine/section_export.py`) ; le contrôleur de pack signale ce qui est ignoré.
- **`Infinity` / `NaN` dans les réglages d'impression et de profils** : refusés comme valeurs (ils faisaient échouer le calcul des pages) ; `impression.plan` refuse une taille, un format ou une résolution nuls avec un message clair (au lieu d'une division par zéro).
- **`deck.json` reçu avec des types faux** (`grille` ou `export` pas un objet, `lignes` en texte ou infini…) : la fenêtre d'export ne s'ouvrait plus ; les sections sont remises en forme à la lecture (`yacm_engine/deck_valide.py`), un deck valide reste inchangé.
- **Réglages d'impression de `config.json` mal formés** : retirés avant lecture (`yacm_app/impression_reglages.py`), la fenêtre prend ses valeurs par défaut.
- **Historique (`recents`) mal formé** dans `config.json` : entrées ignorées, ni plantage au démarrage ni à l'ajout ni au renommage d'un deck.
- Vérifié sans rien à corriger : rendu des cartes avec des nombres extrêmes (infini, NaN, négatifs, 1e308 : 2 160 essais sur 6 cartes réelles, aucun plantage ni blocage) ; boucles `while True` (toutes à progression garantie) ; import d'archives ; images démesurées (refusées par Qt au-delà de 256 Mo) ; aucun terme du jeu dans le moteur.
- Test : `tests/ui_robustesse_export.py`.

## Pack Warhammer Quest 0.3.40 : format 780 × 1230, bord blanc de 4 mm uniforme (06/12)
- **Format** : le pack passe de 768 × 1152 (2:3) à **780 × 1230 px** (15 px/mm). Une carte de 60 × 90 mm avec 4 mm de blanc sur les quatre côtés laisse un visuel de 52 × 82 mm (rapport 26:41), qu'un format 2:3 ne pouvait pas remplir sans bord inégal ni déformation. `bord_blanc_mm` du pack : 4 (au lieu de 4,5).
- **Pack** : zones, rectangles et points des styles et des types, valeurs par défaut des nœuds du pack et objets libres des styles sont étirés au nouveau format (largeur ×1,016, hauteur ×1,068) ; les polices gardent leur taille ; les fonds, étirés au rendu, ne changent pas.
- **Anciens fichiers** : nouvelle clé `historique_format` de `pack.json` (`yacm_engine/changement_format.py`). Une carte ou un deck enregistré avec une version du pack antérieure à 0.3.40 est étiré à l'ouverture (zones, objets libres, encarts de texte) ; la conversion n'est écrite qu'à l'enregistrement suivant, qui porte la nouvelle version, donc jamais appliquée deux fois. Branché sur l'ouverture d'une carte, l'import et l'ouverture d'un deck, l'export.
- **Réajustement complet du pack (même jour)** : nouvelle option `pleine_carte` des nœuds `image_fixe` et `image_choix` (image étirée sur toute la carte, comme les fonds) pour les surcouches de cadre, bandeaux et contours ; paramètres de position des nœuds du pack mis à l'échelle (pastille de niveau, pièces et règles de monstre, tableau des monstres, largeurs de ligne, espacements et hauteurs de blocs des textes) ; zones de texte court (`texte_ajuste`) : centre étiré avec la carte mais hauteur suivant la largeur, pour garder mêmes tailles de police et mêmes retours à la ligne. Même règle appliquée à l'ouverture des anciens fichiers et à l'import XCF. Vérifié carte par carte (styles, exemples, 150 XCF d'origine).
- **Disques et textes d'image non déformés** : les images plein cadre qui contiennent des disques ou des lettres (médaillons M et E, disque du passage de niveau, bandeaux de pièces, pastilles de type de pouvoir) sont refaites à 780 × 1230 : le reste est étiré, mais disques et lettres sont recollés à l'échelle uniforme (`tools/recadrer_images_pack.py`). Les versions d'origine servent aux comparaisons avec la V3.6 (`tests/images_768/`).
- **Importeur XCF 0.7.0** : les XCF restent lus dans leur repère d'origine (768 × 1152, ou 1024 × 1536, avec ou sans fond perdu), donc la reconnaissance des gabarits ne change pas ; positions, zones, illustrations et encarts de texte sont ensuite étirés au format du pack. Les illustrations gardent leurs proportions (échelle de l'objet = ×1,016) et leur centre suit l'étirement ; la détection « même illustration que le style » se fait dans le repère d'origine.
- **Tests** : nouveau `test_changement_format` (lecture selon la version, jamais deux fois, deck de production d'essai, bord de 4 mm et visuel sans déformation) ; comparaisons avec la V3.6 faites sur une copie du pack à l'ancien format (`tests/pack_768.py`, `tests/pack_768.json`) ; images de référence du test d'installation régénérées (192 × 303).

## Étape 3 : éléments liés (11/12)
- **Éléments liés** (onglet Calques) : des éléments d'une même liaison se déplacent ensemble (souris, flèches, X / Y, alignement) en gardant leurs positions relatives ; Ctrl + glisser ou « Détacher » pour un élément seul ; redimensionner n'agit que sur l'élément ; case « Rotation synchronisée » (rotation du bloc autour de l'élément tourné, désactivée par défaut) ; verrou commun ; marqueur 🔗 dans la liste et cadre en pointillés vert dans l'aperçu.
- **Portée** : objets libres d'une carte (`card["liaisons"]`, `objet["liaison"]`) et éléments d'un type, réglés dans l'éditeur de type (`typ["liaisons"]`, `instance["liaison"]`). Une liaison réduite à un membre disparaît ; dupliquer un objet ne copie pas la liaison.
- Code : `yacm_engine/liaisons.py` (calcul pur, sans dérive : tout repart de la position de départ du geste), `yacm_engine/types_perso/liaisons.py`, `yacm_app/fenetre/liaisons.py`. Tests : `test_liaisons`, `ui_liaisons`.
- **Nom des liaisons et bibliothèque** : une nouvelle liaison reçoit un nom choisi par l'utilisateur ; la liste des liaisons a un champ de recherche (`yacm_app/combo_recherche.py`, réutilisable) ; « Gérer les liaisons… » ouvre une bibliothèque (`dialogs/liaisons_dialog.py`) : renommer, voir l'identifiant, ajouter ou retirer des éléments. Correctif : les boutons de rotation 90° entraînent les éléments liés (rotation synchronisée).

## Étape 4 : mise en forme des textes (11/12)
- **Texte riche** : couleur ou dégradé et contour des lettres (recette « Texte riche », onglet Style) ; sans réglage, rendu inchangé (noir). Tous les contours sont tracés avant tous les remplissages. Code : `yacm_engine/texte_riche.py`.
- **Pastille** : contour du texte (recette). **Listes de blocs** : un dégradé couvre tout le texte des blocs (avant : première couleur seulement).
- **Parité des recettes de texte** (champ de texte, texte fixe, liste de textes, valeur de table) avec les textes d'origine : « Sans accents », interligne automatique, taille maximale et minimale, « Couper sur deux lignes si utile » et son gain. Libellés traduits même pour un élément à nom libre (`i18n.tr_modele`).
- **Correctif C1** : le titre de section brut « INTERLIGNE – {NOM} » de l'onglet Style devient « Interligne ».
- Tests : `test_texte_riche_style`, `ui_parite_textes`.
- **Correctif du redimensionnement à la souris** : pour un élément dont la zone affichée peut dépasser la zone enregistrée (texte riche, nœud à `extension_h`), l'écart était remesuré à chaque mouvement alors que l'aperçu n'était pas encore redessiné : la hauteur rétrécissait de plus en plus vite que le pointeur et l'élément finissait minuscule ou décalé. L'écart est maintenant mesuré une fois, au début du geste. Test : `ui_redimension_poignees`.

## Étape 5 : le rectangle (11/12)
- **Recette « Rectangle »** (onglet Style) : **Bordure** (épaisseur et couleur ou dégradé, tracée à l'intérieur du rectangle, sans l'agrandir), **Arrondi des angles** (borné à la moitié du plus petit côté), **Opacité** (0 à 100 %) et **Sens du dégradé** (de haut en bas, de gauche à droite, en diagonale). Sans réglage, le rendu est celui d'avant. Les rectangles déjà créés doivent être recréés pour proposer ces réglages. Code : `yacm_engine/formes.py` (`dessiner_rect`).
- Tests : `test_rectangle_style`.
- **Correctif : réglages de style d'une recette non enregistrés par l'éditeur de type.** Les réglages exposés par la recette dans l'onglet Style (bordure, arrondi, opacité, sens du dégradé du rectangle ; contours, interligne auto, tailles max/min… des textes) n'étaient pas comptés comme des valeurs de style du type : ils fonctionnaient sur une carte mais étaient perdus à l'enregistrement du modèle. `styles.managed_map` les prend maintenant en compte. Test : `test_rectangle_style` (enregistrement dans le type).
- **Correctif : molette sur un champ numérique.** Un champ cliqué reste actif tant qu'il garde le focus : si le curseur en sort puis y revient, la molette change de nouveau sa valeur (avant, il fallait recliquer et le panneau défilait). Test : `ui_molette`.
- **Correctif : titre « BORDURE – {NOM} »** dans l'onglet Style du rectangle (éditeur de type) : la bordure rejoint la section « Forme du rectangle ».

## Étape 6 : les images (12/12)
- **Réglages d'image** (recettes « Image fixe », « Image activable », « Liste d'images », « Liste d'images d'une collection » et « Image plein cadre », onglet Style, section « Retouche de l'image ») : **opacité**, **teinte** (couleur dominante remplacée) et **miroir** horizontal, vertical ou les deux. Sans réglage, rendu inchangé. Code : `yacm_engine/teinte_image.py` (`dessiner_image`) ; la teinte de l'image plein cadre du pack n'a pas changé.
- **Deux nouvelles recettes** dans la famille « Image » : « Image plein cadre (cadre, bordure, bandeau) » et « Fond de carte (couleur ou image) ».
- Les éléments créés avant cette version doivent être recréés pour proposer ces réglages. Test : `test_image_retouche`.
- **Correctif : teinte facultative** (image fixe, liste d'images, image plein cadre) : une case « Teinte » à décocher pour revenir à l'image d'origine (avant, aucun moyen de retirer la teinte). Widget `Teinte` (`champ_forme.py`).
- **Correctif : « Choisir dans la bibliothèque… » d'un fond** levait une exception non rattrapée (`with_color_option`, paramètre disparu de la fenêtre de bibliothèque) : la fenêtre s'ouvre de nouveau ; la couleur unie reste dans « Couleur unie… ». Test : `ui_image_teinte`.

## Étape 7 : sélection multiple, répartition et bouton ↺ (12/12)
- **Sélection multiple** : **Maj + clic** sur l'aperçu ou **Ctrl + clic** dans la liste des calques ajoute un élément à la sélection (ou l'en retire) ; cadre bleu numéroté dans l'aperçu ; un clic simple revient à un seul élément.
- **Alignement de plusieurs éléments** (onglet Calques) : sur la carte, sur la sélection entière (nouvelle référence « La sélection ») ou sur un autre élément. Une seule étape d'historique ; les éléments verrouillés ne bougent pas ; les éléments liés ne suivent pas quand plusieurs éléments sont choisis.
- **Répartition à intervalles égaux** : « Répartir en largeur » et « Répartir en hauteur » (trois éléments au moins, aucun verrouillé) ; le premier et le dernier ne bougent pas. Code : `yacm_engine/alignement.py` (`repartir`, `union`), `yacm_app/fenetre/alignement.py`, `yacm_app/apercu_aimant.py`. Limite : on ne déplace pas encore plusieurs éléments d'un seul geste (pour cela, voir « Éléments liés »).
- **Bouton ↺ « Revenir à la valeur d'origine »** à droite des réglages de l'onglet Style : remet la valeur du style (ou du type) avec lequel la carte a été ouverte. Code : `yacm_app/valeur_origine.py`. Tests : `ui_selection_multiple`, `ui_valeur_origine`.
- **Correctif : bouton ↺ dans l'éditeur de type** : après « Enregistrer », la valeur d'origine devient celle qui vient d'être enregistrée (avant, elle restait celle d'ouverture de l'éditeur). Test : `ui_valeur_origine`.

## Étape 8 : le parcours de création d'un type (12/12)
- **Créer un type en un clic** : dans « Types personnels… », la copie s'accompagne d'une case « Ouvrir directement le nouveau type en édition » (cochée par défaut) : la fenêtre se ferme et le type s'ouvre dans l'éditeur de type, prêt à recevoir des éléments. Décochée, la fenêtre reste ouverte comme avant.
- **Bandeau de l'éditeur** : « Enregistrer dans le modèle » est mis en avant (doré) à côté de « Quitter l'éditeur » ; « Supprimer un élément… » et « Restaurer une version… » passent dans un menu « Autres actions ».
- **Onglet Style de l'éditeur** : une section par élément (tous ses réglages ensemble) au lieu d'une section par sorte de réglage ; les cartes ordinaires gardent le classement par couleurs, polices, tailles. Code : `yacm_app/titres_style.py`. Tests : `ui_types_perso`.

## Audit complet du code (12/12)
- Analyse de tout le dépôt (pyflakes, vulture, mypy, cohérence des JSON, des recettes et des widgets, traductions) : aucune erreur fonctionnelle.
- Code mort retiré : `_nom_liaison`, attribut `chemin_ecrit` de la fenêtre d'impression, `references` du nœud `conteneur_blocs`, constantes `FORMAT_CARTE` et `CORE_KEYS`.

## Audit ergonomie : lots 1 à 5 (12/12)
- **↺ lisible** : le bouton « valeur d'origine » est grisé tant que le réglage n'a pas changé ; sur les réglages empilés (le fond), il se place sur la première ligne.
- **Alignement** : les six boutons portent un nom court (Gauche, Centre, Droite, Haut, Milieu, Bas) ; le bouton **Aligner** de la barre au-dessus de l'aperçu ouvre les mêmes actions (second accès). Sélection multiple : ◆ dans la liste des calques, titre du panneau qui dit à qui s'appliquent les champs de position. Aide mise à jour (Maj + clic, Ctrl + glisser, clic droit).
- **Noms des objets libres** : numérotés (« Encart de texte 2 ») et renommables (clic droit sur la liste ; un nom choisi n'est plus remplacé par le début du texte).
- **Éditeur de type** : message sous « + Image… / + Encart de texte » (grisés) ; plus d'avertissement orange sur un type copié (« Réglages propres au type : n ») ; rappel « ces réglages deviennent les valeurs par défaut du type » ; réglages sans répétition du nom de l'élément (« Contour », « Police », « Taille »).
- **Glossaire** : éléments liés, sélection multiple, grille et aimantation, retouche d'image, valeur d'origine, recette, éditeur de type ; « série » ne parle plus de cartes « liées ».

## Correctif : bouton « Enregistrer dans le modèle » (13/12)
- Le bandeau orange de l'éditeur de type avait une feuille de style sans sélecteur qui écrasait le style doré du bouton (texte noir sur fond brun, aucun relief) : elle est désormais limitée au bandeau (`QWidget#bandeau`).
- Le bouton affiche « ● » tant que des modifications ne sont pas enregistrées (infobulle explicative) et « ✓ Modèle enregistré » pendant ~2 s après un clic. Test : `tests/ui_bandeau_enregistrer.py`.

## Diagnostic de lenteur (13/12)
- Nouveau `yacm_app/perf.py` : en mode `--debug` (niveau normal ou plus), le journal contient la machine (Python, Qt, cœurs, alimentation secteur/batterie), chaque écran (taille, échelle, Hz) et une ligne « image lente » (> 60 ms) avec le détail rendu / mise en place / dessin de l'aperçu. Aucun effet hors debug. Test : `tests/test_perf.py`.
- Diagnostic : en `--debug`, une ligne « cadence » par seconde d'activité (appels/s, durée moyenne et max du gestionnaire souris, du rendu de la carte et du dessin de l'aperçu) et une sonde de retard de la boucle d'événements, pour voir où le flux se raréfie pendant un glissement.

## Correctif : lenteur après l'ajout d'une image, au premier usage (13/12)
- Cause (mesurée sur le Framework 16 : boucle d'événements en retard de ~200 ms pendant ~30 s, puis fluide) : la bibliothèque d'images fabriquait ses miniatures (cache vide au premier usage, ~470 images) par paquets de 4, et ce travail continuait dans l'appli après la fermeture de la fenêtre.
- `LibraryDialog` : la file de miniatures s'arrête à la fermeture de la fenêtre, et chaque passage est borné à ~15 ms (la fenêtre elle-même reste réactive). Test : `tests/ui_bibliotheque_miniatures.py`.

## Mode diagnostic, lot 1 (13/12)
- Nouveau niveau de debug « diagnostic » (`--debug=diagnostic`, option 5 de `LANCER_DEBUG.bat`, sans `-X dev` qui fausserait les mesures) : comme « normal », plus le rapport système complet et les indicateurs de performance. Cahier : `claude/cahier_mode_diagnostic_2026-12-13.md`.
- Nouveau paquet `yacm_app/diagnostic/` : `schema` (mêmes sections et clés sur tous les systèmes, « indisponible » sinon), `analyse` (analyseurs purs), `collecte_commune` (Python, Qt, écrans, fenêtre), `collecte_windows` (registre et appels système en lecture seule : processeur, mémoire, GPU et pilote, préférence GPU de Windows, alimentation, plan et mode d'alimentation, mémoire et modules du processus, mode efficacité) et `collecte_linux` (/proc et /sys), `rapport` (JSON neutre + texte dans la langue de l'interface, clés techniques entre parenthèses, masquage du nom d'utilisateur, du dossier personnel et de la machine). Aucun programme externe lancé, aucune modification du système (test de principe). macOS : niveau commun seulement.
- `perf.py` devient `yacm_app/diagnostic/perf.py` : les chronomètres, la cadence et la sonde de la boucle ne tournent plus qu'en mode diagnostic ; les lignes « machine » et « écran » restent à tous les niveaux. Le rapport est écrit au démarrage, puis les sections « fenêtre » et « application » une fois la fenêtre principale affichée.
- Tests : `tests/test_diagnostic.py` (analyseurs sur exemples enregistrés, collecte Linux sur une arborescence simulée, schéma complet, FR/EN/ES, masquage, lecture seule), `tests/test_perf.py` (inerte hors diagnostic). `docs/utiliser/depannage.md` : paragraphe « YACM est lent ».

## Mode diagnostic, lot 2 (13/12)
- **Aide › Exporter un diagnostic…** : archive `.zip` (rapport lisible dans la langue de l'interface, même rapport en JSON, fin du journal si on le souhaite), nom proposé `diagnostic_AAAAMMJJ-HHMM.zip`, aperçu du rapport, mesure de performances d'environ 10 secondes (rendu de la carte affichée et dessin plein écran, médiane et pire cas, annulable). Les données sont masquées comme dans le journal ; rien n'est envoyé, rien n'est écrit ailleurs qu'à l'emplacement choisi.
- **Commandes externes avec consentement** (`diagnostic/commandes.py`, `consentement.py`, `dialogues.py`) : liste fixe (Linux : `lspci -mm -nn` pour le nom de la carte graphique ; Windows : `powercfg.exe /getactivescheme` pour le nom du plan d'alimentation), sans shell, délai maximum, lecture seule, sans droits d'administrateur. La fenêtre de consentement (Autoriser / Continuer sans / Annuler, case « Se souvenir de mon choix ») s'affiche avant la fenêtre principale en mode diagnostic, ou à l'export ; une fois par session, et de nouveau si la liste des commandes change (empreinte). « Annuler » au démarrage quitte le mode diagnostic. Le rapport indique chaque commande, son état et sa durée.
- Rapport : « sans objet » (la donnée n'existe pas sur ce système) distingué d'« indisponible » (la lecture a échoué) ; liste `sans_objet` dans le JSON ; nouvelle section « performances » (« non mesuré » hors export). Windows : cœurs physiques et threads du système désormais lus.
- `APP.py` : `_activer_debug(args)` extrait de `main` ; `diagnostic.demarrer(app, ws)` est appelé après le thème. `debug.chemin_journal()`.
- Tests : `tests/test_diagnostic_lot2.py` (liste fixe, empreinte, consentement, analyseurs `lspci`/`powercfg`/cœurs, sans objet, mesure, export), `tests/ui_diagnostic_export.py` (menu, export complet, annulation, « Continuer sans » ne lance rien). `docs/utiliser/depannage.md` et la page des menus mises à jour.

## Mode diagnostic, lot 3 (13/12)
- **Échantillonneur** (`diagnostic/echantillonneur.py`) : toutes les 5 s, une ligne `échantillon` (source et charge, mémoire libre, mémoire et charge CPU de YACM, écran / échelle / état de la fenêtre, fréquence du processeur sous Linux, durée de la lecture) et une ligne `changement` dès qu'un réglage suivi bouge (secteur ↔ batterie, économiseur, plan et mode d'alimentation, gouverneur, écran, échelle, état de la fenêtre, mode efficacité). Bilan `fin de session` à la fermeture.
- **Durées d'actions** (`perf.action`) : ouvrir un fichier ou un pack, nouvelle carte, enregistrer la carte ou le projet, rafraîchir la galerie, exporter une image ou la série — `action : … · N ms` au-delà de 10 ms.
- **Jalons de démarrage** (`perf.jalon`) : langue et thème prêts, consentement traité, construction puis affichage de la fenêtre principale, premier dessin de l'aperçu, fenêtre visible, avec le temps écoulé depuis le lancement.
- Tout reste inerte hors du mode diagnostic. Test : `tests/test_diagnostic_lot3.py`.

## Mode diagnostic, lot 4 et clôture (13/12)
- Échantillonneur allégé après mesure sur Windows (97 ms par lecture) : lecture légère du processus (sans modules ni threads du système), « mode d'alimentation » relu un échantillon sur six (≈ 67 ms), détail par collecteur dans `lecture lente :` au-delà de 30 ms. Mesuré ensuite : 0 ms.
- Nouvelle page `docs/utiliser/diagnostiquer-un-probleme.md` (export, mode diagnostic, commandes externes, lecture du rapport, confidentialité) ; `depannage.md` y renvoie ; index et parcours mis à jour.
- Clôture : tout texte du diagnostic traduit en EN/ES, `perf.py` déplacé dans le paquet (ancien fichier à supprimer du dépôt), cliquets qualité et langues respectés.

## Correctif : barre d'outils masquable par clic droit (13/12)
- Un clic droit sur un bouton de la barre d'outils ouvrait le menu de Qt (une case sans nom) ; la décocher masquait la barre sans moyen de la rouvrir. Plus aucun menu contextuel sur la barre (`createPopupMenu` neutralisé). Test : `tests/ui_barre_outils_menu.py`.

## Texte courbé, lot 1 (15/12)
Nouveau nœud natif `texte_courbe` : un texte riche posé sur un arc de cercle (centre, rayon, ouverture, orientation, espacement, côté des lettres), avec police, couleur ou dégradé, contour, gras / italique / souligné et taille automatique entre un minimum et un maximum.
- Géométrie pure dans `yacm_engine/texte_courbe.py` (0° = en haut, sens horaire ; « lettres vers l'extérieur » lit dans le sens horaire, « vers le centre » dans le sens inverse, donc lisible à l'endroit pour une inscription du bas à 180°). Largeurs cumulées par style (crénage conservé), marge du contour déduite de l'arc disponible.
- Débordement : dessin à la taille minimale et avertissement « ne tient pas dans son arc » (même règle que les textes natifs) ; au-delà de 1000 lettres, avertissement sans dessin. Toutes les valeurs sont bornées : une valeur absente ou absurde donne un arc valable.
- Une seule entrée « Orientation » (fusion de l'angle central et de la rotation du prototype). Les sorties (texte, rayon, ouverture, tailles, police, couleur…) permettent de lier plusieurs arcs à un même texte.
- Recette « Texte courbé » dans l'éditeur de type ; les recettes reçoivent désormais des réponses réservées `format_*` déduites du format du type (arc centré sur la carte).
- Correctif : une entrée liée par le type (`{"lien": [...]}`) n'est plus lue comme un nombre par les champs de l'onglet Style (erreur de conversion d'un lien en nombre) ; elle est grisée avec l'origine du lien en info-bulle (`yacm_app/champ_lie.py`).
- Tests : `tests/test_texte_courbe.py`, `tests/ui_texte_courbe.py` ; page `docs/creer/texte-courbe.md`.

### Texte courbé : retours du premier essai (15/12)
- Double barre G / I dans l'onglet Contenu : la recette n'expose plus gras / italique (l'éditeur riche a déjà G / I / S).
- L'arc se déplace à la souris (calque : le centre du cercle suit) et une poignée ronde permet de déplacer le **point de rotation** en gardant en place le milieu du texte (`yacm_app/fenetre/arc.py`, `yacm_app/apercu_pivot.py`, `texte_courbe.recentrer`).
- Correctif : l'ajout de la recette échouait avec un calque d'arc (la zone était lue comme une liste).

## Cartes de pouvoir : fond et type modifiables (20/12)
- Nouveau parchemin `FONDS/parchemin_pouvoir.png` (transparent autour des bords déchirés). L'ancien (noir opaque dans les coins) reste dans `tests/images_768/` pour la comparaison avec la V3.6.
- Nouvel élément **Couleur de fond** (`fond_couleur`, rectangle pleine carte placé sous le parchemin, noir par défaut) : visible dans le Style, il colore les bords transparents.
- Le **type de pouvoir** n'est plus une image pleine carte : liste de choix (Soins, Attaque, Défense, Spécial, **Texte libre…**) qui pilote un texte (nom du type) et une couleur ; les deux traits autour du titre et le bandeau du bas sont de vrais rectangles (calques déplaçables, redimensionnables, arrondi du bandeau réglable), le texte du bandeau suit le bandeau (liaison `l1`). Les cartes enregistrées gardent leur type (`type.choix` inchangé).
- Les images `MEDAILLONS/pouvoir/type_*.png` ne sont plus utilisées par le pack (conservées).
- Textes EN / ES ajoutés ; test `tests/test_pouvoir_type.py`.

### Pouvoirs : retours du premier essai (20/12)
- Les traits, le bandeau et le texte du type sont déplaçables : leurs positions de départ sont dans le style (sans valeur enregistrée, le calque n'avait pas de géométrie). Bandeau et texte du type à y = 1135.
- « Couleur de fond » : le sens du dégradé est réglable, et la marge automatique de la carte est un dégradé vertical (bord haut → bord bas) au lieu d'une couleur unie moyenne, pour prolonger un fond en dégradé (`graph._couleurs_tour`).

## Icône de YACM (27/12)
- Nouvelle icône (carte et crayon, palette du thème) : fenêtres de l'application et barre des tâches. Sources SVG dans `DATA/icone/` (`yacm.svg`, et `yacm_petit.svg` simplifiée pour 16 et 24 px) ; PNG 16 à 256 px et `yacm.ico` générés par `tools/generer_icone.py`.
- Windows : identifiant d'application propre à YACM (`yacm_app/icone.py`), pour que la barre des tâches n'affiche plus l'icône de Python.
- Test `tests/test_icone.py`.

## Dos de sort unique (27/12)
- Nouveau style « Dos de sort » (groupe Dos de carte) : un seul style avec le choix **Famille** : Attaque, Défense, Soins, Spécial (mêmes couleurs que le recto des pouvoirs) ou Personnalisé (une couleur pour les trois textes, ou une couleur par texte). Les quatre anciens styles `dos_sort_*` restent disponibles, sans migration automatique.
- Couleur de fond au choix et **image de fond optionnelle** entre le fond et les textes : plein cadre par défaut, ou libre (déplaçable et redimensionnable).
- Moteur : nouveau nœud `couleur` ; le nœud `choisir` accepte des liens dans ses cas ; `image_choix` ignore sa zone quand `pleine_carte` est vrai ; champs à `visible_si` (affichés selon la valeur d'un autre champ, `yacm_app/visibilite.py`).
- Test `tests/test_dos_sort_unique.py`.
- Correctifs : les champs grisés (liés) affichent la valeur réellement utilisée (couleur du texte selon la famille) ; l'image de fond en mode libre est déplaçable (sa zone est dans le style) ; le nœud `fond` accepte `couleur_seule` (le fond n'est qu'une couleur, l'image est un élément posé par-dessus : plus de doublon dans Style > Fond).
- Texte sur deux lignes avec contour : l'interligne automatique tient compte de l'épaisseur du contour (le contour d'une ligne ne recouvre plus la ligne voisine).
- Dos de sort : case « Même taille que l'autre texte » (cochée par défaut) : le texte du bas prend la taille réellement obtenue par le titre (nœud `texte_ajuste` : entrées `meme_taille` et `meme_taille_ref`).

## Audit complet (27/12)
- **Plantage corrigé** : une exception pendant un dessin Qt (valeur mal formée, export annulé…) laissait l'image « en cours de peinture » et Qt faisait planter l'application à sa destruction. Le peintre est maintenant toujours terminé : rendu de carte (`graph._peindre`), export PDF / aperçu de page (`mise_en_page`), planche (`deck`), vignette de couleur, silhouette (`peintre.py`).
- **Valeurs mal typées** (JSON modifié à la main, import, ancienne version) : une valeur qui n'a pas le type de son entrée (nombre, texte, liste, couleur…) est écartée au chargement de la carte (`carte_saine.assainir`) et au rendu (`valeurs_typees.corrige` dans `Ctx.v`) : le défaut du nœud s'applique au lieu de faire échouer le nœud. Un `null` dans une carte équivaut à « valeur par défaut ». Structure de carte corrompue (`valeurs`, `objets`, `etats`… du mauvais type) : champs écartés.
- Interface : compteurs entiers à valeur absurde (`SpinSur`), contour sans couleur, liste de monstres contenant autre chose que des monstres, nom d'image trop long ou contenant NUL, `flux_texte` avec liste d'éléments mal formée.
- Test `tests/test_robustesse_valeurs.py`.
- **Anciens dos de sort retirés** : les styles « Sort — Soins / Attaque / Défense / Spécial » et leur parent commun disparaissent au profit du seul style « Dos de sort » (famille au choix). Les cartes déjà créées avec un ancien style restent lisibles et gardent leur aspect (elles conservent leurs valeurs) ; pour les refaire, créer une carte « Dos de sort ».

- **Importer des cartes dans le deck** : « Fichier → Importer une carte / un deck dans ce deck… » et clic droit dans la galerie. Un ou plusieurs `.yacmcard`, ou toutes les cartes d'un `.yacmdeck`, sont ajoutés à la suite du deck ouvert (rien n'est ouvert ni remplacé, noms de fichier et identifiants renouvelés, images et polices du fichier conservées). Un fichier d'un autre pack ou illisible est refusé sans bloquer les autres. Annulable en une fois.
- **Carte supprimée = plus aucune trace** : supprimer une carte la retirait du dossier mais pas du `deck.json` (« ordre », quantités d'impression), donc elle restait citée dans le `contenu.json` d'un `.yacmdeck` exporté, et une carte neuve de même nom reprenait sa place et sa quantité. La suppression nettoie maintenant le deck, l'export ne cite que les cartes qu'il contient, et un deck déjà pollué est nettoyé à l'ouverture (projet ou fichier `.yacmdeck`).

### Audit complet (30/12)

- Fuzz de l'import et de l'ouverture de fichiers (≈1 400 fichiers `.yacmcard` / `.yacmdeck` aux champs abîmés, octets corrompus) : 0 échec après correction de cinq défauts.
- **Import de cartes** : une archive abîmée (flux compressé tronqué, CRC), un deck dont `cartes` n'est pas un dictionnaire, une carte qui n'en est pas une, un `type` ou un `style_origine.id` mal typé sont refusés (ou assainis) au lieu de lever une erreur ; le reste de l'import continue.
- **Ouverture d'un fichier** : `pack` mal typé ou sans identifiant dans le fichier → refus clair (au lieu d'une erreur interne) ; `changement_format.adapter` ne plante plus sur un `pack` ou des `cartes` mal typés ; `carte_saine` écarte un `style_origine` dont l'identifiant n'est pas un texte (la carte se rechargeait en échec).
- **Purge du deck** : une entrée de `ordre` qui n'est pas un nom (deck.json abîmé) est ignorée.
- Documentation : l'import de cartes est décrit dans « Gérer un deck », « Créer, ouvrir, enregistrer », « Partager » et « Menus et raccourcis » ; la suppression d'une carte et son effet sur l'export y sont précisés.
- Tests : `tests/test_import_cartes.py` (cas abîmés, ouverture refusée proprement), `tests/test_deck_purge.py` (entrées non textuelles).

## Rapport d'audit indépendant (31/12)

Un audit indépendant de la version 20261230-2315 a relevé huit points ; chacun a été vérifié contre le code avant correction.
- **Export « minimal » : plus aucun fichier hors du dossier images du pack.** Toute valeur de carte, de type ou de style était prise pour un chemin d'image : `../../fichier`, un chemin absolu ou un lien symbolique pouvaient faire embarquer un fichier extérieur dans l'archive. Le chemin réel doit maintenant rester sous `images/` (`noms_portables.fichier_sous`).
- **Import de cartes : une ressource du projet n'est jamais remplacée.** Une police ou un dégradé homonyme mais différent laisse le vôtre ; une image homonyme mais différente est copiée sous `nom_importe_<empreinte>.ext` et les cartes importées la suivent ; réimporter le même fichier réutilise la même copie ; un échec d'écriture retire ce qui vient d'être écrit. Un message résume ce qui a été renommé ou conservé (`yacm_engine/ressources_fichier.py`, `extract_assets` n'écrase plus rien non plus).
- **Annuler une suppression de carte** la remet à son rang et avec sa quantité d'impression (l'opération du journal garde désormais l'ordre et les quantités d'avant ; les autres changements du deck faits depuis sont conservés).
- Déjà corrigés par l'audit du 30/12 et confirmés : carte mal typée dans un `.yacmdeck` importé (refusée, l'import continue), `purger_cartes` avec un ordre malformé.
- **Pack Warhammer Quest 0.3.42** : le rendu des cartes a changé depuis la 0.3.41 (pouvoir, dos de sort, fonds), ce que la règle de `docs/contribuer/publier-une-version.md` demande de signaler. Un fichier fait avec la 0.3.41 et sans pack embarqué demande donc une confirmation à l'ouverture, comme à chaque changement de version du pack.
- **Tests** : cinq assertions qui ne pouvaient jamais échouer (`or True`) sont remplacées par de vraies vérifications (`test_liaisons`, `test_pack_preuve`, `ui_collections`, `ui_collections_gestion`, `ui_conflits_palettes`).
- **Texte courbé** : mesuré, rien à optimiser (50 à 1 000 caractères : 9 à 216 ms ; au-delà de la limite du moteur le texte est écarté en 1 à 3 ms ; rayons de 5 à 50 000, taille 1 à 2 000, ouverture 1° à 360° : 3 à 216 ms).
- `BILAN_ETAT.md` mis à jour.
- Tests : `tests/test_ressources_sures.py` (export minimal, import sans écrasement), `tests/test_deck_purge.py` (rang et quantité après annulation).
