# Guide des modules (V3.0)

## Principe
Une carte = un **type** (`TYPES/<id>.json`) qui liste des **modules** dessinés du bas vers le haut.
Un module (`MODULES/<id>/`) déclare : ses champs (onglet Contenu), ses réglages de style (onglet Style), ses calques,
ses « éléments » (oui / option / non) et comment il se dessine. `USERDATA/` remplace `DATA/` à identifiant égal.

## Type de carte (`TYPES/xxx.json`)
```json
{"id": "carte_sort", "nom": "Sort", "ordre": 9, "taille": [768, 1152],
 "modules": [
   {"id": "fond", "module": "fond"},
   {"id": "titre", "module": "texte_fit", "nom": "Titre", "section": "Textes", "ordre": 10,
    "params": {"taille_max": 80}, "defauts": {"texte": "NOM DU SORT"},
    "champ_ui": {"texte": {"widget": "ligne", "libelle": "Titre"}}}
 ],
 "elements": {"restriction": "non"},
 "apparence_defaut": {...}}
```
Instance : `id` (unique dans le type, sert aux chemins de données), `module`, `nom`, `section` (`""` = sans cadre),
`ordre` (ordre dans l'interface), `params` (remplacent les `parametres` du module), `defauts` (valeurs initiales des
champs), `champ_ui` (remplace widget/libellé d'un champ), `visible`.
Voir `DATA/TYPES/*.json` pour les exemples complets.

## Module (`MODULES/<id>/module.json`)
| Clé | Rôle |
|---|---|
| `id`, `api` (=1), `nom` | identité |
| `parametres` | valeurs par défaut (zones, tailles…), modifiables par instance |
| `elements` | `{"{id}": {"defaut": "oui\|option\|non", "actif": "actifs.{id}", "actif_defaut": true}}` |
| `champs` | `cle`, `widget`, `libelle`, `lie`, `defaut`, `indice`, `min`, `max`, `hauteur` |
| `style` | `cle`, `widget`, `libelle`, `lie`, `section` |
| `calque` | zone déplaçable : `zone`, `nom`, `point` ou `image`, `redimensionnable` |
| `dessin` | dessin déclaratif (opérations ci-dessous) |
| `script`, `ui` | `render.py` (`render(c)`) et `ui.py` (`creer(nom, ctx)`) facultatifs |

Widgets : `choix` (liste déroulante, options dans les `params`), `ligne`, `multiligne`, `riche`, `nombre`, `case`, `peinture`, `police`, `taille_auto`, `case_image`, `ligne_option`.
`lie` est un chemin pointé dans la carte ; `{id}` = identifiant de l'instance (ex. `textes.{id}`, `donnees.{id}.cout`).

### Dessin sans script
Opérations : `image`, `rect` (`zone`, `couleur`, `opacite`), `texte_fit` (`texte`, `zone`, `cfg`).
Références : `$champs.x`, `$reglages.x`, `$params.x`, `$zone`.

### Dessin par script (`render.py`)
```python
from wqcards.api import QColor, QRectF, Qt, draw_run
def render(c):
    if not c.visible(): return
    c.p            # QPainter
    c.champ("cout"), c.reglage("peinture"), c.params, c.zone(), c.shared  # données partagées entre modules
```
`wqcards.api` expose les primitives stables (`draw_fit_text, draw_coin, layout_flow, parse_markup, fit_block, tr, N_`…).
Un module qui plante est ignoré (message dans la console, avertissement) sans bloquer la carte.

## Module « image_choix » (sans script à écrire)
Affiche l'image de l'option choisie : `params.options = [{valeur, libelle, image, pos}]`. Sert au type de pouvoir et à son niveau (`DATA/TYPES/carte_pouvoir.json`).

## Exemple complet
Un type « Sort » avec un bandeau JSON seul et un coût en mana par script : voir `EXEMPLE_MODULE/`.
