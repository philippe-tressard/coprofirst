"""Une vente pour les tests (#4129) : ses lignes seules (`vente_enregistree`), ou le geste entier
(`vendre`), et le relevé de la base qui juge son annulation."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlmodel import SQLModel, select

from app.models.bailleur import LocationBail
from app.models.core import StatutUtilisateur, TypeLien, UserLot
from app.models.roles import role_principal
from app.models.ventes import RoleVente, Vente, VenteLot, VentePartie
from app.schemas_ventes import VenteEnregistrement, VenteSaisie
from app.utils import horloge
from app.utils.vente_geste import enregistrer
from app.utils.vente_preparation import preparer
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil, lot_neuf, rattacher_au_lot


def vente_enregistree(
    session, lots, *, vendeurs=(), acheteurs=(), sans_compte=(), le: datetime | None = None
) -> Vente:
    """`acheteurs` : des comptes ; `sans_compte` : des couples (nom, prénom) — prénom vide, une
    société."""
    le = le or horloge.maintenant()
    vente = Vente(date_vente=le.date(), enregistree_le=le)
    session.add(vente)
    session.flush()
    session.add_all([VenteLot(vente_id=vente.id, lot_id=lot.id) for lot in lots])
    for role, comptes in ((RoleVente.vendeur, vendeurs), (RoleVente.acheteur, acheteurs)):
        session.add_all(
            [VentePartie(vente_id=vente.id, role=role.value, compte_id=c.id) for c in comptes]
        )
    session.add_all(
        [
            VentePartie(vente_id=vente.id, role=RoleVente.acheteur.value, nom=nom, prenom=prenom)
            for nom, prenom in sans_compte
        ]
    )
    session.commit()
    return vente


RESIDENT = StatutUtilisateur.copropriétaire_résident
BAILLEUR = StatutUtilisateur.copropriétaire_bailleur
LOCATAIRE = StatutUtilisateur.locataire


def compte_de(session, nom, statut=RESIDENT, **champs):
    roles = {LOCATAIRE: "résident", BAILLEUR: "propriétaire"}.get(statut, "propriétaire,résident")
    roles = champs.pop("roles", roles)
    role = role_principal(roles.split(","), defaut="résident")
    return compte(session, nom=nom, statut=statut, roles_json=roles, role=role, **champs)


def saisie_de(lots, vendeurs, acheteurs, **champs) -> dict:
    """`acheteurs` : des comptes, ou des couples (nom, prénom)."""
    return {
        "lot_ids": [lot.id for lot in lots],
        "date_vente": horloge.aujourd_hui(),
        "vendeur_ids": [v.id for v in vendeurs],
        "acheteurs": [
            {"nom": a[0], "prenom": a[1]} if isinstance(a, tuple) else {"compte_id": a.id}
            for a in acheteurs
        ],
        **champs,
    }


def vendre(session, lots, vendeurs, acheteurs, *, acteur=None, **champs) -> Vente:
    """Le récapitulatif, puis l'enregistrement — comme l'écran."""
    saisie = saisie_de(lots, vendeurs, acheteurs, **champs)
    plan = preparer(session, VenteSaisie(**saisie))
    vente, _ = enregistrer(
        session,
        VenteEnregistrement(**saisie, empreinte=plan.empreinte),
        acteur or conseil(session),
    )
    session.commit()
    session.expire_all()
    return vente


def lot_loue(session, lot, bailleur) -> LocationBail:
    """Ce lot est à ce bailleur, et loué à un arrivant."""
    rattacher_au_lot(session, bailleur, lot, TypeLien.bailleur)
    bail = session.get(LocationBail, arrivant_saisi(session, bailleur, lot).id)
    bail.bailleur_id = bailleur.id
    session.add(bail)
    session.commit()
    return bail


def liens_du_lot(session, lot) -> set[tuple]:
    return {
        (ul.user_id, ul.type_lien.value, ul.actif)
        for ul in session.exec(select(UserLot).where(UserLot.lot_id == lot.id))
    }


#: Ce qui garde la mémoire du geste : seul le reste doit revenir à l'identique.
_MEMOIRE = {"vente", "vente_lot", "vente_partie", "vente_effet", "geste_bail"}
#: L'heure et l'auteur du dernier geste sur un badge ; le motif d'une délégation, effacé.
_NE_REVIENT_PAS = {"modifie_le", "modifie_par_id", "motif"}


def releve_de_la_base(session) -> dict:
    """Toute la base, hors ce qui garde la mémoire du geste."""
    session.expire_all()
    return {
        nom: sorted(
            str({k: v for k, v in ligne.items() if k not in _NE_REVIENT_PAS})
            for ligne in session.execute(table.select()).mappings()
        )
        for nom, table in SQLModel.metadata.tables.items()
        if nom not in _MEMOIRE
    }


@pytest.fixture(name="lot")
def lot_fixture(session):
    return lot_neuf(session, "12")


@pytest.fixture(name="vendeur")
def vendeur_fixture(session, lot):
    """Le copropriétaire bailleur de ce lot."""
    compte = compte_de(session, "Ancien", BAILLEUR)
    rattacher_au_lot(session, compte, lot, TypeLien.bailleur)
    return compte
