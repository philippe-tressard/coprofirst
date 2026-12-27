"""L'étage d'un lot, corrigé dans Admin › Copropriété › Lots (#4217).

Il ne s'écrivait que par l'occupant, depuis son profil (`test_etage_du_lot.py`), ou par
un import de l'état descriptif : un lot sans occupant inscrit ne se corrigeait pas. Tout
est FICTIF : lots 965 et 966.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.database import engine
from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.roles import RoleUtilisateur
from app.utils.etages import ETAGE_HORS_BORNES, ETAGE_MAX, ETAGE_MIN
from app.utils.etat_descriptif_application import appliquer, poser
from tests.aides_http import base_http, client_http
from tests.aides_sources import modules_app


@pytest.fixture
def lot_a_corriger(batiments):
    """`(moteur, identifiant)` d'un lot au 4ᵉ étage, dans une base jetable."""
    with base_http() as moteur:
        with Session(moteur) as session:
            lot = Lot(
                numero="965",
                batiment_id=batiments[0],
                type=TypeLot.appartement,
                nature=NatureLot.logement,
                numero_usage="99",
                superficie=42.5,
                etage=4,
            )
            session.add(lot)
            session.commit()
            yield moteur, lot.id


def _etage_en_base(moteur, lot_id):
    with Session(moteur) as session:
        return session.get(Lot, lot_id).etage


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_le_conseil_et_l_administration_corrigent_l_etage(lot_a_corriger, role):
    moteur, lot_id = lot_a_corriger
    http, _ = client_http(moteur, role)
    reponse = http.patch(f"/lots/admin/{lot_id}/etage", json={"etage": 2})
    assert reponse.status_code == 200
    assert reponse.json() == {
        "etage": 2,
        "etage_libelle": "2ème",
        "etage_libelle_complet": "2ème étage",
    }
    with Session(moteur) as session:
        relu = session.get(Lot, lot_id)
        assert relu.etage == 2
        #  Le geste n'écrit que l'étage.
        assert (relu.numero, relu.numero_usage, relu.superficie) == ("965", "99", 42.5)
    assert http.patch("/lots/admin/999999/etage", json={"etage": 2}).status_code == 404


@pytest.mark.parametrize(
    "role,code",
    [(None, 401), (RoleUtilisateur.résident, 403), (RoleUtilisateur.propriétaire, 403)],
)
def test_un_resident_ne_corrige_pas_l_etage_d_un_lot(lot_a_corriger, role, code):
    moteur, lot_id = lot_a_corriger
    http, _ = client_http(moteur, role)
    assert http.patch(f"/lots/admin/{lot_id}/etage", json={"etage": 2}).status_code == code
    assert _etage_en_base(moteur, lot_id) == 4


def test_les_bornes_du_profil_valent_ici(lot_a_corriger):
    """Les bornes passent — `0` est le rez-de-chaussée —, au-delà rien ne s'écrit."""
    moteur, lot_id = lot_a_corriger
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    url = f"/lots/admin/{lot_id}/etage"
    for admis in (ETAGE_MAX, 0, ETAGE_MIN):
        assert http.patch(url, json={"etage": admis}).json()["etage"] == admis
        assert _etage_en_base(moteur, lot_id) == admis
    for refuse in (ETAGE_MIN - 1, ETAGE_MAX + 1):
        reponse = http.patch(url, json={"etage": refuse})
        assert (reponse.status_code, reponse.json()["detail"]) == (400, ETAGE_HORS_BORNES)
        assert _etage_en_base(moteur, lot_id) == ETAGE_MIN


def test_l_etage_se_vide_et_un_corps_vide_n_efface_rien(lot_a_corriger):
    moteur, lot_id = lot_a_corriger
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    url = f"/lots/admin/{lot_id}/etage"
    assert http.patch(url, json={}).status_code == 422
    assert _etage_en_base(moteur, lot_id) == 4
    assert http.patch(url, json={"etage": None}).json() == {
        "etage": None,
        "etage_libelle": "",
        "etage_libelle_complet": "",
    }
    assert _etage_en_base(moteur, lot_id) is None


def test_la_correction_n_ouvre_que_l_etage():
    from app.routers.lots_admin import EtageCorrige

    assert set(EtageCorrige.model_fields) == {"etage"}


def test_un_import_sans_niveau_garde_l_etage_corrige(batiments, lots_jetables):
    """L'aide du champ le dit : le fichier ne l'emporte que s'il donne un niveau."""
    with Session(engine) as session:
        lot = Lot(numero="966", batiment_id=batiments[0], etage=-1)
        session.add(lot)
        session.flush()
        for niveau, attendu in (("", -1), ("2SS", -2)):
            poser(session, [["lot", "nature", "niveau"], ["966", "Cave", niveau]])
            appliquer(session)
            assert lot.etage == attendu
        session.rollback()


def test_les_bornes_ne_se_jugent_qu_a_la_porte():
    """Le refus était écrit trois fois ; une quatrième route allait le recopier."""
    copies = [
        m.rel
        for m in modules_app(minimum=100)
        if m.rel != "utils/etages.py" and "etage_hors_bornes" in m.source.casefold()
    ]
    assert not copies, f"employer `utils/etages.etage_admis` : {copies}"
