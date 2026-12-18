"""La date de dernière modification d'un badge (demande du 17/12/2026).

La vue « Badges & TC » du conseil montre, après le statut, quand l'objet a été modifié en
dernier. Ce que le fichier tient, par de VRAIES requêtes :

1. un badge jamais touché n'a pas de date — ni à la création, ni dans la liste ;
2. la correction du conseil la pose, et la liste la sert ;
3. un enregistrement qui ne change rien ne la pose pas ;
4. les trois gestes de « Mes lots & accès » la posent : la perte signalée, la remise au
   locataire, la récupération par le bailleur ;
5. la fin d'un bail ne la pose pas : seuls les gestes d'une personne sur le badge comptent ;
6. chaque geste retient aussi QUI l'a fait (18/12/2026), que la liste du conseil nomme
   (`modifie_par_nom`, l'infobulle de la date).
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, Utilisateur
from app.utils.noms import nom_affiche
from app.utils.types_acces import TYPES_ACCES, VIGIK
from tests.aides_badges import TYPES, _badge, _bail, _compte, _lier, _lot
from tests.aides_http import base_http, client_http


def _date(moteur, type_acces, objet_id):
    with Session(moteur) as s:
        return s.get(type_acces.modele, objet_id).modifie_le


def _auteur(moteur, type_acces, objet_id):
    with Session(moteur) as s:
        return s.get(type_acces.modele, objet_id).modifie_par_id


#: La route de la liste du conseil, par type — et le segment du geste « perdu » du porteur.
_LISTE = {"vigik": "vigiks", "telecommande": "telecommandes"}


def _servi(http, type_acces, objet_id):
    liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
    return next(a for a in liste if a["id"] == objet_id)["modifie_le"]


@pytest.mark.parametrize("type_acces", TYPES)
def test_la_correction_du_conseil_pose_la_date_et_la_liste_la_sert(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        corps = {"code": "M-1", "porteur_id": ident}
        cree = http.post(f"/acces/admin/{type_acces.cle}", json=corps).json()
        assert cree["modifie_le"] is None
        assert _servi(http, type_acces, cree["id"]) is None

        #  Rien de changé : la date ne bouge pas.
        http.patch(f"/acces/admin/{type_acces.cle}/{cree['id']}", json={"code": "M-1"})
        assert _date(moteur, type_acces, cree["id"]) is None

        reponse = http.patch(
            f"/acces/admin/{type_acces.cle}/{cree['id']}", json={"statut": "suspendu"}
        )
        assert reponse.status_code == 200
        assert reponse.json()["modifie_le"] is not None
        assert _servi(http, type_acces, cree["id"]) == reponse.json()["modifie_le"]
        #  …et qui l'a faite : le conseiller, nommé dans la liste.
        assert _auteur(moteur, type_acces, cree["id"]) == ident
        with Session(moteur) as s:
            u = s.get(Utilisateur, ident)
            attendu = nom_affiche(u.prenom, u.nom)
        liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
        assert next(a for a in liste if a["id"] == cree["id"])["modifie_par_nom"] == attendu
        assert reponse.json()["modifie_par_nom"] == attendu


@pytest.mark.parametrize("type_acces", TYPES)
def test_la_perte_signalee_par_le_porteur_pose_la_date(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            badge = _badge(s, type_acces, code="P-1", detenteur=s.get(Utilisateur, ident))
        assert (
            http.patch(f"/acces/{_LISTE[type_acces.cle]}/{badge.id}/perdu", json={}).status_code
            == 200
        )
        assert _date(moteur, type_acces, badge.id) is not None
        assert _auteur(moteur, type_acces, badge.id) == ident  # le porteur lui-même


def test_remise_et_recuperation_posent_la_date_la_fin_du_bail_non():
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.propriétaire)
        with Session(moteur) as s:
            bailleur = s.get(Utilisateur, ident)
            locataire = _compte(s, "Locataire")
            lot = _lot(s, VIGIK)
            _lier(s, bailleur, lot)
            bail = _bail(s, lot, bailleur, locataire)
            badge = _badge(s, VIGIK, code="B-1", lot=lot, detenteur=bailleur)
            bail_id, badge_id = bail.id, badge.id

        remis = http.post(
            f"/bailleur/baux/{bail_id}/transferer-acces", json={"vigik_ids": [badge_id]}
        )
        assert remis.status_code == 200, remis.text
        apres_remise = _date(moteur, VIGIK, badge_id)
        assert apres_remise is not None
        assert _auteur(moteur, VIGIK, badge_id) == ident

        with Session(moteur) as s:
            objet = s.get(VIGIK.modele, badge_id)
            objet.modifie_le = objet.modifie_par_id = None
            s.commit()
        repris = http.post(f"/bailleur/baux/{bail_id}/recuperer-acces", json={})
        assert repris.status_code == 200, repris.text
        assert _date(moteur, VIGIK, badge_id) is not None
        assert _auteur(moteur, VIGIK, badge_id) == ident

        #  Remis de nouveau, la date effacée : la fin du bail rend le badge sans la poser.
        http.post(f"/bailleur/baux/{bail_id}/transferer-acces", json={"vigik_ids": [badge_id]})
        with Session(moteur) as s:
            objet = s.get(VIGIK.modele, badge_id)
            objet.modifie_le = objet.modifie_par_id = None
            s.commit()
        fin = http.post(f"/bailleur/baux/{bail_id}/terminer", json={})
        assert fin.status_code == 200, fin.text
        with Session(moteur) as s:
            objet = s.get(VIGIK.modele, badge_id)
            assert objet.chez_locataire is False  # le badge est bien revenu…
            assert objet.modifie_le is None  # …sans que la date bouge
            assert objet.modifie_par_id is None  # …ni l'auteur


def test_les_deux_types_sont_couverts():
    """Un troisième type d'accès entrerait dans les gestes par `TYPES_ACCES` : il doit
    entrer ici aussi, sans quoi sa date ne serait éprouvée par personne."""
    assert {p.values[0].cle for p in TYPES} == set(TYPES_ACCES) == set(_LISTE)
