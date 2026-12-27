"""La personne extérieure qui a en main un badge du lot (#3777, 20/12/2026).

> « Pour ajouter un badge/vigik il est possible de raccrocher un propriétaire, un
>   artisan, ajouter un aidant (infirmier, proche, caractérisant par sa fonction et son
>   nom, voire tél ou email en optionnel) »

Ce que le fichier tient, par de VRAIES requêtes :

1. le conseil enregistre un badge du lot remis à une personne extérieure, la liste la
   sert ; une saisie qui la donne AVEC un porteur ou un prestataire est refusée ;
2. le copropriétaire du lot la remet et la reprend depuis « Mes lots & accès » ; le
   conjoint aussi ; le locataire porteur est refusé (403), un voisin ne voit rien (404) ;
3. sans lot, perdu ou chez le locataire, le badge ne se remet pas ;
4. la fiche s'EFFACE quand le badge change de mains — porteur, prestataire, autre lot,
   suppression — et la remise au locataire d'un lot loué saute ce badge ;
5. rien de la personne ne part dans le journal du badge.

Personnes, codes et coordonnées fictifs.
"""

from __future__ import annotations

import logging

import pytest
from sqlmodel import Session, select

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.acces import PersonneExterieure, StatutAcces
from app.models.copropriete import Lot
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.prestataires import Prestataire
from app.utils.rattachement_locataire import lier_locataire
from tests.aides_badges import TYPES, _badge, _compte, _lier, _lot
from tests.aides_http import base_http, client_http

_LISTE = {"vigik": "vigiks", "telecommande": "telecommandes"}
_MES = {"vigik": "mes-vigiks", "telecommande": "mes-telecommandes"}

INFIRMIERE = {
    "fonction": "Infirmière",
    "nom": "Odile MERCIER",
    "telephone": "06 00 00 00 00",
    "courriel": "infirmiere@exemple.test",
}
#: Le prestataire d'un cas — le même que celui de `test_acces_prestataire`.
RAISON_SOCIALE = "Entretien Alpha"


def _chemin(type_acces, objet_id: int) -> str:
    return f"/acces/{type_acces.cle}/{objet_id}/personne-exterieure"


def _fiches(moteur) -> int:
    with Session(moteur) as s:
        return len(s.exec(select(PersonneExterieure)).all())


def _relu(moteur, type_acces, objet_id):
    with Session(moteur) as s:
        return s.get(type_acces.modele, objet_id)


# ── 1. Le conseil ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_conseil_enregistre_un_badge_remis_a_une_personne_exterieure(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            lot_id = _lot(s, type_acces).id
        cree = http.post(
            f"/acces/admin/{type_acces.cle}",
            json={"code": "PE-1", "lot_id": lot_id, "personne_exterieure": INFIRMIERE},
        )
        assert cree.status_code == 201, cree.text
        servi = cree.json()
        assert servi["personne_exterieure"]["nom"] == "Odile MERCIER"
        assert servi["personne_exterieure"]["courriel"] == "infirmiere@exemple.test"
        assert (servi["lot_id"], servi["porteur_id"], servi["peut_confier"]) == (
            lot_id,
            None,
            True,
        )
        liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
        ligne = next(a for a in liste if a["code"] == "PE-1")
        assert ligne["personne_exterieure"]["fonction"] == "Infirmière"

        #  Une main à la fois : avec un porteur, ou avec un prestataire, refusé.
        avec_porteur = http.post(
            f"/acces/admin/{type_acces.cle}",
            json={
                "code": "PE-2",
                "lot_id": lot_id,
                "porteur_id": ident,
                "personne_exterieure": INFIRMIERE,
            },
        )
        assert avec_porteur.status_code == 422
        assert _fiches(moteur) == 1


@pytest.mark.parametrize("type_acces", TYPES)
def test_les_champs_facultatifs_se_vident_et_les_obligatoires_se_refusent(type_acces):
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            badge = _badge(s, type_acces, code="PE-4", lot=_lot(s, type_acces)).id
        sans_contact = http.put(
            _chemin(type_acces, badge),
            json={"fonction": " Fils ", "nom": "Luc FAURE", "telephone": "", "courriel": ""},
        )
        assert sans_contact.status_code == 200, sans_contact.text
        assert sans_contact.json() == {
            "id": sans_contact.json()["id"],
            "fonction": "Fils",
            "nom": "Luc FAURE",
            "telephone": None,
            "courriel": None,
            "masquee": False,
        }
        for corps in (
            {"fonction": "", "nom": "Luc FAURE"},
            {"fonction": "Fils", "nom": "  "},
            {"fonction": "Fils", "nom": "Luc FAURE", "courriel": "pas une adresse"},
        ):
            assert http.put(_chemin(type_acces, badge), json=corps).status_code == 422


