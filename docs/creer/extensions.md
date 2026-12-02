---
titre: Extensions : confiance et autorisations
parcours: creer
niveau: avancé
prerequis: aucun
mots_cles: extension, autorisation, code Python, confiance
version_logiciel: 20261128-1843
---
# Extensions : confiance et autorisations

**Objectif** : comprendre ce qu'est une extension et pourquoi YACM demande votre accord.

## Ce que c'est
Une extension est un outil en Python ajouté à YACM (par exemple l'importeur XCF). Elle vit dans le dossier `extensions/<id>/` d'un pack, ou dans votre dossier `USERDATA/EXTENSIONS/<id>/` (extension globale), avec un fichier `extension.json` : `id`, `nom`, `version`, `description`, `entree` (le fichier Python) et des `actions` qui apparaissent dans le menu **Extensions**.

## Les garde-fous
- Les extensions sont **désactivées par défaut** : tant que l'interrupteur général n'est pas coché, aucune n'est chargée.
- Chaque extension doit être **autorisée**. L'autorisation porte sur l'empreinte de **tous** ses fichiers : si un fichier change, l'extension est signalée « Modifiée : à réautoriser ».
- Seules les extensions des packs livrés avec l'application sont autorisées d'office.
- Un pack externe qui contient du code Python demande lui aussi une autorisation à l'ouverture ; vous pouvez l'**Ouvrir sans exécuter le code**.

## Gérer les extensions
*Extensions › Gérer les extensions…* liste chaque extension avec son origine et son état (autorisée, désactivée, modifiée, invalide). *Fichier › Avancé › Réinitialiser les autorisations de code des packs…* efface les autorisations données aux packs externes : l'avertissement réapparaît.

## Écrire une extension
Chaque action déclare une `portee` : `aucune`, `carte`, `selection` ou `deck`. Aucun code n'est importé tant que l'extension n'est pas autorisée et qu'on ne lui demande rien. Pour une extension livrée dans un pack, `python tools/extension_hash.py` calcule l'empreinte à déclarer.

## Si ça ne marche pas
- « Extension non autorisée » : *Extensions › Gérer les extensions…* puis **Autoriser…**.
- « Extension invalide » : le `extension.json` est incorrect ; la fenêtre de gestion donne la raison.

## Voir aussi
- [Importer des cartes depuis GIMP](../utiliser/importer-gimp.md)
