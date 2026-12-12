"""Types de carte personnels : copie indépendante d'un type du pack (et de ses variantes), rangée dans les données de l'utilisateur.

Un type personnel est un DOSSIER autonome `USERDATA/DONNEES/<pack>/types_perso/<nom>_<code>/` (le nom du type, un code calculé par l'application ; c'est aussi
l'identifiant du type) : `type.json`, `styles/` (ses variantes), `images/` et `polices/` (copies de ce dont il a besoin). Supprimer le dossier supprime tout.
C'est une copie TOTALE : plus d'héritage, plus de lien vivant avec le type d'origine. Il porte une fiche `perso` :
    origine       {pack, version, type, style, empreinte} : d'où il vient et l'état de la source au moment de la copie
                  (l'empreinte permettra plus tard de savoir ce qui a changé de chaque côté)
    compatible    {mode: "tous" | "pack" | "liste", packs: [...]} : calculé à la copie, modifiable
    cree          date de la copie
Au chargement (`Pack.reload`), un type personnel qui ne peut pas servir (nœud absent, pack non prévu, fichier invalide) est mis de côté avec ses
raisons ; les cartes qui l'utilisent retombent alors sur le type d'origine (`Pack.upgrade`) s'il existe. Rien n'est jamais effacé."""
from .analyse import styles_du_type, dependances, compatibilite_auto, compatible_avec, verifier
from .cycle import dupliquer, supprimer, migrer_anciens
from .elements import reparer_blocs, ajouter_element, ajouter_bloc, ajouter_bloc_texte, supprimer_bloc
from .fichiers import IMG_EXTS, DOSSIER, nettoyer, empreinte, racine, dossier_de, rapatrier_images, fichiers_slug
from .lecture import categories_element, WIDGETS_LIBELLE, libelles_element, selecteurs_possibles, lire_element, resume_element
from .modification import modifier_type, Modification
from .modele import carte_modele, fin_edition, enregistrer_modele
from .ordre import depend_de, placer_avant, elements_ordonnes, deplacer_element, auxiliaires, auxiliaires_de
from .partage import EXT_TYPE, exporter, importer
from .reglage import regler_element
from .liaisons import regler_liaison, regler_options_liaison, nettoyer_liaisons
from .versions import VERSIONS, GARDER, dossier_versions, _empreinte_dossier, versions, sauvegarder, restaurer, repli

__all__ = [
    "modifier_type",
    "Modification",
    "styles_du_type",
    "dependances",
    "compatibilite_auto",
    "compatible_avec",
    "verifier",
    "dupliquer",
    "supprimer",
    "migrer_anciens",
    "reparer_blocs",
    "ajouter_element",
    "ajouter_bloc",
    "ajouter_bloc_texte",
    "supprimer_bloc",
    "IMG_EXTS",
    "DOSSIER",
    "nettoyer",
    "empreinte",
    "racine",
    "dossier_de",
    "rapatrier_images",
    "fichiers_slug",
    "categories_element",
    "WIDGETS_LIBELLE",
    "libelles_element",
    "selecteurs_possibles",
    "lire_element",
    "resume_element",
    "carte_modele",
    "fin_edition",
    "enregistrer_modele",
    "depend_de",
    "placer_avant",
    "elements_ordonnes",
    "deplacer_element",
    "auxiliaires",
    "auxiliaires_de",
    "EXT_TYPE",
    "exporter",
    "importer",
    "regler_element",
    "regler_liaison",
    "regler_options_liaison",
    "nettoyer_liaisons",
    "VERSIONS",
    "GARDER",
    "dossier_versions",
    "_empreinte_dossier",
    "versions",
    "sauvegarder",
    "restaurer",
    "repli",
]
