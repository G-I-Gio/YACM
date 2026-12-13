---
titre: Diagnostiquer un problème
parcours: utiliser
niveau: intermédiaire
prerequis: aucun
mots_cles: diagnostic, lenteur, lent, performance, rapport, journal, batterie, carte graphique, écran
version_logiciel: 20261213-1500
---
# Diagnostiquer un problème

**Objectif** : donner à la personne qui vous aide (ou à vous-même) de quoi comprendre pourquoi YACM ramollit, saccade ou se comporte autrement sur une machine que sur une autre.

## Avant de commencer
Le diagnostic ne fait que **lire** : il ne modifie rien sur votre système, ne se connecte pas à Internet et n'envoie rien. Le rapport et l'archive exportée ne contiennent ni votre nom d'utilisateur, ni votre dossier personnel, ni le nom de la machine. Le fichier `debug.log` brut, lui, peut contenir des chemins de votre dossier personnel dans les messages d'erreur : pour le partager, préférez l'export (il joint la fin du journal, masquée), ou relisez-le avant de l'envoyer. Il fonctionne sous Windows et Linux ; sous macOS, seules les informations communes (Python, Qt, écrans, fenêtre) sont relevées.

## Deux façons de faire
| | Exporter un diagnostic | Mode diagnostic |
|---|---|---|
| Quand | Tout de suite, YACM déjà ouvert | Pour un problème qui se produit pendant l'utilisation |
| Ce que vous obtenez | Un instantané : machine, système, carte graphique, écrans, alimentation, fenêtre, plus une mesure de performance | Le même rapport, puis le déroulement : images lentes, secteur ↔ batterie, déplacement de la fenêtre, durée des actions, temps de démarrage |
| Comment | *Aide › Exporter un diagnostic…* | `LANCER_DEBUG.bat`, niveau **5** |

## Exporter un diagnostic
1. Ouvrez *Aide › Exporter un diagnostic…*.
2. Choisissez ce que l'archive contiendra : la fin du journal de la session (seulement si YACM a été lancé en mode debug) et la mesure de performance (environ 10 secondes, annulable).
3. Cliquez sur *Aperçu du rapport* pour lire ce qui sera écrit.
4. Cliquez sur *Exporter…* et choisissez où enregistrer l'archive `diagnostic_AAAAMMJJ-HHMM.zip`.
5. Joignez cette archive à votre message : elle contient `rapport.txt` (lisible, dans la langue de l'interface), `rapport.json` (le même, pour les outils) et, si vous l'avez demandé, `journal.txt`.

## Utiliser le mode diagnostic
1. Lancez `LANCER_DEBUG.bat` et choisissez le niveau **5** (ou `python APP.py --debug=diagnostic`).
2. Répondez à la question sur les commandes externes (voir plus bas).
3. Faites les gestes qui posent problème pendant une dizaine de secondes : déplacer un objet, changer de carte, débrancher le secteur, déplacer la fenêtre sur l'autre écran.
4. Avant de fermer YACM, ouvrez *Aide › Exporter un diagnostic…* en laissant cochée l'inclusion de la fin du journal, et joignez l'archive. (Après fermeture, vous pouvez joindre `USERDATA/debug.log` après l'avoir relu.)

Ce que vous trouverez dans le journal :
- `diagnostic système` et `diagnostic fenêtre` : le rapport complet.
- `échantillon :` toutes les 5 secondes : source d'alimentation et charge, mémoire libre, mémoire et charge de YACM, écran et échelle de la fenêtre.
- `changement :` quand un réglage bouge (secteur ↔ batterie, plan d'alimentation, écran ou échelle de la fenêtre…).
- `image lente :` et `cadence :` quand le dessin prend trop de temps (plus de 60 ms).
- `action :` pour les actions lentes (ouvrir, enregistrer, exporter…) et `démarrage :` pour les temps de lancement.

## Les commandes externes
Pour deux informations seulement, YACM peut lancer un programme de votre système, avec votre accord :

| Système | Commande | Ce qu'elle apporte |
|---|---|---|
| Linux | `lspci -mm -nn` | Le nom commercial de la carte graphique |
| Windows | `powercfg.exe /getactivescheme` | Le nom du plan d'alimentation actif |

Ces commandes lisent sans rien modifier, n'exigent pas de droits d'administrateur et ont une durée maximale de 5 secondes. La fenêtre de consentement propose *Autoriser*, *Continuer sans* ou *Annuler*. Sans la commande, le rapport est un peu moins précis et le dit (« non demandé »). Cochez *Se souvenir de mon choix* pour ne plus être interrogé ; la question revient si la liste des commandes change. *Annuler* au démarrage quitte le mode diagnostic et lance YACM normalement.

## Lire le rapport
- **sans objet** : cette information n'existe pas sur votre système (par exemple, le gouverneur de fréquence n'existe pas sous Windows).
- **indisponible** : YACM a essayé de la lire et n'y est pas arrivé.
- **non demandé** : elle dépend d'une commande externe que vous n'avez pas autorisée.
- **non mesuré** : la mesure de performance n'a pas été faite.
- **Bridage possible** : le rapport signale ce qui peut ralentir une machine sans que ce soit un défaut de YACM (sur batterie, économiseur de batterie, gouverneur de fréquence en économie, mode efficacité de Windows).

## Si ça ne marche pas
- La case « Inclure la fin du journal » est grisée : YACM n'a pas été lancé en mode debug : lancez `LANCER_DEBUG.bat`.
- Le rapport contient beaucoup de lignes « indisponible » : joignez-le quand même, ces lignes sont des informations en soi.
- Vous avez annulé la mesure de performance : elle apparaît comme « non mesurée » dans le rapport.

## Voir aussi
- [Dépannage](depannage.md)
- [Choisir la langue](langue.md)
