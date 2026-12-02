---
titre: Limites connues
parcours: reference
niveau: débutant
prerequis: aucun
mots_cles: limites, ne fait pas, langues
version_logiciel: 20261128-2018
---
# Limites connues

## Langues
- Interface et cartes : français, anglais et espagnol. L'espagnol est à relire (« beta »). L'allemand et l'italien ne sont pas fournis.
- Les textes que vous tapez ne sont jamais traduits.

## Formats
- Les fichiers de la version 3 (`.wqcard`, `.wqdeck`) ne sont pas lus.
- Les cartes sont rectangulaires : pas de support non rectangulaire.

## Importeur XCF
- Fichiers `.xcf` en 8 bits par canal seulement, construits sur les gabarits du jeu. Les familles reconnues sont listées dans l'archive [calques_requis](../archives/calques_requis.md).
- Les dos de sorts et d'autres dos de cartes ne sont pas reconnus.
- Les calques de masque, modes de fusion et opacité de groupe sont ignorés.

## Fonctions absentes
- Génération de cartes depuis un tableur (le collage d'une grille dans une table existe).
- Rotation d'un élément de type (une image ou un encart libre, eux, tournent).

## Extensions
- Désactivées par défaut ; chaque extension doit être autorisée.
- Une seule instance de YACM par dossier `USERDATA`.

## Voir aussi
- [Questions fréquentes](questions-frequentes.md)
