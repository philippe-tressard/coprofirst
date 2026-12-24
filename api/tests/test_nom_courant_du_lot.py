"""Un lot garde la désignation du règlement et porte un nom courant (#3959).

Tout est FICTIF : lots 963 et 964, « Local à vélos ».
"""

from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import engine
from app.main import app
from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.roles import RoleUtilisateur
from app.utils.etat_descriptif_application import appliquer, poser
from app.utils.etat_descriptif_mentions import designation_de
from app.utils.libelles_lot import nom_du_lot
from tests.aides_http import base_http, client_http


def test_le_nom_courant_nomme_le_lot_et_garde_son_numero():
    lot = SimpleNamespace(numero="12", nature="divers", type="appartement", nom_courant=None)
    assert nom_du_lot(lot) == "Divers (lot\u00a012)", "sans nom courant, rien ne change"
    lot.nom_courant = "  "
    assert nom_du_lot(lot) == "Divers (lot\u00a012)"
    lot.nom_courant = "Local à vélos"
    assert nom_du_lot(lot) == "Local à vélos (lot\u00a012)"
    #  Le nom saisi ne se traduit pas ; le mot « lot », si.
    assert nom_du_lot(lot, "en") == "Local à vélos (unit\u00a012)"


def test_un_code_de_classeur_n_est_pas_un_terme_du_reglement():
    for code in ("PS", "ca", " T2 ", "DIV", "", None, *(n.value for n in NatureLot)):
        assert designation_de(code) is None, code
    assert designation_de(" Remise ") == "Remise"


def test_la_lecture_par_l_assistant_ne_pose_pas_sa_categorie_comme_terme_de_l_acte():
    """L'assistant rend une des cinq natures, pas le mot du règlement."""
    from app.utils import etat_descriptif_ia as ia
    from app.utils.etat_descriptif import lire

    lecture = ia.LectureIA.model_validate(
        {
            "cles": [{"libelle": "Charges générales", "denominateur": 1000}],
            "lots": [{"lot": "963", "nature": "divers", "page_source": "p. 1"}],
        }
    )
    lignes = lire(ia.en_tableau(lecture)).lignes
    assert [(li.nature, designation_de(li.nature)) for li in lignes] == [("divers", None)]


def test_un_reimport_met_a_jour_la_designation_et_garde_le_nom_courant(batiments, lots_jetables):
    with Session(engine) as session:
        lot = Lot(numero="963", batiment_id=batiments[0], nom_courant="Local à vélos")
        session.add(lot)
        session.flush()
        for mention in ("Remise", "Local"):
            poser(session, [["lot", "nature"], ["963", mention]])
            appliquer(session)
            assert (lot.designation_reglement, lot.nature) == (mention, NatureLot.divers)
            assert lot.nom_courant == "Local à vélos"
        session.rollback()


def test_le_conseil_nomme_un_lot_et_rien_d_autre(batiments, lots_jetables):
    with Session(engine) as session:
        lot = Lot(
            numero="964",
            batiment_id=batiments[0],
            type=TypeLot.appartement,
            nature=NatureLot.divers,
            designation_reglement="Remise",
        )
        session.add(lot)
        session.commit()
        lot_id = lot.id
    app.dependency_overrides[require_cs_or_admin] = lambda: None
    try:
        client = TestClient(app)
        url = f"/lots/admin/{lot_id}/nom-courant"
        assert client.patch(url, json={"nom_courant": " Local à vélos "}).json() == {
            "nom_courant": "Local à vélos",
            "nom_du_lot": "Local à vélos (lot\u00a0964)",
        }
        assert client.patch(url, json={"nom_courant": "x" * 61}).status_code == 422
        assert client.patch("/lots/admin/999999/nom-courant", json={}).status_code == 404
        assert client.patch(url, json={"nom_courant": " "}).json() == {
            "nom_courant": None,
            "nom_du_lot": "Divers (lot\u00a0964)",
        }
    finally:
        app.dependency_overrides.pop(require_cs_or_admin, None)
    with Session(engine) as session:
        assert session.get(Lot, lot_id).designation_reglement == "Remise"


def test_un_resident_ne_nomme_pas_un_lot(batiments):
    """Le refus du RÔLE (403), pas seulement celui de l'anonyme (401)."""
    refus = {None: 401, RoleUtilisateur.résident: 403, RoleUtilisateur.propriétaire: 403}
    with base_http() as moteur:
        with Session(moteur) as session:
            lot = Lot(numero="964", batiment_id=batiments[0])
            session.add(lot)
            session.commit()
            lot_id = lot.id
        for role, code in refus.items():
            http, _ = client_http(moteur, role)
            reponse = http.patch(f"/lots/admin/{lot_id}/nom-courant", json={"nom_courant": "Vélos"})
            assert reponse.status_code == code, role
        with Session(moteur) as session:
            assert session.get(Lot, lot_id).nom_courant is None
