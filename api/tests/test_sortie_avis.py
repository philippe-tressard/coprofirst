"""Le locataire apprend la fin de sa location enregistrée d'avance, et son annulation (#4132)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.core import Notification, RoleUtilisateur, StatutUtilisateur, Utilisateur
from app.utils import horloge
from app.utils.email.langue_envoi import resoudre
from tests.aides_base import compte
from tests.aides_envois import courriels, rendre  # noqa: F401 — la fixture
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)


def _dans(jours: int) -> str:
    return str(horloge.aujourd_hui() + timedelta(days=jours))


@pytest.fixture()
def conseil(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


@pytest.fixture()
def loue(moteur, conseil, courriels) -> dict:
    """Un logement et une place, loués ensemble par une personne inscrite."""
    with Session(moteur) as s:
        lots = [
            Lot(numero="12", type="appartement", batiment_id=1),
            Lot(numero="50", type="parking", batiment_id=1),
        ]
        s.add_all(lots)
        qui = compte(s, nom="Ancien", prenom="Luc", statut=StatutUtilisateur.locataire)
        s.commit()
        ids = {"qui": qui.id, "lots": [lot.id for lot in lots]}
    ids["baux"] = _arrive(conseil, ids["lots"], str(date(2025, 1, 1)), locataire_id=ids["qui"])
    assert not courriels
    return ids


def _arrive(http, lots, entree, **qui) -> list[int]:
    corps = {"lot_ids": lots, "date_entree": entree, **qui}
    reponse = http.post("/bailleur/arrivants", json=corps)
    assert reponse.status_code == 201, reponse.text
    return [b["id"] for b in reponse.json()]


def _dits(courriels) -> list[dict]:
    return [resoudre(contexte, "fr") for _, _, contexte in courriels]


def _cloches(moteur, qui) -> list[tuple[str, str]]:
    with Session(moteur) as s:
        lues = select(Notification).where(Notification.destinataire_id == qui)
        return [(n.titre, n.corps) for n in s.exec(lues.order_by(Notification.id)).all()]


def _terminer(http, bail, jours):
    return http.post(
        f"/bailleur/arrivants/{bail}/terminer", json={"date_sortie_reelle": _dans(jours)}
    )


def test_une_sortie_a_venir_et_son_annulation_se_disent(moteur, conseil, loue, courriels):
    bail = loue["baux"][0]
    assert _terminer(conseil, bail, 20).status_code == 200
    ((code, _, _),), (contexte,) = courriels, _dits(courriels)
    assert code == "sortie_locataire" and not contexte["annulee"] and contexte["date_sortie"]
    assert "lot\u00a012" in contexte["lots"] and "50" not in contexte["lots"]
    #  La même date, dite de nouveau : rien n'a changé.
    assert _terminer(conseil, bail, 20).status_code == 200
    assert len(courriels) == 1
    assert _terminer(conseil, bail, 25).status_code == 200
    assert conseil.post(f"/bailleur/arrivants/{bail}/annuler-sortie").status_code == 200
    assert [c["annulee"] for _, _, c in courriels] == [False, False, True]
    titres = [titre for titre, _ in _cloches(moteur, loue["qui"])]
    enregistree = "La fin de votre location est enregistrée"
    assert titres == [enregistree] * 2 + ["La fin de votre location est annulée"]


def test_un_depart_du_jour_ne_s_annonce_pas(moteur, conseil, loue, courriels):
    assert _terminer(conseil, loue["baux"][0], 0).status_code == 200
    assert not courriels and not _cloches(moteur, loue["qui"])


def test_l_arrivee_d_un_autre_previent_une_fois_pour_tous_les_lots(
    moteur, conseil, loue, courriels
):
    """Et supprimer l'arrivant, saisi par erreur, le dit aussi."""
    (nouveau, place) = _arrive(conseil, loue["lots"], _dans(30), locataire_nom="NOUVEAU")
    (contexte,) = _dits(courriels)
    assert "12" in contexte["lots"] and "50" in contexte["lots"]
    assert "NOUVEAU" not in str(_dits(courriels)) + str(_cloches(moteur, loue["qui"]))
    courriels.clear()
    assert conseil.delete(f"/bailleur/baux/{nouveau}").status_code == 204
    (contexte,) = _dits(courriels)
    assert contexte["annulee"] and "50" not in contexte["lots"]


def test_le_bailleur_previent_comme_le_conseil(moteur, loue, courriels):
    http, bailleur = client_http(moteur, RoleUtilisateur.propriétaire)
    with Session(moteur) as s:
        s.get(LocationBail, loue["baux"][0]).bailleur_id = bailleur
        s.commit()
    route = f"/bailleur/baux/{loue['baux'][0]}"
    corps = {"date_sortie_reelle": _dans(20)}
    assert http.post(f"{route}/terminer", json=corps).status_code == 200
    assert http.post(f"{route}/annuler-sortie").status_code == 200
    assert [c["annulee"] for _, _, c in courriels] == [False, True]


def test_dans_sa_langue(moteur, conseil, loue):
    with Session(moteur) as s:
        s.get(Utilisateur, loue["qui"]).langue = "en"
        s.commit()
    assert _terminer(conseil, loue["baux"][0], 20).status_code == 200
    ((titre, corps),) = _cloches(moteur, loue["qui"])
    assert titre == "The end of your tenancy is recorded"
    assert corps.startswith("You keep your access up to and including ") and "é" not in corps


def test_selon_son_profil(moteur, conseil, loue):
    with Session(moteur) as s:
        s.get(Utilisateur, loue["qui"]).preferences_notifications = '{"mon_batiment_app": false}'
        s.commit()
    assert _terminer(conseil, loue["baux"][0], 20).status_code == 200
    assert not _cloches(moteur, loue["qui"])


@pytest.mark.parametrize("annulee", [False, True])
def test_le_courriel_se_lit(annulee):
    contexte = {
        "destinataire": {"prenom": "Luc", "nom": "Ancien"},
        "lots": "Logement 12",
        "date_sortie": "" if annulee else "31 mars 2027",
        "annulee": annulee,
    }
    objet, rendu = rendre("sortie_locataire", contexte)
    assert objet.startswith("Fin de location " + ("annulée" if annulee else "enregistrée"))
    assert ("31 mars 2027" in rendu) is not annulee
    assert ("vous gardez vos badges" in rendu) is not annulee
