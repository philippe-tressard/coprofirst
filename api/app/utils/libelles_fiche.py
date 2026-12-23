"""Les libellés que la fiche du conseil SERT avec ses codes (#3780) : le lien d'un compte à
un lot, l'état d'un bail, l'état d'un badge.

Le site les rend ailleurs par ses propres tables (`#lib/liens-lot`, `#lib/bail`), mais la
fiche s'exporte en PDF : un document que le serveur compose ne peut pas lire une table du
front. Les libellés sont donc servis avec la fiche, et l'écran de la fiche les lit ici —
une seule écriture pour l'écran et pour le PDF. Leur anglais vit dans `textes` du catalogue
(`messages_api.texte`, 🔒 `test_messages_api.py`).
"""

from __future__ import annotations

from app.models.core import StatutUtilisateur
from app.utils import messages_api
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.roles_libelles import LIBELLES_STATUT
from app.utils.valeurs import valeur

#: `TypeLien` — les mots de la liste déroulante du site (`#lib/liens-lot`). Un copropriétaire
#: s'y dit par son STATUT : la phrase vient de `roles_libelles`, jamais réécrite ici.
LIBELLES_LIEN: dict[str, str] = {
    "propriétaire": LIBELLES_STATUT[StatutUtilisateur.copropriétaire_résident.value],
    "bailleur": LIBELLES_STATUT[StatutUtilisateur.copropriétaire_bailleur.value],
    "locataire": "Locataire",
    "mandataire": "Mandataire (gestion)",
}

#: `StatutBail` — les mots de `#lib/bail` ; « Bail terminé » et non « Terminé », que le
#: catalogue traduit déjà pour une affaire (« Done ») : un mot, une notion.
LIBELLES_STATUT_BAIL: dict[str, str] = {
    "actif": "Actif",
    "en_cours_sortie": "En cours de sortie",
    "termine": "Bail terminé",
}

#: `StatutAcces`.
LIBELLES_STATUT_ACCES: dict[str, str] = {
    "actif": "Actif",
    "suspendu": "Suspendu",
    "perdu": "Perdu",
}


#: `StatutDelegation` — les mots de `#lib/delegations`.
LIBELLES_STATUT_DELEGATION: dict[str, str] = {
    "en_attente": "En attente",
    "active": "Active",
    "revoquee": "Révoquée",
    "expiree": "Expirée",
}


def _libelle(table: dict[str, str], code, langue: str) -> str:
    """Le libellé d'un code — le code tel quel s'il est inconnu : il doit se voir."""
    cle = str(valeur(code) or "")
    return messages_api.texte(table.get(cle, cle), langue)


def libelle_lien(code, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« bailleur » → « Copropriétaire bailleur »."""
    return _libelle(LIBELLES_LIEN, code, langue)


def libelle_lien_du_fichier(langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Le lien de qui n'est nommé que par le fichier des lots : « Copropriétaire ». Le fichier
    ne dit pas s'il habite son lot — « résident » se lisait sur un logement loué."""
    return messages_api.texte("Copropriétaire", langue)


def libelle_statut_bail(code, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« en_cours_sortie » → « En cours de sortie »."""
    return _libelle(LIBELLES_STATUT_BAIL, code, langue)


def libelle_statut_acces(code, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« perdu » → « Perdu »."""
    return _libelle(LIBELLES_STATUT_ACCES, code, langue)


def libelle_statut_delegation(code, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """« revoquee » → « Révoquée »."""
    return _libelle(LIBELLES_STATUT_DELEGATION, code, langue)