# ── 2. Le copropriétaire du lot ────────────────────────────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_coproprietaire_du_lot_la_remet_et_la_reprend(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.propriétaire)
        with Session(moteur) as s:
            lot = _lot(s, type_acces)
            moi = s.get(Utilisateur, ident)
            _lier(s, moi, lot)
            badge = _badge(s, type_acces, code="PE-5", lot=lot, detenteur=moi).id
        mes = http.get(f"/acces/{_MES[type_acces.cle]}").json()
        assert next(a for a in mes if a["id"] == badge)["peut_confier"] is True

        remis = http.put(_chemin(type_acces, badge), json=INFIRMIERE)
        assert remis.status_code == 200, remis.text
        relu = _relu(moteur, type_acces, badge)
        #  Il ne l'a plus en main : elle l'a.
        assert (relu.user_id, relu.personne_exterieure_id) == (None, remis.json()["id"])
        assert relu.modifie_par_id == ident
        mes = http.get(f"/acces/{_MES[type_acces.cle]}").json()
        assert next(a for a in mes if a["id"] == badge)["personne_exterieure"]["nom"] == (
            "Odile MERCIER"
        )

        #  Corriger la fiche ne la duplique pas.
        corrige = http.put(_chemin(type_acces, badge), json={**INFIRMIERE, "telephone": None})
        assert corrige.json()["id"] == remis.json()["id"]
        assert _fiches(moteur) == 1

        assert http.delete(_chemin(type_acces, badge)).status_code == 204
        assert _relu(moteur, type_acces, badge).personne_exterieure_id is None
        assert _fiches(moteur) == 0


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_locataire_est_refuse_et_le_voisin_ne_voit_rien(type_acces):
    with base_http() as moteur:
        locataire_http, locataire_id = client_http(moteur, RoleUtilisateur.résident)
        voisin_http, voisin_id = client_http(moteur, RoleUtilisateur.propriétaire)
        with Session(moteur) as s:
            lot = _lot(s, type_acces)
            locataire = s.get(Utilisateur, locataire_id)
            _lier(s, locataire, lot, type_lien="locataire")
            _lier(s, _compte(s, "DUPONT"), lot)
            chez_lui = _badge(
                s, type_acces, code="PE-6", lot=lot, detenteur=locataire, chez_locataire=True
            ).id
            _lier(s, s.get(Utilisateur, voisin_id), _lot(s, type_acces, "13"))
        mes = locataire_http.get(f"/acces/{_MES[type_acces.cle]}").json()
        assert next(a for a in mes if a["id"] == chez_lui)["peut_confier"] is False
        assert locataire_http.put(_chemin(type_acces, chez_lui), json=INFIRMIERE).status_code == (
            403
        )
        assert voisin_http.put(_chemin(type_acces, chez_lui), json=INFIRMIERE).status_code == (404)
        assert voisin_http.delete(_chemin(type_acces, chez_lui)).status_code == 404
        assert _fiches(moteur) == 0


# ── 3. Ce qui ne se remet pas ──────────────────────────────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_sans_lot_perdu_ou_chez_le_locataire_le_badge_ne_se_remet_pas(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            lot = _lot(s, type_acces)
            conseil = s.get(Utilisateur, ident)
            sans_lot = _badge(s, type_acces, code="PE-7", detenteur=conseil).id
            perdu = _badge(s, type_acces, code="PE-8", lot=lot, statut=StatutAcces.perdu).id
            chez_locataire = _badge(
                s, type_acces, code="PE-9", lot=lot, detenteur=conseil, chez_locataire=True
            ).id
        for badge in (sans_lot, perdu, chez_locataire):
            assert http.put(_chemin(type_acces, badge), json=INFIRMIERE).status_code == 422
        assert _fiches(moteur) == 0


