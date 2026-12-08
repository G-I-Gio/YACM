---
titre: Changer l'apparence d'une carte
parcours: utiliser
niveau: débutant
prerequis: une carte ouverte
mots_cles: style, couleur, dégradé, police, marge, fond
version_logiciel: 20261128-1834
---
# Changer l'apparence d'une carte

![L'onglet Style](../images/onglet_style.png)

**Objectif** : modifier couleurs, polices, fond et marge.

## L'onglet Style
- **Style de la carte** : indique le style d'origine. **Appliquer un style…** en choisit un autre, **Réappliquer** remet celui d'origine, **Enregistrer comme style…** garde l'apparence actuelle sous un nom.
- **Fond** : couleur du cadre, image du fond (**Choisir dans la bibliothèque…**) ou **Couleur unie…**.
- **Interligne** : pour chaque texte, une case « auto » laisse YACM choisir ; décochée, vous réglez le pourcentage.
- **Couleurs et dégradés** : couleur de chaque texte, avec un contour facultatif (case, couleur, épaisseur en px). Le menu d'une couleur propose les dégradés et les couleurs **du pack**, vos **favoris** et les couleurs **récentes**. Un clic droit sur une couleur récente l'ajoute à vos favoris sous le nom de votre choix ; un clic droit sur un de vos favoris le renomme ou le supprime.
- Plus bas : polices, tailles et **Marge**.

## Bon à savoir
- Une carte garde **son propre instantané** du style : corriger un style ne modifie pas les cartes déjà créées. Pour les mettre à jour, voir [Réutiliser un style](styles-et-series.md).
- Un de **vos dégradés** appliqué à une carte reste lié à lui. **Modifier ce dégradé…** depuis la carte demande : *Pour toutes les cartes* (le dégradé change, et les cartes du projet ouvert qui l'utilisent suivent), *Seulement cette carte* (la carte reçoit une copie détachée, sans lien) ou *Créer un nouveau dégradé*. Le modifier depuis la bibliothèque (clic droit sur lui dans le menu) met à jour d'office les cartes du projet ouvert qui l'utilisent. Les dégradés du pack ne sont jamais modifiés : une modification en fait une copie, nommée avec « (perso) » à la fin.
- Quand vous ouvrez un projet qui contient une autre version d'un de vos dégradés (même identifiant, couleurs différentes : par exemple un projet reçu d'un tiers, ou resté en arrière), une boîte montre les deux versions côte à côte : *Garder ma version* (le projet et ses cartes suivent la vôtre), *Utiliser celle du fichier* (elle remplace la vôtre) ou *Garder les deux* (celle du fichier reste à part, ses cartes ne suivent plus votre dégradé). *Plus tard* ne tranche rien : la question reviendra à la prochaine ouverture.
- La **bibliothèque de dégradés** gère tout cela au même endroit : *Fichier › Avancé › Dégradés et couleurs…* pour la gérer, ou, en bas du menu d'une couleur, *Bibliothèque de dégradés…* pour y choisir un dégradé (*Utiliser ce dégradé*, ou double-clic). Un onglet pour les dégradés, affichés en grille de pastilles, un pour les couleurs. En haut de l'onglet des dégradés : une recherche (nom, groupe, étiquette) et des filtres par origine (*Du pack* / *Les miens* / *Du fichier ouvert*), groupe, étiquette, teinte (la couleur moyenne du dégradé : rouges, oranges, jaunes, verts, turquoises, bleus, violets, roses, gris) et favoris. *★ Favori* marque un dégradé, *Étiquettes…* y ajoute vos mots-clés (privés si le dégradé n'est pas à vous). On y crée, modifie, duplique, renomme ou supprime ; une entrée du pack ou du fichier se **duplique** pour devenir la vôtre, et un bouton grisé dit pourquoi sous la liste (le pack peut interdire d'en ajouter). Pour le créateur de pack : [Dégradés et couleurs](../creer/degrades-et-couleurs.md).
- Pour importer et exporter des dégradés, dans l'onglet Dégradés, *Importer un CSV…* ajoute à vos dégradés ceux d'un fichier, *Exporter en CSV…* écrit les vôtres (ou tous, pack compris). Une ligne par dégradé, séparateur « ; » : `NOM_DU_DEGRADE;VALEUR1;POSITION_DU_SLIDER_VALEUR_1;VALEUR2;POSITION_DU_SLIDER_VALEUR_2`, par exemple `Or vif;#ECF400;0.0;#C77A00;1.0` (couleurs en `#rrggbb`, positions de 0.0 en haut à 1.0 en bas). Pour plus de deux couleurs, ajoutez des paires `VALEUR3;POSITION_DU_SLIDER_VALEUR_3`… L'en-tête est facultatif, un tableur peut ouvrir et enregistrer le fichier. À l'import, une fenêtre liste les dégradés du fichier avec un aperçu et une case chacun : ceux qui sont déjà à vous (même nom, mêmes couleurs) sont décochés, vous gardez ce que vous voulez ; pour un nom déjà pris, la liste *Si un nom existe déjà* choisit entre l'ajouter sous « (importé) », remplacer le vôtre ou ne pas l'importer (un nom du pack n'est jamais remplacé), et chaque ligne invalide est listée avec son numéro. Si le pack interdit d'ajouter des dégradés, l'import est grisé.
- Dans l'onglet des dégradés, sélectionnez-en plusieurs (Ctrl ou Maj + clic, ou *Tout sélectionner*) pour les supprimer, les dupliquer ou les exporter en une fois ; dans l'onglet des couleurs, ce sont des cases à cocher. Sans sélection, les boutons visent l'entrée choisie ; seules vos entrées se suppriment.
- L'éditeur de dégradé (*Nouveau dégradé…*, *Modifier ce dégradé…*, ou *Nouveau…* / *Modifier…* dans la bibliothèque) montre la barre des repères (le haut de la barre est le haut des lettres : un clic en ajoute un, on le glisse pour le déplacer), la **liste des repères** avec leur couleur et leur position, et un aperçu. La couleur du repère choisi se règle sur place : on tape son code (`#c77a00`, `#fa0` ou `c77a00`) puis Entrée, on prend une couleur *récente* ou *nommée* (celles du pack et vos favoris), ou *Autre couleur…* ouvre le sélecteur du système. *Dupliquer le repère* et *Supprimer le repère* (deux repères au moins restent) complètent les gestes à la souris ; *Inverser*, *Répartir* (repères à égale distance) et *Miroir* (le dégradé se répète à l'envers pour être symétrique) retravaillent l'ensemble ; *Annuler* et *Rétablir* (Ctrl+Z, Ctrl+Y) reviennent sur chaque étape ; *Partir de…* remplace les repères par ceux d'un dégradé de la bibliothèque. Sous l'aperçu, la fiche donne le **nom**, le **groupe** (une rubrique, avec complétion) et les **étiquettes** (mots séparés par des virgules) qui servent à retrouver le dégradé. Le bouton principal dit ce qu'il fait : *Enregistrer* (dans la bibliothèque), *Enregistrer et appliquer* ou *Appliquer à la carte* ; *Annuler les modifications* ferme sans rien changer. Enregistrer sous le nom d'un de vos dégradés propose de le remplacer ou de choisir un autre nom.
- Renommer ou supprimer un dégradé ou un favori ne change pas les cartes qui l'utilisaient.
- La **marge** donne de l'air autour du cadre (automatique ou manuelle, couleur automatique ou choisie).

## Voir aussi
- [Images et encarts de texte](images-et-encarts.md)
