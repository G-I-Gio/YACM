"""Construction de la barre d'outils, des menus et des raccourcis."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import QMenu, QMessageBox, QToolBar, QToolButton
from yacm_engine import i18n
from yacm_engine.i18n import dname, tr
from ..erreurs import afficher_erreur


class ConstructionMixin:
    """Construction de la barre d'outils, des menus et des raccourcis."""

    # ================================================================== construction
    def _entrees_avance(self, menu, entree) -> list:
        """Les entrées du sous-menu Fichier › Avancé qui ouvrent une fenêtre de gestion ; renvoie leurs actions (le menu « Gérer » de la barre d'outils les reprend)."""
        acts = []
        for nom, action, aide in ((tr("Changer de pack…"), self.action_change_pack, tr("Choisir un autre jeu (pack)")),
                (tr("Types personnels…"), self.action_types_perso, tr("Copier un type de carte pour en faire un autre (copie indépendante, dans vos fichiers), voir ou supprimer vos types")),
                (tr("Collections…"), self.action_collections, tr("Les listes de choix partagées du pack : vos entrées, celles du fichier ouvert, et pour l'auteur d'un pack installé leurs réglages et leurs droits")),
                (tr("Dégradés et couleurs…"), self.action_palettes, tr("Gérer vos dégradés et vos couleurs nommées : nouveau, modifier, dupliquer, renommer, supprimer")),
                (tr("Profils d'impression…"), self.action_profils_pdf, tr("Gérer vos profils d'impression (PDF) : dupliquer, renommer, supprimer, importer et exporter"))):
            acts.append(entree(menu, nom, action, None, aide))
        return acts

    def createPopupMenu(self):
        """Pas de menu contextuel de la fenêtre : celui de Qt (clic droit sur la barre d'outils) propose de masquer la barre, qu'on ne pourrait plus rouvrir."""
        return None

    def _build_toolbar(self):
        tb = QToolBar()
        tb.setMovable(False)
        tb.setContextMenuPolicy(Qt.PreventContextMenu)
        tb.setIconSize(QSize(16, 16))
        self.addToolBar(tb)

        def act(text, slot, shortcut=None, tip=None, name=None):
            a = QAction(text, self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.setToolTip(tip or text)
            a.triggered.connect(slot)
            tb.addAction(a)
            if name:
                tb.widgetForAction(a).setObjectName(name)
            return a

        self.act_new = QAction(tr("＋  Nouvelle carte"), self)
        self.act_new.setShortcut(QKeySequence("Ctrl+N"))
        self.act_new.triggered.connect(lambda: self.action_new())
        self.new_menu = QMenu(self)
        self.new_menu.aboutToShow.connect(self._fill_new_menu)
        btn = QToolButton()
        btn.setDefaultAction(self.act_new)
        btn.setMenu(self.new_menu)
        btn.setPopupMode(QToolButton.MenuButtonPopup)
        btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        tb.addWidget(btn)
        self.act_save = act(tr("Enregistrer le projet"), self.action_save_deck, None, "")
        file_btn = QToolButton()
        file_btn.setText(tr("Fichier"))
        file_btn.setToolTip(tr("Ouvrir, enregistrer le projet, sortir une carte ou un deck dans un fichier"))
        file_btn.setPopupMode(QToolButton.InstantPopup)
        file_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        fmenu = QMenu(file_btn)

        def entree(menu, text, slot, key, tip):
            a = QAction(text, self)
            if key:
                a.setShortcut(QKeySequence(key))
            a.setToolTip(tip)
            a.setStatusTip(tip)
            a.triggered.connect(slot)
            self.addAction(a)
            if menu is not None:
                menu.addAction(a)
            return a

        # 1. ouvrir
        entree(fmenu, tr("Bibliothèque de projets…"), self.action_projects, "Ctrl+Shift+O",
               tr("Tous vos projets : ouvrir, renommer, dupliquer, exporter, supprimer"))
        entree(fmenu, tr("Ouvrir une carte ou un deck depuis un fichier…"), self.action_open_file, "Ctrl+O",
               tr("Charge un fichier .yacmcard ou .yacmdeck en session temporaire : rien n'est importé tant que vous n'enregistrez pas"))
        entree(fmenu, tr("Importer une carte / un deck dans ce deck…"), self.action_importer_cartes, None,
               tr("Ajoute à la suite du deck ouvert les cartes d'un ou plusieurs fichiers .yacmcard, ou d'un .yacmdeck, sans les ouvrir ni rien remplacer"))
        entree(fmenu, tr("Fermer le projet / fichier en cours"), self.action_close, "Ctrl+W",
               tr("Revient à l'accueil. Un projet ou fichier temporaire modifié demande s'il faut l'importer ou l'abandonner"))
        fmenu.addSeparator()
        # 2. enregistrer : la carte, le projet, sous…
        self.act_save_card = entree(fmenu, tr("Enregistrer la carte"), self.action_save, "Ctrl+S",
                                    tr("Enregistre la carte en cours dans le deck (temporaire ou permanent) sans toucher au reste du projet"))
        fmenu.addAction(self.act_save)
        self.act_save_as = entree(fmenu, tr("Enregistrer sous…"), self.action_save_as, "Ctrl+Shift+S",
                                  tr("Écrit la carte seule (.yacmcard) ou tout le projet (.yacmdeck) dans un fichier à part, sans toucher au projet"))
        fmenu.addSeparator()
        avance = fmenu.addMenu(tr("Avancé"))                                      # 3. rare
        gerer = self._entrees_avance(avance, entree)
        avance.addSeparator()
        self.act_ed_toggle = entree(avance, tr("Passer en mode édition du type de carte"), self.action_editeur_basculer, None,
                                    tr("Ouvre le modèle de cette carte pour modifier son type (éléments, tables, réglages) : ce que vous changez devient la valeur par défaut du type"))
        avance.addSeparator()
        entree(avance, tr("Réinitialiser les autorisations de code des packs…"), self.action_revoke_code, None,
               tr("Oublie les packs externes dont vous avez autorisé les scripts Python (l'avertissement réapparaîtra)"))
        self.act_install_pack = entree(avance, tr("Installer le pack de ce fichier"), self.action_install_embedded, None,
                                       tr("Rend permanent le pack embarqué utilisé en ce moment"))
        avance.addSeparator()
        self.act_about = entree(avance, tr("À propos de YACM…"), self.action_about, None, tr("Version du logiciel et conditions de fabrication"))
        self.act_duplicate = entree(None, tr("Dupliquer la carte"), self.action_duplicate, "Ctrl+D", tr("Ajoute une copie de la carte au projet"))
        self.recent_menu = QMenu(tr("Récents"), fmenu)
        fmenu.insertMenu(fmenu.actions()[0], self.recent_menu)
        fmenu.aboutToShow.connect(self._fill_recent_menu)
        self.recent_menu.aboutToShow.connect(self._fill_recent_menu)
        self._fill_recent_menu()
        fmenu.aboutToShow.connect(lambda: self.act_install_pack.setEnabled(self.data.embedded_from is not None))
        fmenu.aboutToShow.connect(self._maj_actions_editeur)
        file_btn.setMenu(fmenu)
        tb.addWidget(file_btn)
        tb.addWidget(self._bouton_menu(tr("Gérer"), tr("Vos types, collections, dégradés, couleurs et profils d'impression, et le choix du pack"), gerer))
        ext_btn = QToolButton()
        ext_btn.setText(tr("Extensions"))
        ext_btn.setToolTip(tr("Outils ajoutés par les packs ou par vous (désactivés tant que vous ne les autorisez pas)"))
        ext_btn.setPopupMode(QToolButton.InstantPopup)
        ext_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.ext_menu = QMenu(ext_btn)
        self.ext_menu.aboutToShow.connect(self.refresh_extensions_menu)
        ext_btn.setMenu(self.ext_menu)
        tb.addWidget(ext_btn)
        self.refresh_extensions_menu()
        tb.addSeparator()
        self.act_undo = act(tr("↶ Annuler"), self.action_undo, "Ctrl+Z", tr("Annuler (Ctrl+Z)"))
        self.act_redo = act(tr("↷ Rétablir"), self.action_redo, "Ctrl+Y", tr("Rétablir (Ctrl+Y)"))
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self.action_redo)
        self.act_undo.setEnabled(False)
        self.act_redo.setEnabled(False)
        tb.addSeparator()
        exp_btn = QToolButton()
        exp_btn.setText(tr("Exporter"))
        exp_btn.setObjectName("primary")
        exp_btn.setToolTip(tr("Exporter en PNG, en planche (Tabletop Simulator) ou en PDF pour l'impression"))
        exp_btn.setPopupMode(QToolButton.InstantPopup)
        exp_btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        exp_menu = QMenu(exp_btn)
        for texte, slot, touche, tip in (
                (tr("Cartes et planches (PNG, Tabletop Simulator)…"), self.action_export, "Ctrl+E", tr("Carte courante, PNG du deck, planche")),
                (tr("Impression (PDF)…"), self.action_export_impression, "Ctrl+Shift+E", tr("PDF pour l'imprimeur ou feuilles à imprimer chez soi, avec fond perdu et dos"))):
            a = QAction(texte, self)
            a.setShortcut(QKeySequence(touche))
            a.setStatusTip(tip)
            a.triggered.connect(lambda _=False, s=slot: s())
            self.addAction(a)
            exp_menu.addAction(a)
        exp_btn.setMenu(exp_menu)
        tb.addWidget(exp_btn)
        tb.addSeparator()
        tb.addWidget(self._bouton_langue())
        act(tr("Dossiers"), self.action_open_data, None, tr("Ouvrir le dossier USERDATA (vos fichiers)"))
        act(tr("Recharger"), self.action_reload, "F5", tr("Recharger polices, styles et ressources (F5)"))
        tb.addWidget(self._menu_aide(entree))

    def _bouton_langue(self) -> QToolButton:
        """« 🌐 Langue » : un menu des langues de l'interface, la courante cochée."""
        lang_btn = QToolButton()
        lang_btn.setText("🌐 " + tr("Langue"))
        lang_btn.setPopupMode(QToolButton.InstantPopup)
        lang_menu = QMenu(lang_btn)
        cur = self.data.config().get("langue", i18n.current())
        for code, nom in i18n.languages(self.data.lang_dirs()):
            a = lang_menu.addAction(nom)
            a.setCheckable(True)
            a.setChecked(code == cur)
            a.triggered.connect(lambda _=False, code=code: self._set_language(code))
        lang_btn.setMenu(lang_menu)
        return lang_btn

    def _bouton_menu(self, texte: str, aide: str, actions: list) -> QToolButton:
        """Un bouton de la barre d'outils qui ouvre un menu des `actions` données (les mêmes actions que dans les autres menus : un seul réglage, deux accès)."""
        b = QToolButton()
        b.setText(texte)
        b.setToolTip(aide)
        b.setPopupMode(QToolButton.InstantPopup)
        b.setToolButtonStyle(Qt.ToolButtonTextOnly)
        m = QMenu(b)
        for a in actions:
            m.addAction(a)
        b.setMenu(m)
        return b

    def _menu_aide(self, entree) -> QToolButton:
        """Menu « Aide » : la documentation, le glossaire, les raccourcis, et « À propos »."""
        pages = ((tr("Documentation"), "index.md", tr("Ouvre la page d'accueil de la documentation de YACM")),
                 (tr("Glossaire"), "glossaire.md", tr("Les mots de YACM : carte, deck, projet, pack, type, élément, style…")),
                 (tr("Menus et raccourcis clavier"), "reference/menus-et-raccourcis.md", tr("Tous les menus et les raccourcis, en une page")))
        acts = [entree(None, nom, lambda _=False, page=page: self.action_aide(page), "F1" if page == "index.md" else None, tip) for nom, page, tip in pages]
        acts.append(entree(None, tr("Exporter un diagnostic…"), self.action_exporter_diagnostic, None,
                           tr("Écrit une archive avec la description de votre machine et de YACM, à joindre à un rapport de problème")))
        sep = QAction(self)
        sep.setSeparator(True)
        return self._bouton_menu(tr("Aide"), tr("Documentation, glossaire, raccourcis et version du logiciel"), acts + [sep, self.act_about])

    def _set_language(self, code):
        try:
            self.data.set_config("langue", code)
            saved = self.data.config().get("langue") == code
        except OSError as e:
            afficher_erreur(self, tr("Langue"), e)
            return
        if not saved:
            QMessageBox.warning(self, tr("Langue"), str(self.data.user / "config.json"))
            return
        msg = tr("Le changement de langue s'appliquera au prochain lancement.") + " " + tr("Les cartes des decks en langue « Automatique » suivront.")
        from yacm_engine import i18n as _i
        f = [d / f"{code}.json" for d in self.data.lang_dirs() if (d / f"{code}.json").exists()]
        if code != "fr" and not any(any(_i._read(x).get("textes", {}).values()) for x in f):
            msg += "\n\n" + tr("Cette langue n'a pas encore de traductions : l'interface restera en français.")
        QMessageBox.information(self, tr("Langue"), msg)

    def _fill_new_menu(self):
        """Nouvelle carte : arbre Type → Variante. Un type qui déclare `menu: <autre type>` range ses variantes dans le sous-menu de cet autre type."""
        self.new_menu.clear()
        groupes: dict[str, list[tuple[str, dict]]] = {}
        for tid, t in self.data.types.items():
            cible = t.get("menu") if t.get("menu") in self.data.types else tid
            groupes.setdefault(cible, []).append((tid, t))
        for cible, membres in groupes.items():
            vs = [sid for tid, _ in membres for sid in self.data.variants_of(tid)]
            if not vs:
                continue
            t = self.data.types[cible]
            if len(vs) == 1:
                a = self.new_menu.addAction(f"{dname(t)} — {dname(self.data.styles[vs[0]])}")
                a.triggered.connect(lambda _=False, sid=vs[0]: self.action_new(sid))
                continue
            sub = self.new_menu.addMenu(dname(t))
            if t.get("description"):
                sub.setToolTipsVisible(True)
                sub.menuAction().setToolTip(t["description"])
            for sid in vs:
                a = sub.addAction(dname(self.data.styles[sid]))
                a.setToolTip(self.data.styles[sid].get("description", ""))
                a.triggered.connect(lambda _=False, sid=sid: self.action_new(sid))
        self.new_menu.addSeparator()
        self.new_menu.addAction(self.act_duplicate)                              # Ctrl+D : la même action, visible ici

    def _build_shortcuts(self):
        QShortcut(QKeySequence.Paste, self, activated=self._paste_image)
