# P4 — Fiches de monstres et bestiaire : cartographie V3.6 et nœuds réalisés

## 1. Ce que fait la V3.6 (fiche_monstre / fiche_bestiaire)
Deux types presque identiques (768×1152, 1 ou 2 monstres par fiche). Seule différence : le bestiaire a une **pastille de niveau** (1–10).
Pile de dessin : fond → objets libres dessous → dégradé du bas (option) → **cadre** (image différente si 1 ou 2 monstres) → pastille de niveau (bestiaire) → titre → **tableau de stats** → pièces d'or → règles → objets libres dessus.

| Élément V3 | Rôle | Données |
|---|---|---|
| `monstres` (éditeur) | liste de 1–2 monstres | `monstres: [{nom, stats{10 clés}, or, toucher_auto, toucher[10]}]` |
| `monstre_cadre` | image de cadre selon le nombre de monstres | 2 images (mono / multi) |
| `monstre_stats` | 10 stats « libellé : valeur » (réduites si trop larges), noms (mode 2), ligne « CC adverse 1…10 », ligne(s) « pour toucher » | mise en page mono / multi |
| `monstre_pieces` | une pièce « VAUT n OR » par monstre qui en a ; signale sa présence aux règles | positions x[2], y |
| `monstre_regles` | texte riche ; zone raccourcie (bas = 984) s'il y a des pièces | zone, tailles 50→24 |
| `monstre_niveau` | anneau teinté selon le niveau + disque + chiffre | 10 couleurs |
| `degrade_bas` | rectangle dégradé, opacité 0,96 | option |
| table `jets_pour_toucher` | Combat de l'attaquant → 10 jets (auto) ; sinon saisie manuelle | pack |

## 2. Proposition
**Types (héritage)** : `fiche` (abstrait, tout le graphe) → **Monstre** (variantes Parchemin, Dégradé) et **Bestiaire** (ajoute l'instance `niveau` ; variantes Parchemin, Dégradé).

**Nœuds génériques (moteur, sans mot de jeu)** — prévus par la spec :
- `degrade_rect` : rectangle peint (couleur ou dégradé), opacité.
- `compter` : sortie `n` = nombre d'éléments d'une liste.
- `choisir` : sélectionne une valeur selon une clé (ex. image du cadre selon `n`).

**Nœuds du pack Warhammer Quest** (avec leur éditeur `ui.py`, comme `piece_or`) :
- `liste_monstres` : porte les données (`monstres`), l'éditeur (nom, 10 stats, or, jets auto/manuels ; boutons « ajouter / retirer le 2e monstre »), sorties `liste`, `n`, `or_present`.
- `tableau_monstres` : stats, noms, lignes de jets (lit `liste`, la table `jets_pour_toucher`).
- `pieces_monstres` : pièces d'or (réutilise le dessin de `piece_or`), sortie `present`.
- `pastille_niveau` : anneau teinté + disque + chiffre.
- Règles : le nœud existant `flux_texte` avec une entrée `bas_max` liée à `pieces_monstres.present`.

**Cartes** : `valeurs["monstres.monstres"]` garde exactement la forme V3 (liste de dictionnaires) → la migration des anciennes fiches est directe.

## 3. Vérification (oracle V3.6)
Comme pour les cartes trésor : générer avec le code V3.6 des fiches (1 / 2 monstres, avec / sans or, jets auto / manuels, 10 niveaux, 4 styles, noms longs…) et exiger 0 différence de pixels.

## 4. Hors périmètre
Types `carte_piece` et `carte_pouvoir` : P5.

## 5. État réalisé (09/11/2026)
- **Types** : `fiche` (abstrait) → `monstre` et `bestiaire` (ajoute l'instance `niveau`) ; styles `monstre_parchemin`, `monstre_degrade`, `bestiaire_parchemin`, `bestiaire_degrade`.
- **Nœuds génériques du moteur** : `degrade_rect`, `compter`, `choisir` (comme prévu en section 2).
- **Nœuds du pack** : `liste_monstres`, `tableau_monstres`, `pieces_monstres`, `pastille_niveau` (comme prévu) et **`regles_monstre`** (les règles ne passent pas par `flux_texte` + `bas_max` : un nœud propre gère la zone raccourcie quand une pièce d'or est présente).
- **Données** : `valeurs["monstres.monstres"]` garde la forme V3 ; jets pour toucher d'après la table `jets_pour_toucher` (automatique) ou saisie manuelle.
- **Ordre de dessin (écart voulu avec la V3.6)** : fond, dégradé inférieur, illustrations (dessous), cadre, textes, illustrations (dessus). L'illustration est donc derrière le dégradé, alors qu'elle était devant en V3.6 ; `p4_compare` ignore cet écart.
- **Titre** : multiligne, coupure automatique sur deux lignes (voir `SPEC_V4_WORKFLOW.md`, section 14).
- **Importeur XCF** : les profils `monstre` et `bestiaire` créent ces cartes (statistiques de 10 lignes, or, jets lus ou calculés avec choix « importés / calculés » en cas de divergence, dégradé selon le calque `FOND_DEGRADE_BLEU`, niveau du bestiaire lu sous `NIVEAU › RENCONTRE_MONSTRES`) ; calques attendus : `docs/calques_requis.md`.
- **Vérification** : `tools/warhammer_v36/p4_compare.py` (oracle V3.6) et `tests/ui_monstres.py`.
- **Limite connue** : noms de monstres tronqués (« SQUELET… ») dans le tableau de stats d'une fiche à deux monstres ; laissé tel quel.