# ── 4. Un badge qui change de mains efface la fiche ───────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_un_badge_qui_change_de_mains_efface_la_fiche(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            lot = _lot(s, type_acces)
            autre_lot_id = _lot(s, type_acces, "14").id
            fiche = Prestataire(nom=RAISON_SOCIALE, specialite="Nettoyage", actif=True)
            s.add(fiche)
            s.commit()
            fiche_id = fiche.id
            badges = [_badge(s, type_acces, code=f"PE-1{i}", lot=lot).id for i in range(4)]
        for badge_id in badges:
            assert http.put(_chemin(type_acces, badge_id), json=INFIRMIERE).status_code == 200
        assert _fiches(moteur) == 4

        patch = f"/acces/admin/{type_acces.cle}"
        assert http.patch(f"{patch}/{badges[0]}", json={"porteur_id": ident}).status_code == 200
        assert (
            http.patch(
                f"{patch}/{badges[1]}", json={"prestataire_id": fiche_id, "lot_id": 0}
            ).status_code
            == 200
        )
        assert http.patch(f"{patch}/{badges[2]}", json={"lot_id": autre_lot_id}).status_code == 200
        assert _fiches(moteur) == 1
        #  La correction du conseil la reprend d'un geste.
        reprise = http.patch(f"{patch}/{badges[3]}", json={"sans_personne_exterieure": True})
        assert reprise.status_code == 200 and reprise.json()["personne_exterieure"] is None
        assert _fiches(moteur) == 0

        #  Le parc sert le badge sans elle.
        liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
        assert all(a["personne_exterieure"] is None for a in liste if a["id"] in badges[:3])


@pytest.mark.parametrize("type_acces", TYPES)
def test_supprimer_le_badge_efface_la_fiche(type_acces):
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        with Session(moteur) as s:
            badge = _badge(s, type_acces, code="PE-20", lot=_lot(s, type_acces)).id
        remis = http.put(_chemin(type_acces, badge), json=INFIRMIERE)
        assert remis.status_code == 200, remis.text
        assert http.delete(f"/acces/admin/{type_acces.cle}/{badge}").status_code == 204
        assert _fiches(moteur) == 0


@pytest.mark.parametrize("type_acces", TYPES)
def test_la_location_du_lot_ne_donne_pas_au_locataire_le_badge_de_l_infirmiere(type_acces):
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            lot = _lot(s, type_acces)
            lot_id = lot.id
            dans_le_lot = _badge(s, type_acces, code="PE-21", lot=lot).id
            chez_elle = _badge(s, type_acces, code="PE-22", lot=lot).id
        assert http.put(_chemin(type_acces, chez_elle), json=INFIRMIERE).status_code == 200
        with Session(moteur) as s:
            locataire = _compte(s, "ROUSSEL")
            lier_locataire(s, locataire.id, [s.get(Lot, lot_id)])
            s.commit()
        assert _relu(moteur, type_acces, dans_le_lot).chez_locataire is True
        relu = _relu(moteur, type_acces, chez_elle)
        assert (relu.chez_locataire, relu.user_id) == (False, None)
        assert relu.personne_exterieure_id is not None
        assert _fiches(moteur) == 1


@pytest.mark.parametrize("type_acces", TYPES)
def test_la_fiche_ne_se_lit_que_du_conseil_et_des_porteurs_du_lot(type_acces):
    """Le locataire du lot et un voisin lisent leurs badges : ni celui-là, ni la fiche."""
    with base_http() as moteur:
        cs_http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        porteur_http, porteur_id = client_http(moteur, RoleUtilisateur.propriétaire)
        locataire_http, locataire_id = client_http(moteur, RoleUtilisateur.résident)
        voisin_http, voisin_id = client_http(moteur, RoleUtilisateur.propriétaire)
        with Session(moteur) as s:
            lot = _lot(s, type_acces)
            _lier(s, s.get(Utilisateur, porteur_id), lot)
            _lier(s, s.get(Utilisateur, locataire_id), lot, type_lien="locataire")
            _lier(s, s.get(Utilisateur, voisin_id), _lot(s, type_acces, "13"))
            badge = _badge(s, type_acces, code="PE-25", lot=lot).id
        assert cs_http.put(_chemin(type_acces, badge), json=INFIRMIERE).status_code == 200
        mes = porteur_http.get(f"/acces/{_MES[type_acces.cle]}").json()
        assert next(a for a in mes if a["id"] == badge)["personne_exterieure"]["nom"] == (
            "Odile MERCIER"
        )
        for http in (locataire_http, voisin_http):
            lu = http.get(f"/acces/{_MES[type_acces.cle]}")
            assert lu.status_code == 200
            assert all(a["id"] != badge for a in lu.json())
            assert "MERCIER" not in lu.text


# ── 5. Rien de la personne dans le journal ────────────────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_rien_de_la_personne_ne_part_au_journal(type_acces, caplog):
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            lot_id = _lot(s, type_acces).id
        with caplog.at_level(logging.DEBUG):
            cree = http.post(
                f"/acces/admin/{type_acces.cle}",
                json={"code": "PE-30", "lot_id": lot_id, "personne_exterieure": INFIRMIERE},
            )
            http.put(_chemin(type_acces, cree.json()["id"]), json=INFIRMIERE)
            http.delete(_chemin(type_acces, cree.json()["id"]))
        assert cree.status_code == 201
        journal = caplog.text
        for valeur in INFIRMIERE.values():
            assert valeur not in journal
