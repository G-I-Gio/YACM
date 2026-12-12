---
titre: Copier et adapter un type de carte
parcours: creer
niveau: débutant
prerequis: une carte ouverte
mots_cles: types personnels, éditeur de type, copie, version de sécurité
version_logiciel: 20261128-1843
---
# Copier et adapter un type de carte

**Objectif** : fabriquer votre propre type de carte à partir d'un type existant, sans écrire de JSON.

## Copier un type
1. *Fichier › Avancé › Types personnels…*
2. Cliquez **Copier…**, choisissez le type à copier (toutes ses variantes, ou une seule) et donnez un **nom** au nouveau type.
3. La copie est **totale et indépendante** : elle ne suit plus l'original. Elle est rangée dans votre espace utilisateur ; images et polices utilisées y sont copiées. Elle ne remplace jamais un type du pack.
4. Si la case « Ouvrir directement le nouveau type en édition » est cochée (par défaut), la fenêtre se ferme et le type s'ouvre dans le mode édition : passez directement à « Modifier le type », point 3. Décochée, la fenêtre reste ouverte.

## Modifier le type
1. Ouvrez une carte de votre type personnel.
2. *Fichier › Avancé › Passer en mode édition du type de carte*. Ce que vous changez devient la valeur par défaut du type. Le mode est réservé aux types personnels : copiez d'abord un type.
3. Modifiez textes par défaut, zones et réglages. Le bandeau orange propose **＋ Ajouter un élément…** (la bibliothèque), « Enregistrer dans le modèle » et « Quitter l'éditeur » ; supprimer un élément et restaurer une version sont dans le menu « Autres actions ». Dans l'onglet Style, les réglages sont rangés par élément. Pour la bibliothèque : [Ajouter un élément, une table, une liste](elements-et-tables.md).
4. Quittez avec *Fichier › Avancé › Quitter le mode édition du type de carte*.

## Revenir en arrière
YACM garde des **versions de sécurité** du type (dix). **Restaurer une version…** revient à l'une d'elles ; l'état d'avant est gardé à son tour.

## Si un type personnel ne se charge pas
Au chargement, un type qui ne peut pas servir (élément absent, pack non prévu, fichier illisible) est mis de côté avec ses raisons ; ses cartes s'ouvrent avec le type d'origine s'il existe. Rien n'est effacé. Des images ou polices absentes donnent un simple avertissement.

## Partager le type
**Exporter…** écrit un fichier `.yacmtype`, **Importer un type…** l'ajoute (voir [Partager](../utiliser/partager.md)).

## Voir aussi
- [Comprendre un pack](comprendre-un-pack.md)
