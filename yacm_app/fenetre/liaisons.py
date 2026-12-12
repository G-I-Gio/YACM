"""Éléments liés : des éléments qui se déplacent ensemble (voir `yacm_engine/liaisons.py`). Les liaisons d'éléments du type se règlent dans l'éditeur de type ;
celles des objets libres, sur n'importe quelle carte."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QInputDialog, QLabel, QPushButton, QVBoxLayout, QWidget
from ..combo_recherche import ComboRecherche
from yacm_engine import liaisons
from yacm_engine.i18n import tr
from ..widgets import _row
from ..erreurs import afficher_erreur


class LiaisonsMixin:
    """Déplacement en bloc, rotation synchronisée, verrou commun, et réglages de l'onglet Calques."""

    _snap_liaison = None                        # géométries de départ du geste en cours (le calcul repart toujours de là : pas de dérive)
    _liaison_seule = False                      # Ctrl pendant le glissement : l'élément bouge seul

    # ------------------------------------------------------------------ lecture
    def _a_des_liaisons(self) -> bool:
        return bool(self.data.type_of(self.card.get("type")).get("liaisons")) or any(o.get("liaison") for o in self.objs())

    def _appartenance(self, brut: bool = False) -> dict:
        """{clé d'élément: liaison} avec « t:<id> » pour un élément du type et « o:<id> » pour un objet libre ; les liaisons à un seul membre sont ignorées (sauf `brut`)."""
        if not self._a_des_liaisons():
            return {}
        ap = {k: "t:" + c["liaison"] for k, c in self.data.calques(self.card.get("type")).items() if c.get("liaison")}
        ap.update({"obj:" + o["id"]: "o:" + o["liaison"] for o in self.objs() if o.get("liaison")})
        orphelines = set() if brut else liaisons.liens_orphelins(ap)
        return {k: v for k, v in ap.items() if v not in orphelines}

    def _membres(self, cle: str) -> list[str]:
        return liaisons.membres(self._appartenance(), cle)

    def _reglages_liaison(self, lid: str) -> dict:
        espace, _, ident = lid.partition(":")
        src = self.data.type_of(self.card.get("type")) if espace == "t" else self.card
        return (src.get("liaisons") or {}).get(ident) or {}

    # ------------------------------------------------------------------ déplacement en bloc
    def set_geom(self, key, cx, cy, w, h, rot):
        ancien = self.geom_of(key)
        super().set_geom(key, cx, cy, w, h, rot)
        self._propager(key, ancien, (cx, cy, w, h, rot))

    def _propager(self, key: str, ancien, nouveau) -> None:
        """Applique aux autres membres de la liaison le déplacement de `key` (et sa rotation si la liaison la synchronise). Pas de cascade si la taille change."""
        if ancien is None or self._liaison_seule or abs(nouveau[2] - ancien[2]) > 0.5 or abs(nouveau[3] - ancien[3]) > 0.5:
            return
        ap = self._appartenance()
        if key not in ap:
            return
        snap = self._snap_liaison if self._snap_liaison and self._snap_liaison["cle"] == key else None
        depart = dict(snap["depart"]) if snap else {k: self.geom_of(k) for k in liaisons.membres(ap, key)}
        if not snap:
            depart[key] = ancien                                              # la géométrie lue vient déjà d'être changée
        depart = {k: g for k, g in depart.items() if g is not None}
        res = liaisons.positions_des_membres(depart, key, (nouveau[0], nouveau[1], nouveau[4]), bool(self._reglages_liaison(ap[key]).get("rotation")),
                                             {k for k in depart if self._rotatable(k)})
        base = super()
        for k, (cx, cy, r) in res.items():
            base.set_geom(k, cx, cy, depart[k][2], depart[k][3], r)

    def _geometry_from_preview(self, key, g, final):
        self._liaison_seule = bool(getattr(self.preview, "solo", False))
        if self._snap_liaison is None or self._snap_liaison["cle"] != key:
            ap = self._appartenance()
            self._snap_liaison = {"cle": key, "depart": {k: self.geom_of(k) for k in liaisons.membres(ap, key)}} if key in ap else None
        try:
            super()._geometry_from_preview(key, g, final)
        finally:
            self._liaison_seule = False
            if final:
                self._snap_liaison = None

    # ------------------------------------------------------------------ verrou commun
    def is_locked(self, key: str) -> bool:
        sup = super()
        return any(sup.is_locked(k) for k in self._membres(key)) if self._a_des_liaisons() else sup.is_locked(key)

    def locks(self) -> dict:
        d = super().locks()
        for k in list(d):
            if not d[k] and any(d.get(m) for m in self._membres(k)):
                d[k] = True
        return d

    def _lock_toggled(self, on):
        if not self._pl and self.sel:
            for k in self._membres(self.sel):
                if k.startswith("obj:"):
                    self.obj(k[4:])["verrou"] = on
                else:
                    self.card["verrous"][k] = on
        super()._lock_toggled(on)

    # ------------------------------------------------------------------ indications
    def refresh_layers(self):
        super().refresh_layers()
        ap = self._appartenance()
        for i in range(self.layers.count()):
            it = self.layers.item(i)
            if it.data(Qt.UserRole) in ap:
                it.setText(it.text() + "  🔗")

    def refresh_props(self):
        super().refresh_props()
        self._maj_liaisons_ui()

    # ------------------------------------------------------------------ onglet Calques
    def _build_liaisons(self, section) -> None:
        self.grp_liaison = QWidget()
        v = QVBoxLayout(self.grp_liaison)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.cb_liaison = ComboRecherche([("nouveau", tr("＋ Nouvelle liaison…")), ("gerer", tr("Gérer les liaisons…"))], tr("Rechercher une liaison…"))
        self.cb_liaison.action.connect(self._liaison_action)
        self.cb_liaison.setToolTip(tr("Les éléments d'une même liaison se déplacent ensemble et gardent leurs positions relatives. Ctrl + glisser déplace un élément seul."))
        self.cb_liaison.currentIndexChanged.connect(self._liaison_choisie)
        v.addWidget(_row(tr("Éléments liés"), self.cb_liaison))
        self.chk_liaison_rot = QCheckBox(tr("Rotation synchronisée"))
        self.chk_liaison_rot.setToolTip(tr("Tourner un élément fait tourner toute la liaison autour de cet élément."))
        self.chk_liaison_rot.toggled.connect(self._liaison_rotation)
        self.b_liaison_detacher = QPushButton(tr("Détacher"))
        self.b_liaison_detacher.setToolTip(tr("Retire cet élément de sa liaison (il ne suit plus les autres)."))
        self.b_liaison_detacher.clicked.connect(lambda: self._liaison_ecrire(self.sel, None))
        v.addWidget(_row(self.chk_liaison_rot, None, self.b_liaison_detacher))
        self.lbl_liaison = QLabel("")
        self.lbl_liaison.setObjectName("muted")
        self.lbl_liaison.setWordWrap(True)
        v.addWidget(self.lbl_liaison)
        section.add(self.grp_liaison)

    def _liaison_modifiable(self, key) -> bool:
        """Un objet libre : toujours ; un élément du type : seulement dans l'éditeur de type."""
        return key.startswith("obj:") or bool(getattr(self, "editeur", None))

    def _liaisons_possibles(self, key) -> list[tuple[str, str]]:
        """[(identifiant complet, nom)] des liaisons où `key` peut entrer."""
        if key.startswith("obj:"):
            return [("o:" + i, r.get("nom") or i) for i, r in (self.card.get("liaisons") or {}).items()]
        return [("t:" + i, r.get("nom") or i) for i, r in (self.data.type_of(self.card.get("type")).get("liaisons") or {}).items()]

    def _maj_liaisons_ui(self) -> None:
        key = self.sel
        possible = bool(key) and self.geom_of(key) is not None
        self.grp_liaison.setVisible(possible)
        if not possible:
            self.preview.lies = []
            return
        ap = self._appartenance()
        self.preview.lies = [k for k in liaisons.membres(ap, key) if k != key] if key in ap else []
        self.preview.update()
        self._remplir_choix_liaison(key, ap)
        modifiable = self._liaison_modifiable(key) and not self.is_locked(key)
        liee = key in ap
        self.cb_liaison.setEnabled(modifiable)
        self.chk_liaison_rot.blockSignals(True)
        self.chk_liaison_rot.setChecked(bool(liee and self._reglages_liaison(ap[key]).get("rotation")))
        self.chk_liaison_rot.blockSignals(False)
        self.chk_liaison_rot.setEnabled(modifiable and liee)
        self.b_liaison_detacher.setEnabled(modifiable and (liee or self.cb_liaison.currentIndex() > 0))
        self.lbl_liaison.setText(self._texte_liaison(key, ap, liee))

    def _remplir_choix_liaison(self, key, ap) -> None:
        """Liste des liaisons possibles pour l'élément ; la liaison courante est sélectionnée (même si elle est encore seule)."""
        obj = self.obj(key[4:]) if key.startswith("obj:") else None
        brute = (obj or {}).get("liaison") if obj else self.data.calques(self.card.get("type")).get(key, {}).get("liaison")
        courante = ("o:" if obj else "t:") + brute if brute else ""
        cb = self.cb_liaison
        cb.blockSignals(True)
        cb.clear()
        cb.addItem(tr("Aucune"), "")
        for lid, nom in self._liaisons_possibles(key):
            cb.addItem(nom, lid)
        cb.setCurrentIndex(max(0, cb.findData(courante)))
        cb.blockSignals(False)

    def _texte_liaison(self, key, ap, liee) -> str:
        if liee:
            noms = [self._nom_element(k) for k in liaisons.membres(ap, key)]
            return tr("Liés : {noms}", noms=", ".join(noms))
        if not self._liaison_modifiable(key):
            return tr("Les liaisons des éléments du type se règlent dans l'éditeur de type.")
        return ""

    def _nom_element(self, key: str) -> str:
        o = self.obj(key[4:]) if key.startswith("obj:") else None
        return (o.get("nom") or o["id"]) if o else self._layer_name(key)

    # ------------------------------------------------------------------ écriture
    def _liaison_choisie(self, _i) -> None:
        if self.sel and not self._pl:
            self._liaison_ecrire(self.sel, self.cb_liaison.currentData() or None)

    def _liaison_action(self, ident: str) -> None:
        if ident == "gerer":
            from ..dialogs.liaisons_dialog import LiaisonsDialog
            LiaisonsDialog(self).exec()
            return
        key = self.sel
        if not key or not self._liaison_modifiable(key) or self.is_locked(key):
            return
        nom, ok = QInputDialog.getText(self, tr("Nouvelle liaison"), tr("Nom de la liaison :"), text=self._nom_par_defaut(key))
        if ok:
            self._liaison_ecrire(key, "nouveau", nom.strip() or None)

    def _nom_par_defaut(self, key) -> str:
        n = len(self._liaisons_possibles(key)) + 1
        return tr("Liaison {n}", n=n)

    def _liaison_ecrire(self, key, valeur, nom=None) -> None:
        """`valeur` : identifiant complet de la liaison (« o:l1 », « t:l1 »), « nouveau », ou None (hors de toute liaison)."""
        if not key or not self._liaison_modifiable(key) or self.is_locked(key):
            return
        if key.startswith("obj:"):
            self._liaison_objet(key, valeur, nom)
        else:
            self._liaison_type(key, valeur, nom)

    def _liaison_objet(self, key, valeur, nom=None) -> None:
        o = self.obj(key[4:])
        lis = self.card.setdefault("liaisons", {})
        if valeur == "nouveau":
            ident = liaisons.nouvel_id(lis)
            lis[ident] = {"nom": nom or tr("Liaison {n}", n=ident[1:]), "rotation": False}
        elif valeur:
            ident = valeur.partition(":")[2]
        else:
            ident = None
        if ident:
            o["liaison"] = ident
        else:
            o.pop("liaison", None)
        self.nettoyer_liaisons_carte(garder=(ident,) if ident else ())
        self._verrou_commun(key)
        self.commit()
        self.refresh_layers()
        self.refresh_props()

    def nettoyer_liaisons_carte(self, garder=()) -> None:
        """Dissout les liaisons d'objets qui n'ont plus qu'un membre (sauf `garder`) et retire les réglages sans membre."""
        ap = {o["id"]: o["liaison"] for o in self.objs() if o.get("liaison")}
        for orpheline in liaisons.liens_orphelins(ap) - set(garder):
            for o in self.objs():
                if o.get("liaison") == orpheline:
                    o.pop("liaison")
        vivants = {o.get("liaison") for o in self.objs()} | set(garder)
        lis = {i: r for i, r in (self.card.get("liaisons") or {}).items() if i in vivants}
        if lis:
            self.card["liaisons"] = lis
        else:
            self.card.pop("liaisons", None)

    def _verrou_commun(self, key) -> None:
        """Quand un élément rejoint une liaison, tout le monde prend le verrou le plus strict (un verrouillé suffit)."""
        membres = self._membres(key)
        if any(self.is_locked(k) for k in membres):
            for k in membres:
                if k.startswith("obj:"):
                    self.obj(k[4:])["verrou"] = True
                else:
                    self.card["verrous"][k] = True

    def _liaison_type(self, key, valeur, nom=None) -> None:
        e = self.editeur
        if not self._enregistrer_modele():
            return
        try:
            self.data.regler_liaison(e["type"], key, valeur.partition(":")[2] if valeur and valeur != "nouveau" else valeur,
                                     nom or tr("Liaison"))
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Éléments liés"), exc)
            return
        self._recharger_modele()
        self.select(key)

    def _liaison_rotation(self, on) -> None:
        key = self.sel
        ap = self._appartenance()
        if self._pl or key not in ap or not self._liaison_modifiable(key):
            return
        espace, _, ident = ap[key].partition(":")
        if espace == "o":
            self.card["liaisons"][ident]["rotation"] = bool(on)
            self.commit()
            return
        if not self._enregistrer_modele():
            return
        try:
            self.data.regler_options_liaison(self.editeur["type"], ident, rotation=bool(on))
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Éléments liés"), exc)
            return
        self._recharger_modele()
        self.select(key)

    # ------------------------------------------------------------------ bibliothèque des liaisons (fenêtre « Gérer les liaisons »)
    def liaisons_fiches(self) -> list[dict]:
        """Une fiche par liaison de la carte : {id, nom, membres [(clé, nom)], candidats [(clé, nom)], modifiable, espace}."""
        ap = self._appartenance(brut=True)
        type_id = self.card.get("type")
        sources = (("o", self.card, ["obj:" + o["id"] for o in self.objs()]), ("t", self.data.type_of(type_id), list(self.data.calques(type_id))))
        fiches = []
        for espace, src, toutes in sources:
            for ident, r in (src.get("liaisons") or {}).items():
                lid = f"{espace}:{ident}"
                membres = [k for k in toutes if ap.get(k) == lid]
                fiches.append({"id": lid, "nom": r.get("nom") or ident, "espace": espace, "rotation": bool(r.get("rotation")),
                               "membres": [(k, self._nom_element(k)) for k in membres],
                               "candidats": [(k, self._nom_element(k)) for k in toutes if k not in membres],
                               "modifiable": espace == "o" or bool(getattr(self, "editeur", None))})
        return fiches

    def liaison_renommer(self, lid: str, nom: str) -> None:
        espace, _, ident = lid.partition(":")
        nom = nom.strip()
        if not nom:
            return
        if espace == "o":
            self.card["liaisons"][ident]["nom"] = nom
            self.commit()
        elif self._enregistrer_modele():
            self.data.regler_options_liaison(self.editeur["type"], ident, nom=nom)
            self._recharger_modele()
        self.refresh_props()

    def liaison_membre(self, key: str, lid: str | None) -> None:
        """Fait entrer `key` dans la liaison `lid`, ou l'en fait sortir (None) ; la sélection de la fenêtre est conservée."""
        prec = self.sel
        self._liaison_ecrire(key, lid)
        if prec:
            self.select(prec)
