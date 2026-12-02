---
titre: Exporter pour Tabletop Simulator
parcours: utiliser
niveau: débutant
prerequis: un deck ou une carte ouverte
mots_cles: export, PNG, planche, Tabletop Simulator
version_logiciel: 20261128-1834
---
# Exporter pour Tabletop Simulator

![Le menu Exporter](../images/menu_exporter.png)

**Objectif** : sortir des PNG ou des planches de cartes.

## Étapes
1. Cliquez **Exporter**, puis **Cartes et planches (PNG, Tabletop Simulator)…** (Ctrl+E).
2. Cochez ce qui sort : **Carte courante en PNG**, **PNG individuels du deck** (numérotés dans l'ordre du deck) et/ou **Planche du deck**.
3. Pour une planche, choisissez le **Profil d'export** (« Libre » ou « Tabletop Simulator »), les **Lignes** et **Colonnes**, la **Couleur de fond de la planche** et le **Nom de la planche**. Une planche trop grande est réduite pour respecter les limites ; **Générer autant de planches que nécessaire** crée plusieurs planches si le deck dépasse la grille.
4. Réglez l'**Échelle des PNG** et le **Nom des fichiers PNG** (*Rang_nom_identifiant*, *Nom_identifiant*, *Rang_nom*…). Le pack fixe le choix par défaut.
5. Choisissez la **Destination** (**Dossier par défaut** ou **Parcourir…**). Un sous-dossier daté `AAAAMMJJ-HHMMSS` peut être créé à chaque export.
6. Cliquez **Exporter**, puis **Ouvrir le dossier** une fois terminé.

## Formats mélangés
Si le deck contient des cartes de formats différents, YACM prévient : **Exporter séparément, un fichier par format**, ou **Exporter tel quel**.

## Si ça ne marche pas
- « Export impossible » : vérifiez que le dossier de destination existe et que vous pouvez y écrire.
- Fichiers existants : YACM demande quoi faire avant d'écraser.

## Voir aussi
- [Imprimer](imprimer.md)
