---
titre: Recette : créer un pack pour un autre jeu
parcours: agent
niveau: avancé
prerequis: guide agent
mots_cles: pack, création, type, style, recette
version_logiciel: 20261129-1830
---
# Recette : créer un pack pour un autre jeu

**Objectif** : décrire un jeu de cartes dans un nouveau pack et le faire contrôler par le moteur.

## Avant de commencer
Lisez [Écrire un pack pas à pas](../../creer/ecrire-un-pack.md) et les pages de [référence](../../reference/pack-json.md). Demandez à l'utilisateur : le format des cartes en pixels, les familles de cartes, et les images disponibles.

## Étapes
1. Copiez `exemples/cartes_classiques/` dans un dossier de travail sous le nom de l'identifiant du jeu.
2. Adaptez `pack.json` (`id`, `nom`, `version`, `format`), puis un type par famille de cartes dans `types/` (toujours avec une `pile`) et au moins un style `variante` par type dans `styles/`.
3. Placez images et polices dans `images/` et `polices/`.
4. **Contrôle** : adaptez le début de `tests/test_pack_preuve.py` (copie du pack dans un dossier temporaire, `Workspace(root=…, user=…)`, puis `check_pack(ws.pack)` doit rendre une liste vide et `ws.errors` aussi).
5. **Rendu** : créez une carte par type, dessinez-la avec `render_card` ou `python APP.py --render`, et regardez l'image.
6. Ne mettez **aucun** code Python dans le pack sans nécessité : un pack sans code n'exige aucune autorisation.

## Résultat attendu
Le pack se charge sans erreur, chaque type se dessine, et l'utilisateur peut le choisir avec *Fichier › Avancé › Changer de pack…*.

## À signaler à l'utilisateur
Le rendu visuel de chaque type et le choix des polices.

## Voir aussi
- [Types, styles et éléments livrés](../../reference/types-styles-elements.md)
