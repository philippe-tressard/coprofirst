"""Les départs, vus et décidés par le conseil : garder ouvert, fermer plus tôt (#4132)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.core import Notification, RoleUtilisateur, StatutUtilisateur, Utilisateur
from app.models.departs import DepartCompte
from app.models.roles import ROLE_OPERATEUR
from app.utils import horloge
from app.utils.depart_compte.tache import fermer_les_comptes_partis
from app.utils.email.langue_envoi import resoudre
from app.utils.suppression_compte import supprimer_compte
from tests.aides_base import compte
from tests.aides_envois import courriels  # noqa: F401 — la fixture
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_location import lot_neuf


@pytest.fixture()
def conseil(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


@pytest.fixture()
def parti(moteur) -> int:
    with Session(moteur) as s:
        qui = compte(s, nom="Ancien", prenom="Luc", statut=StatutUtilisateur.locataire)
        sorti = horloge.aujourd_hui() - timedelta(days=60)
        s.add(
            LocationBail(
                lot_id=lot_neuf(s, "12").id,
                locataire_id=qui.id,
                date_entree=sorti - timedelta(days=400),
                date_sortie_reelle=sorti,
                statut=StatutBail.termine,
            )
        )
        s.commit()
        return qui.id


def _passer(moteur) -> dict:
    with Session(moteur) as s:
        return fermer_les_comptes_partis(s, lambda *_: True)


def _vu(reponse, compte_id) -> dict:
    assert reponse.status_code == 200, reponse.text
    (ligne,) = [d for d in reponse.json() if d["compte_id"] == compte_id]
    return ligne


def _titres(moteur, compte_id) -> list[str]:
    with Session(moteur) as s:
        lues = select(Notification).where(Notification.destinataire_id == compte_id)
        return [n.titre for n in s.exec(lues.order_by(Notification.id)).all()]


def test_la_liste_dit_ou_en_est_chaque_compte(moteur, conseil, parti):
    with Session(moteur) as s:
        inconnu = compte(s, nom="Durand", prenom="Paul", statut=StatutUtilisateur.locataire).id
        s.commit()
    vu = _vu(conseil.get("/admin/departs"), parti)
    assert (vu["etat"], vu["ferme_prevu_le"]) == ("a_prevenir", None)
    _passer(moteur)
    vu = _vu(conseil.get("/admin/departs"), parti)
    assert vu["etat"] == "prevenu" and vu["nom_affiche"] == "Luc ANCIEN"
    assert vu["ferme_prevu_le"] == str(horloge.aujourd_hui() + timedelta(days=30))
    sans = _vu(conseil.get("/admin/departs"), inconnu)
    assert (sans["etat"], sans["depart_le"], sans["ferme_prevu_le"]) == ("sans_depart", None, None)
    refus = conseil.post(f"/admin/departs/{inconnu}/fermer", json={"motif": "Parti"})
    assert refus.status_code == 409


def test_garder_ouvert_tient_tant_que_la_decision_tient(moteur, conseil, parti):
    _passer(moteur)
    vu = _vu(conseil.put(f"/admin/departs/{parti}/garde", json={"motif": " Revient "}), parti)
    assert (vu["etat"], vu["motif"], vu["ferme_prevu_le"]) == ("garde", "Revient", None)
    assert vu["decide_par"]
    assert _titres(moteur, parti)[-1] == "Votre compte reste ouvert"
    assert _passer(moteur) == {"prevenus": 0, "echecs_envoi": 0, "fermes": 0, "suspendus": 0}
    vu = _vu(conseil.delete(f"/admin/departs/{parti}/garde"), parti)
    assert (vu["etat"], vu["motif"], vu["decide_par"]) == ("a_prevenir", None, None)
    assert _passer(moteur)["prevenus"] == 1


def test_fermer_plus_tot_previent_la_personne_sans_dire_le_motif(
    moteur, conseil, parti, courriels, caplog
):
    motif = "Demande de Zoé"
    vu = _vu(conseil.post(f"/admin/departs/{parti}/fermer", json={"motif": motif}), parti)
    assert (vu["etat"], vu["motif"]) == ("ferme", motif)
    ((code, _, contexte),) = courriels
    assert code == "compte_fermeture_depart" and contexte["fermee"]
    assert motif not in str(resoudre(contexte, "fr")) and motif not in caplog.text
    assert "compte_desactive" in caplog.text
    with Session(moteur) as s:
        assert not s.get(Utilisateur, parti).actif
    encore = conseil.post(f"/admin/departs/{parti}/fermer", json={"motif": motif})
    assert encore.status_code == 409


def test_un_compte_rouvert_se_decide_de_nouveau(moteur, conseil, parti):
    conseil.post(f"/admin/departs/{parti}/fermer", json={"motif": "Parti"})
    with Session(moteur) as s:
        s.get(Utilisateur, parti).actif = True
        s.commit()
    assert _vu(conseil.get("/admin/departs"), parti)["etat"] == "a_prevenir"
    vu = _vu(conseil.put(f"/admin/departs/{parti}/garde", json={"motif": "Revient"}), parti)
    assert vu["etat"] == "garde" and vu["ferme_le"] is None


def test_une_personne_rattachee_ne_se_ferme_pas_ici(moteur, conseil, parti):
    http, membre = client_http(moteur, RoleUtilisateur.admin)
    for client, cible in ((conseil, membre), (http, membre)):
        reponse = client.post(f"/admin/departs/{cible}/fermer", json={"motif": "Parti"})
        assert reponse.status_code == 409, reponse.text
    assert membre not in [d["compte_id"] for d in conseil.get("/admin/departs").json()]


def test_le_suivi_du_depart_part_avec_le_compte(moteur, conseil, parti):
    """« suivi de votre départ » est dit effacé (`CONSEQUENCES`) : dates et motif s'en vont."""
    conseil.put(f"/admin/departs/{parti}/garde", json={"motif": "Revient"})
    with Session(moteur) as s:
        (ligne,) = s.exec(select(DepartCompte)).all()
        assert ligne.utilisateur_id == parti and ligne.motif == "Revient"
        supprimer_compte(s, parti)
        s.commit()
    with Session(moteur) as s:
        assert not s.exec(select(DepartCompte)).all()
    assert parti not in [d["compte_id"] for d in conseil.get("/admin/departs").json()]


