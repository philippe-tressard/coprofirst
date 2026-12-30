"""Une fiche du conseil ou du syndic désigne le compte de ce nom ET de ce prénom (#4368).

Le nom de famille suffisait : dans une famille, la fiche de l'un prenait le compte de l'autre —
sa photo, et les envois faits au membre du conseil.
"""

import pytest
from sqlmodel import Session

from app.models.core import GenreCivilite, MembreCS, MembreSyndic, RoleUtilisateur
from app.utils.liaison_annuaire import compte_de_la_fiche, lier_a_l_annuaire
from tests.aides_base import compte
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`

FICHES = {"cs": MembreCS, "syndic": MembreSyndic}


def _fiche(session, modele, prenom, nom="Durand", **champs):
    fiche = modele(genre=GenreCivilite.mme, prenom=prenom, nom=nom, **champs)
    session.add(fiche)
    session.commit()
    return fiche


@pytest.mark.parametrize("cote", FICHES)
def test_le_compte_qui_s_ouvre_prend_sa_fiche_et_pas_celle_d_un_parent(session, cote):
    sienne, parente = (_fiche(session, FICHES[cote], p) for p in ("Alice", "Reine"))
    alice = compte(session, nom="DURAND", prenom="alice")
    assert lier_a_l_annuaire(alice, session) == {"cs": 0, "syndic": 0} | {cote: 1}
    assert (sienne.user_id, parente.user_id) == (alice.id, None)


def test_deux_comptes_du_meme_nom_et_prenom_n_en_designent_aucun(session):
    fiche = _fiche(session, MembreCS, "Paul")
    pere, fils = (compte(session, nom="Durand", prenom="Paul") for _ in range(2))
    assert compte_de_la_fiche(session, "Durand", "Paul") is None
    assert lier_a_l_annuaire(pere, session) == lier_a_l_annuaire(fils, session)
    assert fiche.user_id is None
    #  L'un des deux part : l'autre est désigné.
    pere.actif = False
    session.add(pere)
    session.commit()
    assert compte_de_la_fiche(session, "Durand", "Paul").id == fils.id


def test_un_lien_deja_pose_ne_bouge_pas(session):
    """Le conseil l'a voulu ainsi : seul « Délier » l'ôte."""
    autre = compte(session, nom="Martin", prenom="Luc")
    fiche = _fiche(session, MembreCS, "Alice", user_id=autre.id)
    lier_a_l_annuaire(compte(session, nom="Durand", prenom="Alice"), session)
    assert fiche.user_id == autre.id


@pytest.mark.parametrize("prenom", [None, "", " "])
def test_sans_prenom_personne_n_est_designe(session, prenom):
    compte(session, nom="Durand", prenom="Alice")
    assert compte_de_la_fiche(session, "Durand", prenom) is None


def test_un_prenom_corrige_cherche_l_inscrit_sans_toucher_au_logement(moteur):
    """La fiche ne portait pas le bon prénom : le corriger la relie, et l'étage saisi à la main
    reste. Un prénom qui ne désigne plus personne ne défait pas un lien enregistré."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        ident = _fiche(s, MembreCS, "Reine", etage=5).id
        alice_id = compte(s, nom="Durand", prenom="Alice").id

    def enregistrer(**champs) -> dict:
        membre = {"id": ident, "genre": "Mme", "nom": "Durand", "etage": 5} | champs
        r = http.put("/admin/annuaire/cs", json={"membres": [membre]})
        assert r.status_code == 200, r.text
        return r.json()["membres"][0]

    assert enregistrer(prenom="Reine")["user_id"] is None
    corrige = enregistrer(prenom="Alice")
    assert (corrige["user_id"], corrige["etage"], corrige["batiment_id"]) == (alice_id, 5, None)
    assert enregistrer(prenom="Alix", user_id=alice_id)["user_id"] == alice_id


def test_valider_un_compte_relie_sa_fiche(moteur):
    """Par la route : le compte s'ouvre et se relie dans la même transaction. La règle demande
    un compte OUVERT — jugé trop tôt, plus aucune fiche ne se relierait, sans un mot."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        ident = _fiche(s, MembreCS, "Alice").id
        alice_id = compte(s, nom="Durand", prenom="Alice", actif=False).id
    r = http.post(f"/admin/comptes/{alice_id}/traiter", json={"action": "valider"})
    assert r.status_code == 200, r.text
    assert r.json()["auto_match"]["annuaire_cs"] == 1
    with Session(moteur) as s:
        assert s.get(MembreCS, ident).user_id == alice_id
