"""Packs : ouverture, confiance dans le code, bibliothèque de types."""
from __future__ import annotations

import logging
from pathlib import Path
from PySide6.QtWidgets import QMessageBox
from yacm_engine.i18n import dname, tr
from ..confirmations import confirmer
from ..dialogs import CodeWarningDialog, PackDialog, TypesPersoDialog
from ..erreurs import afficher_erreur

_log = logging.getLogger("yacm")


class PacksUiMixin:
    """Packs : ouverture, confiance dans le code, bibliothèque de types."""

    def _startup_code_check(self):
        """Pack externe avec du Python rouvert au démarrage sans autorisation : on demande avant que ses scripts ne servent."""
        if self.data.code_needs_decision() is not None:
            self._decide_code(tr("pack ouvert au démarrage"))
            self._reset_for_pack()

    def _prepare_pack(self, chk: dict, p: Path) -> bool:
        """Active le bon pack pour un fichier (en demandant à l'utilisateur si besoin). False = ouverture annulée."""
        st, nom = chk["statut"], chk["pack_nom"] or chk["pack_id"]
        cur_ok = self.data.pack is not None and self.data.pack.id == chk["pack_id"] and self.data.embedded_from is None
        if st == "absent":
            QMessageBox.warning(self, tr("Pack manquant"), tr("Ce fichier a été fait avec le pack « {p} » version {v}, qui n'est pas installé "
                                                              "et n'est pas inclus dans le fichier.", p=nom, v=chk["pack_version"]))
            return False
        choice = "installe"
        if st == "version_seule":
            if not confirmer(self, tr("Autre version du pack"), tr(
                    "Ce fichier demande la version {v} du pack « {p} », mais la version {i} est installée.\n\nL'ouvrir avec la version installée ?",
                    v=chk["pack_version"], p=nom, i=chk["version_installee"])):
                return False
        elif st in ("embarque", "autre_version") or chk.get("types_absents"):
            choice = self._demander_choix_pack(chk, st, nom)
            if choice is None:
                return False
        if choice == "installe" and cur_ok:
            return True
        prev = (self.data.pack.id if self.data.pack else None, self.data.embedded_from)
        try:
            if choice == "installer":
                self.data.use_file_pack(p, "embarque")
                if not self._decide_code(tr("fichier « {f} »", f=p.name), cancelable=True):
                    self._restore_pack(prev)
                    return False
                self.data.install_embedded()
            else:
                self.data.use_file_pack(p, choice)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Pack inutilisable"), exc)
            return False
        if choice != "installer" and not self._decide_code(tr("fichier « {f} »", f=p.name) if choice == "embarque" else tr("pack installé"),
                                                           cancelable=True):
            self._restore_pack(prev)
            return False
        if choice == "installer":
            self._decide_code(tr("pack installé"), cancelable=False)
        self._reset_for_pack()
        return True

    def _demander_choix_pack(self, chk: dict, st: str, nom: str) -> str | None:
        """Fenêtre « Pack inclus dans le fichier » : « embarque », « installer », « installe » (version installée), « types » (importer les types absents) ; None = annulé."""
        box = QMessageBox(self)
        box.setWindowTitle(tr("Pack inclus dans le fichier"))
        box.setText(self._texte_pack_fichier(chk, st, nom))
        if chk["niveau"] == "minimal":
            box.setInformativeText(tr("Pack minimal : suffisant pour afficher ces cartes, pas pour créer d'autres types."))
        boutons = {box.addButton(tr("Utiliser le pack du fichier"), QMessageBox.AcceptRole): "embarque"}
        if st == "embarque":
            boutons[box.addButton(tr("L'installer"), QMessageBox.AcceptRole)] = "installer"
        if st == "autre_version":
            boutons[box.addButton(tr("Utiliser la version installée"), QMessageBox.AcceptRole)] = "installe"
        if st == "installe":
            boutons[box.addButton(tr("Importer le type dans mes types"), QMessageBox.AcceptRole)] = "types"
        box.addButton(tr("Annuler"), QMessageBox.RejectRole)
        box.exec()
        return boutons.get(box.clickedButton())

    @staticmethod
    def _texte_pack_fichier(chk: dict, st: str, nom: str) -> str:
        """Ce que dit la fenêtre « Pack inclus dans le fichier »."""
        if st == "installe":
            return tr("Le pack « {p} » est installé, mais pas le type utilisé par ces cartes : {t}. Le fichier le contient.", p=nom, t=", ".join(chk["types_absents"]))
        if st == "embarque":
            return tr("Le pack « {p} » (version {v}) n'est pas installé, mais le fichier le contient.", p=nom, v=chk["pack_version"])
        return tr("Le fichier contient le pack « {p} » version {v} ; la version {i} est installée.", p=nom, v=chk["pack_version"], i=chk["version_installee"])

    def _restore_pack(self, prev):
        """Annulation après activation d'un pack : on revient au pack précédent."""
        pid, emb = prev
        try:
            if emb is not None:
                self.data.use_file_pack(emb, "embarque")
            elif pid:
                self.data.open_pack(pid)
        except Exception:
            _log.exception("exception rattrapée")

    def _decide_code(self, origine: str, cancelable: bool = False) -> bool:
        """Si le pack actif contient du Python non encore autorisé : avertit et demande. False = l'utilisateur annule (si possible)."""
        info = self.data.code_needs_decision()
        if info is None:
            return True
        pk = self.data.pack
        dlg = CodeWarningDialog(info, pk.nom, str(pk.manifest.get("version", "")), origine, cancelable, self)
        dlg.exec()
        if dlg.choice == "annuler":
            return False
        if dlg.choice == "autoriser":
            self.data.allow_code(True, all_packs=dlg.all_packs)
            self._flash(tr("Code du pack autorisé"))
        else:
            self.data.refuse_code()
            self._flash(tr("Pack ouvert sans exécuter son code Python"))
        return True

    def action_palettes(self):
        """Fenêtre de gestion des dégradés et des couleurs nommées."""
        from ..dialogs import PalettesDialog
        PalettesDialog(self.data, self).exec()

    def action_profils_pdf(self):
        """Fenêtre de gestion des profils d'export PDF."""
        from ..dialogs import ProfilsPdfDialog
        ProfilsPdfDialog(self.data, self).exec()

    def action_revoke_code(self):
        r = QMessageBox.question(self, tr("Autorisations de code"), tr(
            "Oublier toutes les autorisations d'exécuter le code des packs externes (y compris « j'accepte les risques » ) ?\n"
            "L'avertissement réapparaîtra à la prochaine utilisation d'un tel pack."), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r == QMessageBox.Yes:
            self.data.revoke_code_trust()
            self._reset_for_pack()
            self._decide_code(tr("pack en cours"), cancelable=False)
            self._flash(tr("Autorisations de code réinitialisées"))

    def _reset_for_pack(self):
        """Après un changement de pack : interface reconstruite, nouvelle carte du premier style du pack."""
        self.panels.type_id = None
        self.o_font.fill()
        self._thumbs.clear()
        self._load_into_ui(self.data.new_card(), None)
        self.refresh_gallery()
        self._update_title()

    def action_change_pack(self):
        if not self.maybe_save() or not self._leave_session():
            return
        dlg = PackDialog(self.data, self, au_demarrage=False)
        if dlg.exec() and dlg.chosen and (dlg.chosen != self.data.pack.id or self.data.embedded_from):
            self.data.open_pack(dlg.chosen)
            self._decide_code(tr("pack installé dans USERDATA/PACKS"), cancelable=False)
            self._reset_for_pack()
            self._flash(tr("Pack « {p} » ouvert", p=self.data.pack.nom))

    def action_types_perso(self):
        if not self.data.pack:
            return
        dlg = TypesPersoDialog(self.data, self)
        dlg.exec()
        self._fill_new_menu()
        if dlg.cree and dlg.ouvrir:
            self.ouvrir_type_en_edition(dlg.cree)
        elif dlg.cree:
            self._flash(tr("Type « {t} » créé : il est dans le menu « Nouvelle carte »", t=dname(self.data.pack.types.get(dlg.cree, {"nom": dlg.cree}))))

    def action_collections(self):
        if not self.data.pack:
            return
        from ..choix_collection import _rafraichir
        from ..dialogs.collections_dialog import CollectionsDialog
        dlg = CollectionsDialog(self)
        dlg.exec()
        if dlg.modifiee():
            _rafraichir(self)                                                    # les panneaux se reconstruisent d'après les listes modifiées

    def action_install_embedded(self):
        if self.data.embedded_from is None:
            return
        try:
            pid = self.data.install_embedded()
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Installation impossible"), exc)
            return
        self._update_title()
        self._flash(tr("Pack « {p} » installé", p=pid))