@pytest.mark.parametrize("motif", ["", "   ", None])
def test_une_decision_se_motive(moteur, conseil, parti, motif):
    corps = {} if motif is None else {"motif": motif}
    for geste, route in ((conseil.post, "fermer"), (conseil.put, "garde")):
        assert geste(f"/admin/departs/{parti}/{route}", json=corps).status_code == 422
    with Session(moteur) as s:
        assert not s.exec(select(DepartCompte)).all()


@pytest.mark.parametrize("role", [RoleUtilisateur.propriétaire, None])
def test_le_conseil_seul(moteur, parti, role):
    http, _ = client_http(moteur, role)
    attendu = 401 if role is None else 403
    corps = {"motif": "Parti"}
    assert http.get("/admin/departs").status_code == attendu
    assert http.put(f"/admin/departs/{parti}/garde", json=corps).status_code == attendu
    assert http.delete(f"/admin/departs/{parti}/garde").status_code == attendu
    assert http.post(f"/admin/departs/{parti}/fermer", json=corps).status_code == attendu


@pytest.mark.parametrize("role", [RoleUtilisateur.admin.value, ROLE_OPERATEUR])
def test_un_role_recu_depuis_l_annonce_arrete_la_fermeture(moteur, conseil, parti, role):
    """Le départ était annoncé, puis la personne reçoit le rôle : ni le conseil ni la nuit ne
    ferment son compte (`regles.rattaches`, relu à la fermeture)."""
    assert _passer(moteur)["prevenus"] == 1
    with Session(moteur) as s:
        s.get(Utilisateur, parti).roles_json = role
        ligne = s.exec(select(DepartCompte)).one()
        ligne.prevenu_le = ligne.prevenu_le - timedelta(days=60)
        s.commit()
    r = conseil.post(f"/admin/departs/{parti}/fermer", json={"motif": "Parti"})
    assert r.status_code == 409, r.text
    assert _passer(moteur)["fermes"] == 0
    with Session(moteur) as s:
        assert s.get(Utilisateur, parti).actif
