"""La synthèse d'un contrat ne lit que les documents que son DEMANDEUR peut lire.

La matière posée au modèle se compose des documents du contrat que `document_visible`
admet pour le compte qui demande la synthèse — la porte de lecture des documents,
appliquée au demandeur que la route reçoit. La synthèse ✨ n'est proposée, sur la liste
des contrats, que si ce lecteur a au moins un document à lui faire lire.

L'appel au modèle est intercepté : le test juge ce qui PART, pas ce qui revient.
"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session

import app.utils.synthese_contrat as mod
from app.models.copropriete import Copropriete
from app.models.core import Document, RoleUtilisateur
from app.models.prestataires import ContratEntretien, Prestataire
from app.utils.llm import Reponse
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_reglement import categorie_reglement
from tests.aides_synthese_contrat import _config as configurer_assistant

#: Une catégorie que seule l'administration lit (`CATEGORIES_ADMIN_SEUL`).
CATEGORIE_ADMIN = "texte_reglement"
ORDINAIRE, RESERVE = "Contrat signé", "Texte réservé"


def _contrat(moteur, *titres_et_categories: tuple[str, int | None]) -> int:
    with Session(moteur) as s:
        configurer_assistant(s)
        copro = Copropriete(nom="Témoin", adresse="1 rue Témoin")
        presta = Prestataire(nom="Ascenseurs Témoin", specialite="ascenseur")
        s.add_all([copro, presta])
        s.flush()
        contrat = ContratEntretien(
            copropriete_id=copro.id,
            prestataire_id=presta.id,
            libelle="Ascenseur",
            date_debut=date(2024, 1, 1),
        )
        s.add(contrat)
        s.flush()
        for titre, categorie_id in titres_et_categories:
            s.add(
                Document(
                    titre=titre,
                    fichier_nom=f"{titre}.pdf",
                    fichier_cle="prive/temoin.pdf",
                    mime_type="application/pdf",
                    contrat_id=contrat.id,
                    categorie_id=categorie_id,
                )
            )
        s.commit()
        return contrat.id


@pytest.fixture()
def modele(monkeypatch):
    """Ce qui part au modèle : le message et les pièces jointes de chaque appel. Chaque
    document « contient » une marque qui le nomme, pour qu'on la cherche dans le message."""
    recus: list[dict] = []

    async def demander(session, **envoi):
        recus.append(envoi)
        return Reponse(texte="<p>Synthèse.</p>", documents_joints=len(envoi["fichiers"]))

    monkeypatch.setattr(mod, "texte_du_document", lambda doc: f"CONTENU DE {doc.titre}")
    monkeypatch.setattr(mod, "demander", demander)
    return recus


def _synthese(moteur, role: RoleUtilisateur, contrat_id: int):
    http, _ = client_http(moteur, role)
    return http.post(f"/prestataires/contrats/{contrat_id}/synthese")


def _deux_documents(moteur) -> int:
    reserve = categorie_reglement(moteur, CATEGORIE_ADMIN, [])
    return _contrat(moteur, (ORDINAIRE, None), (RESERVE, reserve))


def test_le_conseil_ne_fait_lire_au_modele_que_ce_qu_il_lit(moteur, modele):
    reponse = _synthese(moteur, RoleUtilisateur.conseil_syndical, _deux_documents(moteur))
    assert reponse.status_code == 200, reponse.text
    (envoi,) = modele
    assert f"CONTENU DE {ORDINAIRE}" in envoi["message"]  #  cas zéro : la matière part
    assert RESERVE not in envoi["message"]
    #  L'encart de provenance ne nomme pas non plus ce que le demandeur ne lit pas.
    assert RESERVE not in reponse.json()["synthese"]


def test_l_administrateur_fait_toujours_lire_tous_ses_documents(moteur, modele):
    reponse = _synthese(moteur, RoleUtilisateur.admin, _deux_documents(moteur))
    assert reponse.status_code == 200, reponse.text
    (envoi,) = modele
    assert f"CONTENU DE {ORDINAIRE}" in envoi["message"]
    assert f"CONTENU DE {RESERVE}" in envoi["message"]


def test_la_synthese_n_est_proposee_qu_avec_un_document_lisible(moteur, modele):
    reserve = categorie_reglement(moteur, CATEGORIE_ADMIN, [])
    seul_reserve = _contrat(moteur, (RESERVE, reserve))
    for role, attendu in ((RoleUtilisateur.conseil_syndical, False), (RoleUtilisateur.admin, True)):
        http, _ = client_http(moteur, role)
        servis = {c["id"]: c for c in http.get("/prestataires/contrats").json()}
        assert servis[seul_reserve]["synthese_disponible"] is attendu, role
    #  Et le geste lui-même refuse ce que la liste ne propose pas.
    assert _synthese(moteur, RoleUtilisateur.conseil_syndical, seul_reserve).status_code == 400
    assert modele == []


#  ── L'avertissement de l'administrateur (décision du 14/12/2026) ─────────────────
#  Les notes d'un contrat se lisent par le conseil. Le serveur dit, avec la synthèse,
#  si elle s'appuie sur un document que le conseil ne lit pas (`document_visible` vue
#  par un lecteur du conseil) : l'écran avertit avant l'enregistrement, il n'interdit pas.


def test_l_administrateur_apprend_qu_un_document_que_le_conseil_ne_lit_pas_a_servi(moteur, modele):
    reponse = _synthese(moteur, RoleUtilisateur.admin, _deux_documents(moteur))
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["s_appuie_sur_reserve"] is True


def test_sans_document_reserve_la_synthese_ne_previent_de_rien(moteur, modele):
    ordinaire = _contrat(moteur, (ORDINAIRE, None))
    for role in (RoleUtilisateur.admin, RoleUtilisateur.conseil_syndical):
        reponse = _synthese(moteur, role, ordinaire)
        assert reponse.status_code == 200, reponse.text
        assert reponse.json()["s_appuie_sur_reserve"] is False, role
    assert len(modele) == 2  #  cas zéro : les deux synthèses sont parties


def test_la_synthese_du_conseil_ne_s_appuie_que_sur_ce_qu_il_lit(moteur, modele):
    reponse = _synthese(moteur, RoleUtilisateur.conseil_syndical, _deux_documents(moteur))
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["s_appuie_sur_reserve"] is False


def test_un_document_reserve_seulement_nomme_previent_aussi(moteur, modele, monkeypatch):
    #  Sans texte et sans fichier joignable, le document réservé est écarté : l'encart
    #  de provenance le NOMME, et ce texte va dans les notes que le conseil lit.
    monkeypatch.setattr(
        mod, "texte_du_document", lambda doc: "" if doc.titre == RESERVE else "CONTENU"
    )
    reponse = _synthese(moteur, RoleUtilisateur.admin, _deux_documents(moteur))
    assert reponse.status_code == 200, reponse.text
    assert RESERVE in reponse.json()["synthese"]  #  cas zéro : il est bien nommé
    assert reponse.json()["s_appuie_sur_reserve"] is True
