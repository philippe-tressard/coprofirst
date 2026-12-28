"""Ce qu'un compte dit de lui à la saisie : son statut, son prénom, son nom (#4235).

- Le statut d'un compte **technique** ne se demande ni ne se donne : seul le seed le pose.
  Les trois portes qui écrivent un statut le refusent ; un compte qui l'a déjà le garde.
- Un **prénom** ou un **nom** ne contient ni adresse ni lien. Un compte d'avant garde le sien quand il enregistre le reste de sa fiche.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, StatutUtilisateur, Utilisateur
from app.models.validations import DemandeModificationProfil
from app.schemas_communs import _FINS_DE_SITE, NOM_REFUSE, nom_de_personne
from tests.aides_base import compte, poser
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

TECHNIQUE = StatutUtilisateur.admin_technique.value
RESERVE = "Ce profil est réservé aux comptes créés avec l'installation."
#: Un prénom qui n'en est pas un.
LIEN = "www.exemple.test"
INSCRIPTION = {
    "nom": "Durand",
    "prenom": "Reine",
    "email": "reine.durand@exemple.test",
    "password": "Une-Phrase-Assez-Longue-42",
    "consentement_rgpd": True,
}


# ── Le statut réservé ─────────────────────────────────────────────────────────


def test_les_portes_d_un_statut_refusent_celui_d_un_compte_technique(moteur):
    public, _ = client_http(moteur, None)
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    resident, ident = client_http(moteur, RoleUtilisateur.propriétaire)
    for reponse in (
        public.post("/auth/register", json={**INSCRIPTION, "statut": TECHNIQUE}),
        admin.patch(f"/admin/utilisateurs/{ident}", json={"statut": TECHNIQUE}),
        resident.post("/auth/me/demande-modification", json={"statut_souhaite": TECHNIQUE}),
    ):
        assert (reponse.status_code, reponse.json()["detail"]) == (400, RESERVE)


def test_une_demande_deja_enregistree_ne_s_approuve_pas(moteur):
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    _, ident = client_http(moteur, RoleUtilisateur.propriétaire)
    (demande,) = poser(
        moteur, DemandeModificationProfil(utilisateur_id=ident, statut_souhaite=TECHNIQUE)
    )
    chemin = f"/admin/demandes-profil/{demande}/traiter"
    assert cs.post(chemin, json={"action": "approuver"}).status_code == 400
    assert cs.post(chemin, json={"action": "rejeter"}).status_code == 200


def test_un_compte_technique_garde_le_sien_et_peut_le_quitter(moteur):
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    _, ident = client_http(moteur, RoleUtilisateur.admin, statut=StatutUtilisateur.admin_technique)
    chemin = f"/admin/utilisateurs/{ident}"
    assert admin.patch(chemin, json={"statut": TECHNIQUE, "prenom": "Autre"}).status_code == 200
    assert admin.patch(chemin, json={"statut": "copropriétaire_résident"}).status_code == 200
    assert admin.patch(chemin, json={"statut": TECHNIQUE}).status_code == 400


# ── Le prénom et le nom ───────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "nom",
    [
        "Jean-Pierre",
        "J.-P.",
        "J. P.",
        "M. Durand",
        "Durand / Martin",
        "D'Artagnan",
        "Élise (née Durand)",
        "Nguyễn",
        "SCI 3.14",
        #  Collés après le point : une initiale ou une abréviation n'est pas un site.
        "M.DURAND",
        "J.P.MARTIN",
        "J.-P.MARTIN",
        "S.C.I.LES TILLEULS",
        "ST.MARTIN",
        "M.DE LA TOUR",
        "M.DURAND/MME.MARTIN",
        "",
        None,
    ],
)
def test_un_nom_ordinaire_passe(nom):
    assert nom_de_personne(nom) == nom


@pytest.mark.parametrize(
    "nom",
    [
        LIEN,
        "https://exemple.test/a",
        "exemple.test",
        "EXEMPLE.TEST",
        "www.x",
        "t.me/x",
        "m.exemple.test",
        "exemple.m.test",
        "ST.MARTIN.TEST",
        "a＠exemple.test",
        "exemple．test",
        "https://",
        "a@exemple.test",
        "Reine\nAutre ligne",
        "x" * 81,
    ],
)
def test_un_nom_qui_mene_quelque_part_est_refuse(nom):
    with pytest.raises(ValueError, match="adresse"):
        nom_de_personne(nom)


@pytest.mark.parametrize("fin", ["fr", *sorted(_FINS_DE_SITE)])
def test_un_site_est_refuse_quelle_que_soit_sa_fin(fin):
    """Derrière une initiale seule, il faut une fin connue, ou un chemin."""
    for lien in (f"site.{fin}", f"M. site.{fin}", f"x.{fin}/a", f"m.site.{fin}"):
        with pytest.raises(ValueError, match="adresse"):
            nom_de_personne(lien)
    if fin in _FINS_DE_SITE:
        with pytest.raises(ValueError, match="adresse"):
            nom_de_personne(f"x.{fin}")


@pytest.mark.parametrize("champ", ["nom", "prenom", "nom_aide", "prenom_aide"])
def test_l_inscription_le_refuse_et_dit_pourquoi(moteur, champ):
    http, _ = client_http(moteur, None)
    r = http.post("/auth/register", json={**INSCRIPTION, champ: LIEN})
    assert r.status_code == 422
    assert NOM_REFUSE in r.json()["detail"][0]["msg"]


def test_la_fiche_ne_juge_qu_un_nom_qui_change(moteur):
    with Session(moteur) as s:
        ancien = compte(s, prenom=LIEN, nom="DURAND").id
    http, moi = client_http(moteur, RoleUtilisateur.propriétaire)
    lui, ident = client_http(moteur, RoleUtilisateur.propriétaire)
    with Session(moteur) as s:
        s.get(Utilisateur, ident).prenom = LIEN
        s.commit()
    #  `MeUpdate` met le prénom en forme avant de comparer : le sien reste le sien.
    assert lui.patch("/auth/me", json={"prenom": LIEN, "fonction": "x"}).status_code == 200
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    chemin = f"/admin/utilisateurs/{ancien}"
    garde = {"prenom": LIEN, "nom": "Durand", "telephone": "0102030405"}
    assert admin.patch(chemin, json=garde).status_code == 200
    assert admin.patch(chemin, json={"prenom": f"{LIEN}/a"}).status_code == 422
    r = http.patch("/auth/me", json={"prenom": LIEN})
    assert (r.status_code, r.json()["detail"]) == (422, NOM_REFUSE)
    assert http.patch("/auth/me", json={"prenom": "Alix"}).status_code == 200
    with Session(moteur) as s:
        assert s.get(Utilisateur, moi).prenom == "Alix"
