---
titre: Annuler et revenir en arrière
parcours: utiliser
niveau: débutant
prerequis: une carte ouverte
mots_cles: annuler, historique, secours, version
version_logiciel: 20261128-1834
---
# Annuler et revenir en arrière

![L'onglet Historique](../images/onglet_historique.png)

**Objectif** : défaire une modification, retrouver une version ou récupérer une carte après un arrêt brutal.

## Annuler / Rétablir
**↶ Annuler** (Ctrl+Z) et **↷ Rétablir** (Ctrl+Y ou Ctrl+Maj+Z) dans la barre d'outils.

## L'onglet Historique
- **Cette carte** : les versions enregistrées de la carte. **Revenir à cet état** remet la carte dans l'état choisi (cela s'ajoute à l'historique, rien n'est perdu).
- **Deck** : les opérations qui touchent plusieurs cartes (par exemple « Appliquer à d'autres cartes »). **Annuler cette opération** la défait.
- **Verrouiller** protège une version ou une opération : la limite de mémoire ne l'efface pas.
- **Limites** : le nombre de versions gardées par carte se règle dans la section de limites.

Enregistrez la carte pour suivre son historique.

## Sauvegarde de secours
La carte ouverte et non enregistrée est copiée régulièrement dans `USERDATA/RECUPERATION`. Si YACM s'est arrêté anormalement, il vous propose de la restaurer au prochain démarrage. Le fichier est effacé à la fermeture normale.

## Voir aussi
- [Dépannage](depannage.md)
