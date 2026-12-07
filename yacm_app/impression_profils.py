"""Zone « Profils » de la fenêtre d'export impression : appliquer un profil, enregistrer les réglages comme profil, état de chaque section.

Les réglages vivent dans les champs de la fenêtre ; ce module les lit (`_reglages_plats`) et les recharge (`_charger_reglages`) sous la forme à plat
définie par `yacm_engine.reglages_impression`. Le deck garde une copie de ces réglages et l'origine de chaque section (`origines`)."""
from __future__ import annotations

from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from yacm_engine import bibliotheque_profils as bib, impression as imp, profils_pdf as P, reglages_impression as R
from yacm_engine.i18n import tr

from .dialogs.profil_pdf import LIBELLES_SECTIONS, ChoisirProfilDialog, EnregistrerProfilDialog, nom_affiche
from .erreurs import afficher_erreur
from .impression_champs import DPI_USUELS


class ProfilsImpressionMixin:
    """Partie « profils » de `ImpressionDialog` : attend les champs de la fenêtre, `self.ws`, `self.pack` et `self._reglage`."""

    origines: dict
    _biblio: dict

    def _etat_initial(self, ws, pack) -> tuple[dict, dict]:
        """Réglages de départ et origines : la mémoire du deck ; sinon les derniers réglages de l'utilisateur (config.json, origines inconnues) ;
        sinon le profil par défaut du pack."""
        config = R.nettoyer(ws.config().get("impression"))
        memo = ws.impression_du_deck()
        if memo:
            return {**{k: v for k, v in config.items() if k not in R.SECTION_DE}, **memo[0]}, dict(memo[1])
        defaut = bib.profil_defaut(pack)
        if defaut is None or any(k in R.SECTION_DE for k in config):
            return config, {}
        reglages, origines = P.appliquer({}, {}, defaut)
        return {**config, **reglages}, origines

    def _zone_profils(self, colonne: QVBoxLayout) -> QVBoxLayout:
        """Le groupe « Profils » en tête de la colonne de réglages."""
        self._biblio = self.ws.profils_pdf()
        g = QGroupBox(tr("Profils"))
        lay = QVBoxLayout(g)
        self.lbl_profils = QLabel("")
        self.lbl_profils.setWordWrap(True)
        lay.addWidget(self.lbl_profils)
        rang = QHBoxLayout()
        self.b_profil_appliquer = QPushButton(tr("Appliquer un profil…"))
        self.b_profil_enreg = QPushButton(tr("Enregistrer comme profil…"))
        self.b_profil_retablir = QPushButton(tr("Rétablir les sections modifiées"))
        self.b_profil_gerer = QPushButton(tr("Gérer…"))
        self.b_profil_appliquer.clicked.connect(self._appliquer_profil)
        self.b_profil_enreg.clicked.connect(self._enregistrer_profil)
        self.b_profil_retablir.clicked.connect(self._retablir_sections)
        self.b_profil_gerer.clicked.connect(self._gerer_profils)
        for b in (self.b_profil_appliquer, self.b_profil_enreg, self.b_profil_retablir, self.b_profil_gerer):
            rang.addWidget(b)
        lay.addLayout(rang)
        colonne.addWidget(g)
        return colonne

    # ------------------------------------------------------------------ lecture et chargement des réglages
    def _reglages_plats(self) -> dict:
        """Les réglages courants, à plat (toutes les clés de profil)."""
        v = self._valeurs()
        return {"taille_mm": list(v["taille_mm"]), "fond_perdu_mm": v["fond_perdu_mm"], **self._bord_memo(), "visuel_arrondi": self.chk_vrond.isChecked(),
                "visuel_rayon_mm": self.sp_vrayon.value(), "coins": v["bord"]["coins"], "rayon_coin_mm": v["bord"]["rayon_mm"], "dpi": v["dpi"],
                "mode_fond": v["mode"], "couleur": self.couleur, "format": v["format"], "page": self.cb_page.currentData(),
                "page_mm": [self.sp_pw.value(), self.sp_ph.value()], "marge_mm": v["marge_mm"], "orientation": v["orientation"],
                "retournement": self.cb_bord.currentData(), "pli": v["pli"], "ecart_pli_mm": v["ecart_pli_mm"], "reperes": v["reperes"],
                "reperes_mode": v["reperes_mode"], "reperes_faces": v["reperes_faces"], "reperes_prolonger": v["prolonger"],
                "calage": self.chk_calage.isChecked(), "calage_mm": [self.sp_cx.value(), self.sp_cy.value()]}

    def _charger_reglages(self, r: dict) -> None:
        """Met dans les champs les réglages présents dans `r` (les autres champs ne bougent pas), puis rafraîchit la fenêtre."""
        def combo(cb, cle):
            i = cb.findData(r[cle]) if cle in r else -1
            if i >= 0:
                cb.setCurrentIndex(i)

        def nombre(sp, cle):
            if cle in r:
                sp.setValue(r[cle])

        def case(chk, cle):
            if cle in r:
                chk.setChecked(bool(r[cle]))

        for sp, v in zip((self.sp_w, self.sp_h), r.get("taille_mm", ())):
            sp.setValue(v)
        for sp, v in zip((self.sp_pw, self.sp_ph), r.get("page_mm", ())):
            sp.setValue(v)
        for sp, v in zip((self.sp_cx, self.sp_cy), r.get("calage_mm", ())):
            sp.setValue(v)
        self._charger_bord(r)
        self._charger_dpi(r)
        for sp, cle in ((self.sp_fond, "fond_perdu_mm"), (self.sp_vrayon, "visuel_rayon_mm"), (self.sp_rayon, "rayon_coin_mm"), (self.sp_marge, "marge_mm"),
                        (self.sp_ecart, "ecart_pli_mm")):
            nombre(sp, cle)
        for cb, cle in ((self.cb_coins, "coins"), (self.cb_coul, "mode_fond"), (self.cb_format, "format"), (self.cb_page, "page"), (self.cb_orient, "orientation"),
                        (self.cb_bord, "retournement"), (self.cb_pli, "pli"), (self.cb_rep_mode, "reperes_mode"), (self.cb_rep_faces, "reperes_faces")):
            combo(cb, cle)
        for chk, cle in ((self.chk_vrond, "visuel_arrondi"), (self.chk_reperes, "reperes"), (self.chk_prolonger, "reperes_prolonger"), (self.chk_calage, "calage")):
            case(chk, cle)
        if "couleur" in r:
            self.couleur = r["couleur"]
        self._reglage()

    def _charger_bord(self, r: dict) -> None:
        """Bord blanc : un nombre sans mode précisé = mode automatique ; une liste de quatre = manuel."""
        bord = r.get("bord_blanc_mm")
        mode = r.get("bord_mode") or ("manuel" if isinstance(bord, list) else "auto" if bord is not None else None)
        if isinstance(bord, list):
            for sp, v in zip(self.sp_cotes, bord):
                sp.setValue(v)
        elif bord is not None:
            self.sp_bord.setValue(bord)
        for sp, v in zip(self.sp_cotes, r.get("bord_cotes_mm", ())):
            sp.setValue(v)
        for sp, v in zip(self.sp_hv, r.get("bord_hv_mm", ())):
            sp.setValue(v)
        i = self.cb_bord_mode.findData(mode) if mode else -1
        if i >= 0:
            self.cb_bord_mode.setCurrentIndex(i)

    def _charger_dpi(self, r: dict) -> None:
        if "dpi" in r:
            dpi = imp.borner_dpi(r["dpi"])
            self.sp_dpi.setValue(dpi)
            self.cb_dpi.setCurrentIndex(self.cb_dpi.findData(dpi if dpi in DPI_USUELS else 0))

    # ------------------------------------------------------------------ état et actions
    def _maj_profils(self) -> None:
        """Texte de la zone : pour chaque section, le profil d'origine et s'il a été modifié depuis."""
        etat = P.etat(self._reglages_plats(), self.origines, self._biblio)
        lignes = []
        for s in P.SECTIONS:
            nom = nom_affiche(self._biblio[self.origines[s]]) if self.origines.get(s) in self._biblio else ""
            texte = {P.A_JOUR: tr("{n} ✓", n=nom), P.MODIFIE: tr("{n} (modifié)", n=nom), P.INTROUVABLE: tr("profil introuvable"), P.AUCUN: tr("réglages à la main")}[etat[s]]
            lignes.append(f"{tr(LIBELLES_SECTIONS[s])} : {texte}")
        self.lbl_profils.setText("\n".join(lignes))
        self.b_profil_retablir.setEnabled(P.MODIFIE in etat.values())

    def _gerer_profils(self) -> None:
        """Ouvre la fenêtre de gestion ; au retour, la bibliothèque est relue (un profil supprimé devient « introuvable »)."""
        from .dialogs import ProfilsPdfDialog
        ProfilsPdfDialog(self.ws, self).exec()
        self._biblio = self.ws.profils_pdf()
        self._maj_profils()

    def _appliquer_profil(self) -> None:
        dlg = ChoisirProfilDialog(self._biblio, self)
        if dlg.exec() and dlg.choix:
            profil, sections = dlg.choix
            reglages, self.origines = P.appliquer(self._reglages_plats(), self.origines, profil, sections)
            self._charger_reglages(reglages)

    def _retablir_sections(self) -> None:
        """Remet, depuis leur profil d'origine, les sections modifiées."""
        reglages, origines = self._reglages_plats(), dict(self.origines)
        for s, e in P.etat(reglages, origines, self._biblio).items():
            if e == P.MODIFIE:
                reglages, origines = P.appliquer(reglages, origines, self._biblio[origines[s]], [s])
        self.origines = origines
        self._charger_reglages(reglages)

    def _enregistrer_profil(self) -> None:
        mes = [p for p in self._biblio.values() if p.get("_origine") == "USERDATA"]
        dlg = EnregistrerProfilDialog(mes, self.ws.peut_ajouter_profil_pdf(), self)
        if not (dlg.exec() and dlg.resultat):
            return
        nom, sections, pid = dlg.resultat
        profil = P.extraire(self._reglages_plats(), sections, "nouveau", nom)
        if profil is None:
            QMessageBox.warning(self, tr("Enregistrer comme profil"), tr("Aucun réglage à enregistrer dans ce profil."))
            return
        try:
            ident = self.ws.save_profil_pdf(nom, profil["sections"], pid=pid)
        except (PermissionError, ValueError, OSError) as exc:
            afficher_erreur(self, tr("Enregistrer comme profil"), exc)
            return
        self._biblio = self.ws.profils_pdf()
        for s in profil["sections"]:
            self.origines[s] = ident
        self._maj_profils()
