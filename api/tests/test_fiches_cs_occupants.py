"""Un logement loué à deux, un bail à un seul nom (23/12/2026).

Le titulaire du bail n'a pas de compte ; sa conjointe s'est inscrite, liée au lot comme
locataire. Sa fiche lui reprochait « sans bail enregistré » et ne nommait que lui comme
occupant. Ce que ce fichier tient : le bail EN COURS du lot la couvre — un bail terminé,
un lien coupé ou un autre lot, non — et la fiche nomme les deux, chacun une fois.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session, select

from app.models.core import (
    LocationBail,
    RoleUtilisateur,
    StatutBail,
    StatutUtilisateur,
    TypeLien,
    UserLot,
)
from app.routers.admin.fiches_pdf import html_fiche_personne
from app.routers.admin.fiches_schemas import FichePersonne
from tests.aides_base import compte
from tests.aides_fiches_cs import dossier_d_essai
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)


def _conjointe(moteur, ids, *, lot="logement", actif=True, au_bail=False, bail_termine=False):
    """La conjointe inscrite, liée à ce lot ; rend son identifiant."""
    with Session(moteur) as s:
        alice = compte(
            s,
            prefixe="alice",
            prenom="Alice",
            nom="PERRIN",
            statut=StatutUtilisateur.locataire,
        )
        s.add(UserLot(user_id=alice.id, lot_id=ids[lot], type_lien=TypeLien.locataire, actif=actif))
        bail = s.exec(select(LocationBail).where(LocationBail.lot_id == ids["logement"])).one()
        if au_bail:
            bail.locataire_id = alice.id
        if bail_termine:
            bail.statut = StatutBail.termine
            bail.date_sortie_reelle = date(2026, 12, 1)
        s.add(bail)
        s.commit()
        return alice.id


def _fiche(moteur, user_id) -> dict:
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    reponse = http.get(f"/admin/fiches/personnes/{user_id}")
    assert reponse.status_code == 200, reponse.text
    return reponse.json()


def _sans_bail(fiche) -> bool:
    return "compte_sans_bail" in {c["code"] for c in fiche["a_verifier"]}


def test_le_bail_du_conjoint_couvre_le_locataire_inscrit(moteur):
    ids = dossier_d_essai(moteur)
    fiche = _fiche(moteur, _conjointe(moteur, ids))
    assert not _sans_bail(fiche)
    assert fiche["baux"] == []  # le bail reste à son titulaire
    occupants = fiche["lots"][0]["occupants"]
    assert [(p["nom"], p["source"]) for p in occupants] == [
        ("Paul ROUSSEL", "bail"),
        ("Alice PERRIN", None),
    ]


@pytest.mark.parametrize(
    "cas", [{"bail_termine": True}, {"actif": False}, {"lot": "place"}], ids=lambda c: next(iter(c))
)
def test_sans_bail_en_cours_sur_son_lot_l_alerte_reste(moteur, cas):
    ids = dossier_d_essai(moteur)
    assert _sans_bail(_fiche(moteur, _conjointe(moteur, ids, **cas)))


def test_le_titulaire_du_bail_lie_au_lot_n_est_nomme_qu_une_fois(moteur):
    ids = dossier_d_essai(moteur)
    fiche = _fiche(moteur, _conjointe(moteur, ids, au_bail=True))
    assert [p["nom"] for p in fiche["lots"][0]["occupants"]] == ["Alice PERRIN"]


def test_la_bailleresse_et_le_pdf_nomment_les_deux_occupants(moteur):
    ids = dossier_d_essai(moteur)
    _conjointe(moteur, ids)
    fiche = _fiche(moteur, ids["claire"])
    assert [p["nom"] for p in fiche["lots"][0]["occupants"]] == ["Paul ROUSSEL", "Alice PERRIN"]
    html = html_fiche_personne(
        FichePersonne.model_validate(fiche), site_nom="R", logo_png=None, langue="fr"
    )
    assert "Paul ROUSSEL" in html and "Alice PERRIN" in html
