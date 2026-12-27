"""La personne qu'un aidant dit aider, à la validation de son compte par le conseil.

- Un seul compte ouvert porte ce nom : l'aidant en reçoit les lots et une délégation active, et la
  personne aidée l'apprend par la cloche et par un courriel, d'où elle peut y mettre fin.
- Plusieurs le portent, ou aucun : rien n'est posé, et l'annonce dit lequel des deux.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import RoleUtilisateur, StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.notifications import Notification
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import lot_neuf, rattacher_au_lot


@pytest.fixture()
def courriels(monkeypatch):
    partis = []

    async def envoi(*, code, to, context, **_):
        partis.append((code, to, context))

    monkeypatch.setattr("app.utils.email.send_email", envoi)
    return partis


@pytest.fixture()
def cs(moteur):
    return client_http(moteur, RoleUtilisateur.conseil_syndical)[0]


def _aidee(moteur, prefixe="aidee", **champs) -> tuple[int, str]:
    with Session(moteur) as s:
        u = compte(s, prefixe=prefixe, **{"nom": "Durand", "prenom": "Hélène"} | champs)
        return u.id, u.email


def _aidant(moteur, statut=StatutUtilisateur.aidant, **champs) -> int:
    with Session(moteur) as s:
        dits = {"nom": "Perrin", "prenom": "Jean", "nom_aide": "DURAND", "prenom_aide": "Helene"}
        return compte(s, prefixe="aidant", statut=statut, actif=False, **dits | champs).id


def _valider(cs, ident: int) -> dict:
    r = cs.post(f"/admin/comptes/{ident}/traiter", json={"action": "valider"})
    assert r.status_code == 200, r.text
    return r.json()


def _delegations(moteur) -> list[tuple]:
    with Session(moteur) as s:
        return [(d.mandant_id, d.aidant_id, d.statut) for d in s.exec(select(Delegation)).all()]


@pytest.mark.parametrize("statut", [StatutUtilisateur.aidant, StatutUtilisateur.mandataire])
def test_la_personne_aidee_est_prevenue_et_peut_y_mettre_fin(
    moteur, cs, courriels, statut, monkeypatch
):
    aidee_http, aidee = client_http(moteur, RoleUtilisateur.propriétaire)
    with Session(moteur) as s:
        personne = s.get(Utilisateur, aidee)
        personne.nom, personne.prenom, adresse = "Durand", "Hélène", personne.email
        rattacher_au_lot(s, personne, lot_neuf(s, "12"), TypeLien.propriétaire)
    aidant = _aidant(moteur, statut)

    rendu = _valider(cs, aidant)

    assert _delegations(moteur) == [(aidee, aidant, StatutDelegation.active)]
    assert "délégation créée" in rendu["annonce"]["texte"]
    with Session(moteur) as s:
        assert len(s.exec(select(UserLot).where(UserLot.user_id == aidant)).all()) == 1
        (cloche,) = s.exec(select(Notification).where(Notification.destinataire_id == aidee)).all()
        assert cloche.titre == "Une personne peut lire le site à votre place"
        assert cloche.lien == "/delegations" and "Jean PERRIN" in cloche.corps
    ((_, a, contexte),) = [c for c in courriels if c[0] == "delegation_ouverte_avis"]
    assert a == adresse and contexte["aidant"] == {"affiche": "Jean PERRIN"}

    #  Ce que le courriel promet : elle la voit, et elle y met fin.
    (servie,) = aidee_http.get("/delegations").json()
    assert servie["peut_revoquer"] is True
    assert aidee_http.post(f"/delegations/{servie['id']}/revoquer").status_code == 200
    assert _delegations(moteur) == [(aidee, aidant, StatutDelegation.revoquee)]


def test_deux_personnes_du_meme_nom_aucune_n_est_choisie(moteur, cs, courriels):
    for prefixe in ("une", "deux"):
        ident, _ = _aidee(moteur, prefixe)
        with Session(moteur) as s:
            rattacher_au_lot(s, s.get(Utilisateur, ident), lot_neuf(s, prefixe), TypeLien.bailleur)
    aidant = _aidant(moteur)
    annonce = _valider(cs, aidant)["annonce"]
    assert annonce["ton"] == "warning" and "Plusieurs comptes" in annonce["texte"]
    assert _delegations(moteur) == []
    with Session(moteur) as s:
        assert s.exec(select(UserLot).where(UserLot.user_id == aidant)).all() == []
    assert [c for c in courriels if c[0] == "delegation_ouverte_avis"] == []


@pytest.mark.parametrize(
    "champs",
    [{"actif": False}, {"prenom": "Paul"}, {"statut": StatutUtilisateur.admin_technique}],
    ids=["compte fermé", "autre prénom", "compte technique"],
)
def test_un_compte_ferme_ou_d_un_autre_nom_n_est_pas_retenu(moteur, cs, courriels, champs):
    _aidee(moteur, **champs)
    annonce = _valider(cs, _aidant(moteur))["annonce"]
    assert annonce["ton"] == "warning" and "non trouvé(e)" in annonce["texte"]
    assert _delegations(moteur) == []


def test_l_aidant_ne_s_aide_pas_lui_meme(moteur, cs, courriels):
    _valider(cs, _aidant(moteur, nom="Durand", prenom="Hélène"))
    assert _delegations(moteur) == []
