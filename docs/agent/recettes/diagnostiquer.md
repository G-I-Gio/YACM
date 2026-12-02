---
titre: Recette : diagnostiquer un pack ou un deck refusé
parcours: agent
niveau: avancé
prerequis: guide agent
mots_cles: diagnostic, erreur, pack, deck, journal, recette
version_logiciel: 20261129-1830
---
# Recette : diagnostiquer un pack ou un deck refusé

**Objectif** : trouver pourquoi un pack ne se charge pas ou pourquoi un deck s'ouvre mal.

## Étapes
1. **Reproduire sans fenêtre** : `python tools/verifier_decks.py [--pack DOSSIER_PACK] fichier.yacmdeck`. Le rapport nomme la carte, l'avertissement ou l'exception.
2. **Contrôler le pack** : chargez-le comme dans `tests/test_pack_preuve.py` et lisez `ws.errors` et `check_pack(ws.pack)` ; chaque message nomme le fichier fautif.
3. **Causes fréquentes** : `format` manquant dans `pack.json` ; élément ou entrée inconnus ; lien vers une sortie absente ; `pile` incomplète ; image ou police absente ; deck d'un autre pack que le pack actif.
4. **Journal** : relancez avec `python APP.py --debug=tout` et lisez `debug.log` (dans un dossier de données temporaire, via `YACM_USERDATA`).
5. **Installation** : `python tools/verifier_installation.py` écrit un rapport comparant le rendu à des images de référence.
6. Corrigez dans le pack ou dans le code, puis relancez le contrôle de l'étape 1 et les tests concernés.

## Résultat attendu
Le contrôle rend un code de sortie 0, sans avertissement inexpliqué.

## À signaler à l'utilisateur
La cause trouvée, ce qui a été modifié, et ce qui reste à vérifier à l'écran.

## Voir aussi
- [Dépannage](../../utiliser/depannage.md)
