"""« Locataires à confirmer » ne relit pas toute la résidence pour chaque compte qui attend (#4496)."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.bailleur import LocationBail
from app.models.core import StatutUtilisateur, TypeLien, TypeLot
from tests.aides_base import compte
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import lot_neuf, rattacher_au_lot
from tests.aides_requetes import compteur, repetees
from tests.aides_second_locataire import ROUTE, au_fichier, cs_fixture  # noqa: F401

#: Une table que seule la lecture de tous les locataires ouvre ; une autre, celle de tous les
#: propriétaires.
DE_TOUTE_LA_RESIDENCE = ("FROM arrivee_declaree", "FROM vente_lot")


def _en_attente(moteur, rangs: range, *, inscrit: bool) -> None:
    """Chacun chez son bailleur : un logement et une cave, loués sous son nom, sans prénom."""
    with Session(moteur) as s:
        for i in rangs:
            lettre = chr(ord("a") + i)
            proprietaire, famille = f"Durand{lettre}", f"Leroy{lettre}"
            son_bailleur = {"nom": proprietaire, "prenom": "Paul"}
            if inscrit:
                chez = compte(s, **son_bailleur, statut=StatutUtilisateur.copropriétaire_bailleur)
            for nature in (TypeLot.appartement, TypeLot.cave):
                lot = lot_neuf(s, f"{i}{nature.value}")
                lot.type = nature
                au_fichier(s, lot, f"{proprietaire.upper()} Paul")
                s.add(LocationBail(lot_id=lot.id, locataire_nom=famille))
                if inscrit:
                    rattacher_au_lot(s, chez, lot, TypeLien.bailleur)
            compte(
                s,
                nom=famille,
                prenom="Zoé",
                statut=StatutUtilisateur.locataire,
                nom_proprietaire=proprietaire,
                actif=False,
            )
        s.commit()


@pytest.mark.parametrize("inscrit", [True, False], ids=["bailleur inscrit", "fichier des lots"])
def test_la_residence_se_lit_une_fois(moteur, cs, inscrit):
    comptes, lus = (2, 6), []
    for avant, apres in zip((0, *comptes), comptes):
        _en_attente(moteur, range(avant, apres), inscrit=inscrit)
        with compteur(moteur) as vues:
            assert cs.get(ROUTE).status_code == 200
        lus.append([sum(table in v for v in vues) for table in DE_TOUTE_LA_RESIDENCE])
    assert lus[0] == lus[1], f"{comptes} comptes : {lus}\n{repetees(vues)}"
