"""Mode éditeur de type."""
from __future__ import annotations

import copy

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QInputDialog, QDialog
from yacm_engine.i18n import dname, tr
from ..confirmations import confirmer
from ..dialogs import BibliothequeDialog, VersionsDialog, ElementDialog
from ..erreurs import afficher_erreur


class EditeurTypeMixin:
    """Mode éditeur de type."""

    # ------------------------------------------------------------------ éditeur de type
    def _maj_bandeau(self):
        if not hasattr(self, "bandeau"):
            return
        e = getattr(self, "editeur", None)
        if e:
            t = self.data.types.get(e["type"], {"nom": e["type"]})
            v = self.data.styles.get(e["variante"], {"nom": e["variante"]})
            self.bandeau_txt.setText(tr("ÉDITEUR DE TYPE — vous modifiez le modèle « {t} — {v} », pas une carte. Ce que vous changez devient la valeur par défaut "
                                    "(Enregistrer = écrire dans le modèle).", t=dname(t), v=dname(v)))
        self.bandeau.setVisible(bool(e))
        if hasattr(self, "lbl_ed_ajout"):
            self.lbl_ed_ajout.setVisible(bool(e))
        for b in (getattr(self, "b_obj_img", None), getattr(self, "b_obj_txt", None)):          # ces boutons créent des objets libres de la carte, pas des éléments du type
            if b is not None:
                b.setEnabled(not e)
                b.setToolTip(tr("Éditeur de type : utilisez le bouton « ＋ Ajouter un élément » du bandeau orange pour ajouter un élément au type") if e else "")
        self._maj_actions_editeur()

    def _maj_actions_editeur(self):
        if not hasattr(self, "act_ed_toggle"):
            return
        ed = bool(getattr(self, "editeur", None))
        perso = bool(self.card) and self.data.est_type_perso(self.card)
        self.act_ed_toggle.setText(tr("Quitter le mode édition du type de carte") if ed else tr("Passer en mode édition du type de carte"))
        self.act_ed_toggle.setEnabled(ed or perso)
        self.act_ed_toggle.setToolTip(tr("Revient à une carte ordinaire") if ed else
                                      tr("Ouvre le modèle de cette carte pour modifier son type (éléments, tables, réglages) : ce que vous changez devient la valeur par défaut du type")
                                      if perso else tr("Réservé aux types personnels : copiez d'abord un type (Avancé › Types personnels…)"))

    def action_editeur_basculer(self):
        if getattr(self, "editeur", None):
            self.action_editeur_quitter()
        else:
            self.action_editeur_demarrer()

    def action_editeur_demarrer(self):
        if getattr(self, "editeur", None) or not self.data.est_type_perso(self.card) or not self.maybe_save():
            return
        modele = self.data.carte_modele(self.card)
        self._load_into_ui(modele, None, {"type": modele["type"], "variante": modele["variante"]})
        self.gallery.clearSelection()
        self._update_title()

    def ouvrir_type_en_edition(self, type_id: str) -> None:
        """Ouvre une carte neuve du type (sa première variante) puis passe directement en mode édition du type."""
        variantes = self.data.variants_of(type_id)
        if not variantes:
            return
        self.action_new(variantes[0])
        if self.card.get("type") == type_id:
            self.action_editeur_demarrer()
            if getattr(self, "editeur", None):
                self._flash(tr("Type « {t} » créé : ajoutez des éléments avec « ＋ Ajouter un élément… », puis « Enregistrer dans le modèle ».", t=dname(self.data.type_of(type_id))))

    def action_editeur_quitter(self):
        e = getattr(self, "editeur", None)
        if not e or not self.maybe_save():
            return
        self.data.fin_edition()                      # ce que le type déclare définitif redevient non modifiable
        self._load_into_ui(self.data.new_card(e["variante"]), None)
        self._update_title()

    def _enregistrer_modele(self) -> bool:
        try:
            self.data.enregistrer_modele(self.card)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Éditeur de type"), exc)
            return False
        self._renouveler_origine()
        self.dirty = False
        self._update_title()
        self._flash(tr("Modèle enregistré dans le type « {t} »", t=dname(self.data.types[self.editeur["type"]])))
        self._confirmer_enregistrement()
        return True

    def _maj_bouton_enreg(self) -> None:
        """Bouton « Enregistrer dans le modèle » du bandeau : un point ● quand des modifications ne sont pas encore écrites dans le type."""
        b = getattr(self, "b_bandeau_enreg", None)
        if b is None or getattr(self, "_enreg_confirme", False):
            return
        b.setText(tr("Enregistrer dans le modèle") + (" ●" if self.dirty else ""))
        b.setToolTip(tr("Des modifications ne sont pas encore enregistrées dans le modèle.") if self.dirty else tr("Le modèle est à jour : rien à enregistrer."))

    def _confirmer_enregistrement(self) -> None:
        """Retour visuel au clic : le bouton affiche « ✓ Modèle enregistré » un court instant, puis revient à son état normal."""
        b = getattr(self, "b_bandeau_enreg", None)
        if b is None:
            return
        self._enreg_confirme = True
        b.setText("✓ " + tr("Modèle enregistré"))

        def revenir():
            self._enreg_confirme = False
            self._maj_bouton_enreg()
        QTimer.singleShot(2200, revenir)

    def _renouveler_origine(self) -> None:
        """Après l'enregistrement, la valeur d'origine des réglages (bouton ↺) devient celle qui vient d'être enregistrée dans le type."""
        from yacm_engine import styles as sty
        origine = self.card.get("style_origine")
        if isinstance(origine, dict):
            origine["snapshot"] = copy.deepcopy(sty.managed_of(self.data.pack, self.card))

    def _recharger_modele(self):
        """Après un changement de structure : le modèle est relu depuis le type pour montrer le résultat."""
        e = self.editeur
        self._load_into_ui(self.data.carte_modele({"type": e["type"], "variante": e["variante"]}), None, e)
        self._update_title()

    def action_editeur_ajouter(self):
        e = getattr(self, "editeur", None)
        if not e:
            return
        dlg = BibliothequeDialog(self.data.recettes(), self, self.data.contexte_bibliotheque(e["type"]), self.data)
        if dlg.exec() != QDialog.Accepted or not dlg.recette:
            return
        nom = (dlg.reponses.get("nom") or "").strip()
        if not self._enregistrer_modele():                 # les modifications en cours sont d'abord écrites dans le modèle
            return
        try:
            self.data.ajouter_element(e["type"], dlg.recette, dlg.reponses)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Ajouter un élément"), exc)
            return
        self._recharger_modele()
        self._flash(tr("Élément « {n} » ajouté : réglez-le sur la carte, puis enregistrez", n=nom))

    def action_editeur_supprimer(self):
        e = getattr(self, "editeur", None)
        if not e:
            return
        blocs = self.data.blocs_du_type(e["type"])
        choix, ok = QInputDialog.getItem(self, tr("Supprimer un élément"), tr("Élément à retirer du type (toutes ses variantes) :"), [b[1] for b in blocs], 0, False)
        if not ok:
            return
        iid = blocs[[b[1] for b in blocs].index(choix)][0]
        if not confirmer(self, tr("Supprimer un élément"),
                         tr("Retirer « {b} » du type ? Les cartes déjà créées ne sont pas effacées (cet élément n'y apparaîtra plus). "
                            "Une version de sécurité est faite d'abord : vous pourrez la restaurer.", b=choix)):
            return
        if not self._enregistrer_modele():
            return
        try:
            self.data.supprimer_bloc(e["type"], iid)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Supprimer un élément"), exc)
            return
        self._recharger_modele()
        self._flash(tr("Élément retiré du type"))

    def action_editeur_supprimer_element(self, iid: str):
        """Corbeille d'un élément (à côté de l'engrenage) : confirmation, version de sécurité, retrait du type."""
        e = getattr(self, "editeur", None)
        if not e:
            return
        nom = next((b[1] for b in self.data.blocs_du_type(e["type"]) if b[0] == iid), iid)
        if not confirmer(self, tr("Supprimer un élément"),
                         tr("Retirer « {b} » du type ? Les cartes déjà créées ne sont pas effacées. Une version de sécurité est faite d'abord : "
                            "vous pourrez la restaurer.", b=nom)) or not self._enregistrer_modele():
            return
        try:
            self.data.supprimer_bloc(e["type"], iid)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Supprimer un élément"), exc)
            return
        self._recharger_modele()
        self._flash(tr("Élément retiré du type"))

    def action_editeur_deplacer_element(self, iid: str, sens: int):
        """Flèches de la liste des éléments : un cran plus haut ou plus bas dans l'ordre d'affichage des onglets Contenu et Style (le dessin se règle dans Calques)."""
        e = getattr(self, "editeur", None)
        if not e or not self._enregistrer_modele():
            return
        try:
            bouge = self.data.deplacer_element(e["type"], iid, sens)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Ordre des éléments"), exc)
            return
        if bouge:
            self._recharger_modele()
            self._flash(tr("Ordre d'affichage des éléments modifié (l'ordre de dessin se règle dans l'onglet Calques)"))

    def action_editeur_selectionner(self, iid: str):
        """Clic sur un élément de la liste : le sélectionne sur la carte (calque) quand il en a un."""
        if iid in self._layer_tokens():
            self.select(iid)
            self.tabs.setCurrentIndex(2)
        else:
            self._flash(tr("Cet élément n'a pas de calque à sélectionner"))

    def action_editeur_element(self, iid: str):
        """Engrenage d'un élément : nom, ce qui est modifiable / définitif, verrou de calque, suppression."""
        e = getattr(self, "editeur", None)
        if not e:
            return
        dlg = ElementDialog(self.data.lire_element(e["type"], iid, e["variante"]), self, self.data.tables_du_pack(), self.data)
        if dlg.exec() != QDialog.Accepted:
            return
        if dlg.supprimer:
            self.action_editeur_supprimer_element(iid)
            return
        if not self._enregistrer_modele():
            return
        try:
            self.data.regler_element(e["type"], iid, **dlg.reglages)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Réglages de l'élément"), exc)
            return
        self._recharger_modele()
        if getattr(dlg, "vers_style", False):
            self.tabs.setCurrentIndex(1)
            self._flash(tr("Réglages enregistrés — mise en forme dans l'onglet Style"))
            return
        self._flash(tr("Réglages de l'élément enregistrés pour toutes les variantes"))

    def action_editeur_restaurer(self):
        e = getattr(self, "editeur", None)
        if not e:
            return
        dlg = VersionsDialog(self.data.versions_du_type(e["type"]), self)
        if dlg.exec() != QDialog.Accepted or not dlg.choisie:
            return
        try:
            self.data.restaurer_version(e["type"], dlg.choisie)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Restaurer une version"), exc)
            return
        self.dirty = False
        self._recharger_modele()
        self._flash(tr("Version restaurée (l'état d'avant est gardé dans les versions)"))
