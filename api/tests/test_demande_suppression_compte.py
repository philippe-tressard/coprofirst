"""Supprimer SON compte (#2699).

L'App Store exige qu'une app qui ouvre des comptes permette d'en lancer la
suppression (règle 5.1.1 v). Depuis le 28/12/2026, l'effacement est immédiat :
mot de passe exigé, purge de l'administration, démonstration jamais effacée.

La file de l'administration reste pour les demandes déposées avant : elles sont
posées ici en base, l'API n'en crée plus.
"""

from __future__ import annotations

import logging

import pytest
from sqlmodel import Session, select

from app.auth import oidc
from app.auth.jwt import creer_jeton_acces, hash_password
from app.config import get_settings
from app.models.core import ConfigSite, Notification, RoleUtilisateur, Utilisateur
from app.models.identites import IdentiteExterne
from app.models.validations import DemandeSuppressionCompte
from app.utils.demande_suppression import CONSEQUENCES, RETRAIT_CHEZ_LE_FOURNISSEUR
from app.utils.delais_rgpd import DELAI_TRAITEMENT_DEMANDE_JOURS
from tests.aides_http import base_http, client_http

SECRET = "un-secret-de-test-assez-long"
ROUTE = "/auth/demande-suppression"


@pytest.fixture(name="moteur")
def moteur_fixture(monkeypatch):
    monkeypatch.setattr(get_settings(), "mode_demo", "")
    with base_http() as moteur:
        yield moteur


def _resident(moteur):
    """Un résident connecté dont le mot de passe est `SECRET`."""
    empreinte = hash_password(SECRET)
    http, ident = client_http(moteur, RoleUtilisateur.résident, hashed_password=empreinte)
    http.cookies.set("access_token", creer_jeton_acces(ident, empreinte))
    return http, ident


def _demander(http, **corps):
    return http.post(ROUTE, json={"mot_de_passe": SECRET, **corps})


def test_sans_demande_l_etat_ne_dit_aucun_delai(moteur):
    http, _ = _resident(moteur)
    etat = http.get(ROUTE)
    assert etat.status_code == 200, etat.text
    corps = etat.json()
    assert corps["demande"] is None
    #  La clé reste, à `null` : absente, le client Android y remettrait son défaut de 30.
    assert "delai_annonce_jours" in corps and corps["delai_annonce_jours"] is None
    assert "sans retour arrière" in corps["consequences"][0]
    assert corps["consequences"] and all(isinstance(c, str) for c in corps["consequences"])


def test_un_compte_lie_lit_ou_retirer_l_autorisation_chez_le_fournisseur(moteur):
    """Le serveur ne garde aucun jeton de Google ni d'Apple : il ne peut rien y révoquer, et
    Apple demande alors de diriger la personne vers le retrait manuel (TN3194, #3905)."""
    assert set(RETRAIT_CHEZ_LE_FOURNISSEUR) == oidc.CODES
    http, ident = _resident(moteur)
    assert http.get(ROUTE).json()["consequences"] == list(CONSEQUENCES)
    with Session(moteur) as s:
        s.add(IdentiteExterne(utilisateur_id=ident, fournisseur="apple", sujet="sujet-essai"))
        s.commit()
    attendu = [*CONSEQUENCES, RETRAIT_CHEZ_LE_FOURNISSEUR["apple"]]
    assert http.get(ROUTE).json()["consequences"] == attendu


def _demande_d_avant(moteur, ident: int, motif: str | None = None) -> int:
    with Session(moteur) as s:
        demande = DemandeSuppressionCompte(utilisateur_id=ident, motif=motif)
        s.add(demande)
        s.commit()
        return demande.id


def _existe(moteur, ident: int) -> bool:
    with Session(moteur) as s:
        return s.get(Utilisateur, ident) is not None


def test_la_demande_efface_le_compte_aussitot(moteur, caplog):
    http, ident = _resident(moteur)
    with caplog.at_level(logging.INFO, logger="securite"):
        reponse = _demander(http, motif="Je déménage")
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["statut"] == "traitee"
    assert reponse.json()["compte_efface"] is True
    assert "access_token" in reponse.headers.get("set-cookie", "")
    assert not _existe(moteur, ident)
    with Session(moteur) as s:
        assert not s.exec(select(DemandeSuppressionCompte)).all()
    for ligne in ("suppression_demandee", "suppression_traitee", "compte_supprime"):
        assert ligne in caplog.text
    assert "@" not in caplog.text


