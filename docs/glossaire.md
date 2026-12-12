---
titre: Glossaire
parcours: demarrer
niveau: débutant
---
# Glossaire

Les mots de YACM, avec un seul sens chacun dans toute la documentation.

- **Carte** : une carte du jeu, enregistrée dans un fichier `.yacmcard`.
- **Deck** : un ensemble de cartes ordonnées, enregistré dans un fichier `.yacmdeck`. Un projet correspond à un deck.
- **Projet** : le deck sur lequel vous travaillez, rangé dans vos projets. Tant que vous n'avez rien enregistré, il vit dans une session temporaire.
- **Pack** : le dossier qui décrit un jeu (format des cartes, types, styles, images, polices, langues). Le moteur de YACM ne connaît aucun jeu : tout vient du pack.
- **Type de carte** : le modèle d'une famille de cartes (événement, trésor, monstre…). Il fixe quels éléments la carte contient.
- **Variante** : une version d'un type (par exemple le recto et le verso, ou une déclinaison de couleur).
- **Élément** : une pièce d'un type de carte : un texte, une image, un rectangle, une pastille…
- **Style** : un jeu de réglages d'apparence (couleurs, polices, tailles, marge) applicable à une ou plusieurs cartes.
- **Valeur d'origine** (bouton ↺) : la valeur du style ou du type avec laquelle la carte a été ouverte. Le bouton n'est actif que si le réglage a changé.
- **Recette** : un modèle prêt à l'emploi pour ajouter un élément à un type (texte, image, rectangle, fond…), avec ses réglages.
- **Éditeur de type** : le mode où l'on modifie le modèle d'un type personnel plutôt qu'une carte ; ce que l'on règle devient la valeur par défaut du type.
- **Calque** : l'ordre de dessin et la position d'un élément ; réglés dans l'onglet *Calques*.
- **Objet libre** : une image ou un encart de texte ajouté sur une carte, hors du type. Dans la liste des calques, on le voit avec son nom (clic droit : *Renommer…*) ; les objets de même nom sont numérotés (*Encart de texte 2*).
- **Éléments liés** (ou **liaison**) : des éléments d'une même carte (ou d'un même type) qui se déplacent ensemble en gardant leurs positions relatives. À ne pas confondre avec une **série**, qui réunit des *cartes*.
- **Sélection multiple** : plusieurs éléments choisis à la fois (Maj + clic sur l'aperçu, Ctrl + clic dans la liste) pour les aligner ou les répartir ensemble.
- **Grille, aimantation et repères** : aides au placement au-dessus de l'aperçu ; la grille et les repères attirent les éléments quand on les déplace. Elles n'apparaissent jamais dans l'export.
- **Retouche d'image** : opacité, teinte et miroir réglables sur une image dans l'onglet *Style*.
- **Série** : des cartes d'une même suite, qui partagent une suite de valeurs (par exemple les rangs d'un jeu de 52 cartes).
- **Table** : des données du jeu (grille de valeurs) qui pilotent un élément.
- **Collection** : une liste de choix nommée, partagée par plusieurs éléments et enrichissable par l'utilisateur (voir [Collections](creer/collections.md)).
- **Bloc** : un élément répétable d'une carte (une attaque, une capacité…) que l'on ajoute, duplique, déplace ou désactive ; il suit un **modèle** défini par le type (voir [Éléments et tables](creer/elements-et-tables.md)).
- **Symboles** : une rangée d'images choisies dans une collection (le coût d'une attaque, par exemple).
- **Planche** : une image regroupant plusieurs cartes en grille, pour Tabletop Simulator.
- **Fond perdu** : la bande ajoutée autour d'une carte pour l'imprimeur, qui sera coupée.
- **Types personnels** : copies de types que vous modifiez, gardées dans vos données ; fichier d'échange `.yacmtype`.
- **Extension** : un outil Python ajouté à un pack (par exemple l'importeur XCF) ; vous devez l'autoriser avant qu'il ne s'exécute.
- **Langue de l'interface / langue des cartes** : la première règle les menus, la seconde les textes imprimés sur les cartes. Par défaut, la seconde suit la première.
- **USERDATA** : le dossier de vos données (projets, exports, styles, configuration, journal). Rien n'y est écrit sans geste de votre part.
