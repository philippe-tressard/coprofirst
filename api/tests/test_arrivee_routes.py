"""Les routes de l'arrivée déclarée (#4130) : l'inscription, qui lit quoi, la société proposée."""

from __future__ import annotations

import pytest
from fastapi import BackgroundTasks
from sqlmodel import Session, select

from app.models.core import (
    LotImport,
    Notification,
    RoleUtilisateur,
    StatutLotImport,
    StatutUtilisateur,
    TypeLien,
    UserLot,
    Utilisateur,
)
from app.utils.auto_match_service import auto_match_pour_utilisateur
from app.utils.etages import ETAGE_HORS_BORNES, ETAGE_MAX, ETAGE_MIN
from tests.aides_base import compte
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`

REPONSES = {
    "achat": True,
    "date_arrivee": "2026-12-01",
    "ancien_coproprietaire": "Ancien Luc",
    "achat_a_plusieurs": True,
    "biens": [{"nature": "logement", "numero": "12"}],
    "emmenage": True,
    "nom_interphone": "Durand Martin",
    "societe": "SCI Martin",
}
OBLIGATOIRE = {
    StatutUtilisateur.copropriétaire_résident: {},
    StatutUtilisateur.copropriétaire_bailleur: {},
    StatutUtilisateur.locataire: {"nom_proprietaire": "Ancien"},
    StatutUtilisateur.syndic: {"societe": "Cabinet", "fonction": "Gestionnaire"},
    StatutUtilisateur.mandataire: {
        "societe": "Cabinet",
        "fonction": "Gestionnaire",
        "nom_aide": "Ancien",
        "prenom_aide": "Luc",
    },
    StatutUtilisateur.aidant: {"nom_aide": "Ancien", "prenom_aide": "Luc"},
}


@pytest.fixture(autouse=True)
def _sans_envoi(monkeypatch):
    monkeypatch.setattr(BackgroundTasks, "add_task", lambda *_a, **_k: None)


def _inscrire(moteur, statut, **champs):
    http, _ = client_http(moteur, None)
    return http.post(
        "/auth/register",
        json={
            "nom": "Durand",
            "prenom": "Zoé",
            "email": "inscription@exemple.test",
            "password": "Phrase-De-Passe-Solide-2026!",
            "statut": statut.value,
            "consentement_rgpd": True,
            **OBLIGATOIRE[statut],
            **champs,
        },
    )


def _inscrits(moteur) -> list[Utilisateur]:
    with Session(moteur) as session:
        return list(
            session.exec(select(Utilisateur).where(Utilisateur.email == "inscription@exemple.test"))
        )


@pytest.mark.parametrize("etage", [ETAGE_MIN - 1, ETAGE_MAX + 1])
def test_un_etage_hors_bornes_n_inscrit_personne(moteur, etage):
    """Un champ borné par l'écran se poste directement (#4221) : la règle du profil vaut ici."""
    reponse = _inscrire(moteur, StatutUtilisateur.copropriétaire_résident, etage=etage)
    assert (reponse.status_code, reponse.json()["detail"]) == (400, ETAGE_HORS_BORNES)
    assert _inscrits(moteur) == []


@pytest.mark.parametrize("champs", [{}, {"etage": None}, {"etage": 0}, {"etage": ETAGE_MIN}])
def test_un_etage_admis_ou_tu_s_inscrit(moteur, champs):
    reponse = _inscrire(moteur, StatutUtilisateur.copropriétaire_résident, **champs)
    assert reponse.status_code == 201
    assert [u.etage for u in _inscrits(moteur)] == [champs.get("etage")]


#: Ce que l'écran envoie d'un bloc ouvert et laissé vide : chaque question, sans réponse.
SANS_REPONSE = {**dict.fromkeys(REPONSES.keys() - {"societe", "biens"}), "biens": []}


@pytest.mark.parametrize("suite", [{}, {"arrivee": SANS_REPONSE}])
@pytest.mark.parametrize("statut", OBLIGATOIRE)
def test_le_compte_se_cree_avec_le_seul_obligatoire(moteur, statut, suite):
    reponse = _inscrire(moteur, statut, **suite)
    assert reponse.status_code == 201, reponse.text
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    lue = conseil.get(f"/admin/utilisateurs/{reponse.json()['id']}/arrivee").json()
    assert lue["renseignee"] is False and lue["biens"] == []


def test_les_reponses_se_lisent_du_conseil_jamais_de_la_reponse_publique(moteur):
    inscrit = _inscrire(moteur, StatutUtilisateur.copropriétaire_résident, arrivee=REPONSES)
    assert inscrit.status_code == 201, inscrit.text
    assert "Ancien Luc" not in inscrit.text and "arrivee" not in inscrit.json()
    adresse = f"/admin/utilisateurs/{inscrit.json()['id']}/arrivee"
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    lue = conseil.get(adresse).json()
    for champ in REPONSES.keys() - {"biens"}:
        assert lue[champ] == REPONSES[champ], champ
    assert lue["biens"][0]["numero"] == "12"
    resident, _ = client_http(moteur, RoleUtilisateur.résident)
    for geste in (resident.get(adresse), resident.put(adresse, json={})):
        assert geste.status_code == 403


def test_une_date_absurde_se_refuse_avant_de_creer_le_compte(moteur):
    refus = _inscrire(
        moteur,
        StatutUtilisateur.locataire,
        arrivee={"emmenage": True, "date_arrivee": "0202-12-01"},
    )
    assert refus.status_code == 422 and "vérifiez l'année" in refus.json()["detail"]
    with Session(moteur) as s:
        assert s.exec(select(Utilisateur)).all() == []


def test_repondre_plus_tard_previent_le_conseil_une_fois_sans_rien_recopier(moteur):
    with Session(moteur) as s:
        from app.models.core import MembreCS

        membre = compte(s, nom="Dupont", roles_json="conseil_syndical").id
        s.add(MembreCS(genre="Mme", user_id=membre, nom="Dupont", prenom="Luc"))
        s.commit()
    http, _ = client_http(
        moteur, RoleUtilisateur.résident, statut=StatutUtilisateur.copropriétaire_résident
    )
    assert http.get("/auth/mon-arrivee").json()["renseignee"] is False
    for _i in range(2):
        assert http.put("/auth/mon-arrivee", json=REPONSES).status_code == 200
    assert http.get("/auth/mon-arrivee").json()["ancien_coproprietaire"] == "Ancien Luc"
    with Session(moteur) as s:
        (avis,) = s.exec(select(Notification)).all()
        assert avis.destinataire_id == membre
        assert not any(mot in avis.titre + avis.corps for mot in ("Ancien Luc", "Martin", "12"))


def test_un_compte_ferme_ne_recoit_plus_de_reponse(moteur):
    from app.utils.comptes import REFUS, marquer_decide

    with Session(moteur) as s:
        ferme = compte(
            s, nom="Durand", statut=StatutUtilisateur.copropriétaire_résident, actif=False
        )
        marquer_decide(ferme, REFUS)
        s.add(ferme)
        s.commit()
        identifiant = ferme.id
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    adresse = f"/admin/utilisateurs/{identifiant}/arrivee"
    assert conseil.put(adresse, json=REPONSES).status_code == 409
    assert conseil.get(adresse).json()["renseignee"] is False


def test_le_conseil_ne_ranime_pas_une_reponse_effacee_ou_corrigee(moteur):
    """Son écran est resté ouvert : la personne a changé ses réponses depuis."""
    http, moi = client_http(
        moteur, RoleUtilisateur.résident, statut=StatutUtilisateur.copropriétaire_résident
    )
    http.put("/auth/mon-arrivee", json=REPONSES)
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    adresse = f"/admin/utilisateurs/{moi}/arrivee"
    lue = conseil.get(adresse).json()["version"]
    for corrigee in ({**REPONSES, "ancien_coproprietaire": None}, {}):
        http.put("/auth/mon-arrivee", json=corrigee)
        assert conseil.put(adresse, json={**REPONSES, "version": lue}).status_code == 409
        assert http.get("/auth/mon-arrivee").json()["ancien_coproprietaire"] is None
    #  Rien n'était dit : il répond à sa place, puis complète ce qu'il vient de lire.
    lue = conseil.put(adresse, json=REPONSES).json()["version"]
    assert conseil.put(adresse, json={**REPONSES, "version": lue}).status_code == 200


# ── La société déclarée ───────────────────────────────────────────────────────


@pytest.fixture()
def ligne(moteur) -> int:
    with Session(moteur) as s:
        imports = [
            LotImport(numero=numero, type_raw="Parking", nom_coproprietaire=nom)
            for numero, nom in (("50", "SCI MARTIN"), ("51", "SCI MARTINET"))
        ]
        s.add_all(imports)
        s.commit()
        return imports[0].id


def _gerant(moteur, **champs) -> int:
    with Session(moteur) as s:
        bailleur = StatutUtilisateur.copropriétaire_bailleur
        return compte(s, nom="Durand", statut=bailleur, societe="Sci Martin", **champs).id


def _liens(moteur) -> list[tuple]:
    with Session(moteur) as s:
        return [(ul.user_id, ul.type_lien) for ul in s.exec(select(UserLot))]


def test_la_societe_est_proposee_puis_confirmee(moteur, ligne):
    gerant = _gerant(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    (proposee,) = http.get(f"/admin/utilisateurs/{gerant}/arrivee").json()["lignes_de_la_societe"]
    assert (proposee["import_id"], proposee["nom_du_fichier"]) == (ligne, "SCI MARTIN")
    #  L'appariement automatique, lui, ne la suit pas.
    with Session(moteur) as s:
        auto_match_pour_utilisateur(s.get(Utilisateur, gerant), s)
        s.commit()
    assert _liens(moteur) == []

    adresse = f"/admin/utilisateurs/{gerant}/societe/confirmer"
    assert http.post(adresse, json={"import_ids": [ligne + 1]}).status_code == 409
    rendue = http.post(adresse, json={"import_ids": [ligne]})
    assert rendue.status_code == 200 and rendue.json()["lignes_de_la_societe"] == []
    assert _liens(moteur) == [(gerant, TypeLien.bailleur)]
    with Session(moteur) as s:
        assert s.get(LotImport, ligne).statut == StatutLotImport.resolu


def test_l_administration_ne_vide_pas_non_plus_la_societe_d_un_lot(moteur, ligne):
    gerant = _gerant(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    http.post(f"/admin/utilisateurs/{gerant}/societe/confirmer", json={"import_ids": [ligne]})
    adresse = f"/admin/utilisateurs/{gerant}"
    assert http.patch(adresse, json={"societe": ""}).status_code == 409
    assert http.patch(adresse, json={"societe": "SCI Martin"}).json()["societe"] == "SCI Martin"


def test_un_compte_en_attente_ne_recoit_pas_de_lot(moteur, ligne):
    gerant = _gerant(moteur, actif=False)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    adresse = f"/admin/utilisateurs/{gerant}/societe/confirmer"
    assert http.post(adresse, json={"import_ids": [ligne]}).status_code == 409
    assert _liens(moteur) == []


def test_changer_de_societe_au_profil_ne_rattache_rien(moteur, ligne):
    http, _ = client_http(
        moteur, RoleUtilisateur.résident, statut=StatutUtilisateur.copropriétaire_résident
    )
    assert http.patch("/auth/me", json={"societe": "SCI Martin"}).status_code == 200
    assert _liens(moteur) == []