def test_la_raison_parvient_au_gestionnaire_sans_nom(moteur):
    _, admin_id = client_http(moteur, RoleUtilisateur.admin)
    with Session(moteur) as s:
        s.add(ConfigSite(cle="site_manager_user_id", valeur=str(admin_id)))
        s.commit()
    http, ident = _resident(moteur)
    assert _demander(http, raison="vente", motif="Acte signé").status_code == 201
    with Session(moteur) as s:
        (avis,) = s.exec(select(Notification).where(Notification.destinataire_id == admin_id)).all()
        assert avis.corps == "Raison donnée par la personne : Vente — Acte signé"


def test_un_mot_de_passe_faux_n_efface_rien(moteur):
    http, ident = _resident(moteur)
    refus = http.post(ROUTE, json={"mot_de_passe": "pas-le-bon"})
    assert refus.status_code == 400, refus.text
    assert _existe(moteur, ident)


def test_le_dernier_administrateur_ne_s_efface_pas(moteur):
    """La même garde que l'administration : un rôle qui ne doit pas rester vacant."""
    empreinte = hash_password(SECRET)
    http, ident = client_http(moteur, RoleUtilisateur.admin, hashed_password=empreinte)
    http.cookies.set("access_token", creer_jeton_acces(ident, empreinte))
    refus = _demander(http)
    assert refus.status_code in (400, 409), refus.text
    assert _existe(moteur, ident)
    with Session(moteur) as s:
        assert not s.exec(select(DemandeSuppressionCompte)).all()


def test_une_demande_d_avant_se_retire(moteur, caplog):
    http, ident = _resident(moteur)
    _demande_d_avant(moteur, ident)
    assert http.get(ROUTE).json()["delai_annonce_jours"] == DELAI_TRAITEMENT_DEMANDE_JOURS
    assert _demander(http).status_code == 409
    with caplog.at_level(logging.INFO, logger="securite"):
        assert http.delete(ROUTE).status_code == 204
    assert "suppression_retiree" in caplog.text
    assert http.delete(ROUTE).status_code == 404
    assert _existe(moteur, ident)


def test_la_file_et_le_traitement_sont_reserves_a_l_admin(moteur):
    _, ident = _resident(moteur)
    demande = _demande_d_avant(moteur, ident)
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert cs.get("/admin/demandes-suppression").status_code == 403
    assert cs.post(f"/admin/demandes-suppression/{demande}/traiter").status_code == 403


def test_une_demande_d_avant_se_traite_par_la_purge(moteur, caplog):
    _, ident = _resident(moteur)
    demande = _demande_d_avant(moteur, ident, "Plus d'usage")

    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    (ligne,) = admin.get("/admin/demandes-suppression").json()
    assert ligne["id"] == demande
    assert ligne["motif"] == "Plus d'usage"

    with caplog.at_level(logging.INFO, logger="securite"):
        traite = admin.post(f"/admin/demandes-suppression/{demande}/traiter")
    assert traite.status_code == 200, traite.text
    assert traite.json()["compte_efface"] is True
    assert not _existe(moteur, ident)
    assert "suppression_traitee" in caplog.text and "compte_supprime" in caplog.text
    assert admin.get("/admin/demandes-suppression").json() == []


def test_en_demonstration_le_geste_aboutit_sans_effacer(moteur, monkeypatch):
    """La revue d'Apple voit le geste fonctionner ; le compte publié reste."""
    resident, ident = _resident(moteur)
    monkeypatch.setattr(get_settings(), "mode_demo", "oui")
    reponse = _demander(resident)
    assert reponse.status_code == 201, reponse.text
    assert reponse.json()["compte_efface"] is False
    assert _existe(moteur, ident)
    #  La demande traitée n'empêche pas d'en refaire une : la démo se rejoue.
    assert resident.get(ROUTE).json()["demande"] is None
    assert _demander(resident).status_code == 201


def test_la_politique_dit_l_effacement_immediat():
    from app.seed import DEFAULT_LEGAL

    politique = DEFAULT_LEGAL["politique_confidentialite"]
    assert "supprimer leur compte</strong> : l'effacement est immédiat" in politique
