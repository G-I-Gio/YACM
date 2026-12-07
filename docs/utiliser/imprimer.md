---
titre: Imprimer ses cartes
parcours: utiliser
niveau: avancé
prerequis: un projet avec des cartes
mots_cles: impression, PDF, fond perdu, repères, verso, plier
version_logiciel: 20261128-1834
---
# Imprimer ses cartes

**Objectif** : produire un PDF pour l'imprimeur ou des feuilles à imprimer chez soi.

## Ouvrir
Cliquez **Exporter**, puis **Impression (PDF)…** (Ctrl+Maj+E). Il faut un projet ouvert : l'impression part des cartes du projet.

## Les trois formats (liste en haut de la fenêtre)
- **Imprimeur : une carte par page, recto puis verso**, avec fond perdu.
- **Feuilles à imprimer chez soi : plusieurs cartes par page**, rectos puis versos en miroir.
- **Feuilles à plier : recto et verso sur une seule face, à plier puis coller** : de part et d'autre d'une ligne de pli ; on plie, on colle, on découpe. Le **Sens du pli** est horizontal (verso au-dessus, tourné de 180°) ou vertical (verso à gauche).

## Les réglages
- **Carte coupée** (dimensions) et **Résolution** : 150, 300, 600, 800 ou 1200 dpi, ou **Personnalisé…** (de 72 à 2400 dpi). Plus la résolution est haute, plus l'export est lent et le fichier lourd ; une carte trop grande pour la résolution choisie est refusée.
- **Fond perdu**, couleur du fond perdu (automatique d'après les bords haut et bas, ou imposée).
- **Bord blanc** : automatique (proportions du visuel gardées ; avec le pack Warhammer Quest, au format 780 × 1230 px, une carte de 60 × 90 mm porte un bord uniforme de 4 mm autour d'un visuel de 52 × 82 mm), symétrique (un bord pour la gauche et la droite, un autre pour le haut et le bas) ou manuel (quatre côtés). Les modes symétrique et manuel étirent le visuel dans le cadre restant ; la déformation éventuelle est indiquée.
- **Coins** : simple ou arrondi ; **Arrondir les angles du visuel**.
- **Repères de coupe** : tirets, croix, ou traits courts, posés dans le fond perdu ; **Repères sur** le verso, le recto ou les deux. **Prolonger les traits de coupe jusqu'aux bords de la page** : chaque ligne de coupe continue dans la marge jusqu'au bord de la feuille, pour suivre la règle ou le massicot (feuilles à imprimer chez soi).
- **Cartes et dos** : sans dos, le recto identique pour toutes les cartes, ou un dos d'un autre projet ou dossier de PNG ; se choisit aussi carte par carte dans le tableau. **Quantité** par carte.
- **Retourner la feuille** (par le bord long ou court) et **Caler le verso** pour compenser le papier ; **Marge de l'imprimante**.

## Les profils
Le groupe **Profils**, en haut des réglages, dit pour chaque section (carte, papier, repères, calage) de quel profil elle vient : « nom ✓ » si elle n'a pas bougé, « nom (modifié) » si vous avez changé un réglage depuis, « réglages à la main » sans profil.
- **Appliquer un profil…** : choisissez un profil et cochez les sections à appliquer ; les autres réglages ne bougent pas.
- **Rétablir les sections modifiées** : remet les sections « modifiées » comme dans leur profil.
- **Enregistrer comme profil…** : garde vos réglages sous un nom, section par section, ou remplace un de vos profils. Le **calage** dépend de votre imprimante : il n'est pas coché par défaut.
- **Gérer…** : ouvre la fenêtre **Profils d'impression** (aussi dans *Fichier › Avancé › Profils d'impression…*). Les profils y sont rangés par origine : du pack, les miens, du fichier ouvert. On peut **Dupliquer** (n'importe lequel), **Renommer…** et **Supprimer…** (les miens seulement), **Exporter…** vers un fichier `.yacmprofil` et **Importer…** un tel fichier. Cochez plusieurs profils pour les dupliquer, les supprimer ou les exporter d'un coup. Un bouton grisé dit pourquoi sous la liste (profil verrouillé par le pack, pack qui n'autorise pas d'ajouter de profils…).
- Le deck garde une copie de vos réglages et du profil d'origine de chaque section : les modifier plus tard dans le profil ne change pas ce deck tant que vous ne le décidez pas. Un deck sans mémoire repart des derniers réglages utilisés, ou du profil par défaut du pack.

Les valeurs par défaut viennent du pack. **Exporter en PDF…** écrit le fichier ; un aperçu paginé est disponible avant l'écriture.

## Partager un deck avec ses profils
Un deck exporté (`.yacmdeck`) emporte ses réglages d'impression et les profils qu'il utilise s'ils sont à vous (pas ceux du pack, que le destinataire a déjà). Le **calage** ne voyage jamais : il dépend de l'imprimante, chacun garde le sien. À l'ouverture, les profils reçus apparaissent comme profils « du fichier ». Si le destinataire a déjà un profil de même identifiant mais au contenu différent, YACM demande lequel garder : **Garder ma version**, **Utiliser celle du fichier** ou **Garder les deux** ; *Plus tard* ne tranche rien.

## Si ça ne marche pas
- « Aucune carte à imprimer » : le projet est vide.
- Verso décalé : ajustez **Retourner la feuille** puis **Caler le verso**, et imprimez d'abord un essai.

## Voir aussi
- [Exporter pour Tabletop Simulator](exporter-tts.md)
