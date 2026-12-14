"""Le nombre de documents d'un contrat, servi sur `ContratRead` (#3483).

La capsule « 📄 N » d'une carte de contrat repliée se lisait par une requête par contrat
(`GET /documents?contrat_id=`) dans les trois clients. Le serveur sert ce nombre, et ce
fichier tient deux choses :

- **la sécurité** : le nombre est celui de la liste que le compte lirait, au document
  près — même sélection que `GET /documents` (`utils/selection_documents`), même porte de
  visibilité (`document_visible`). Un document que le compte ne lit pas n'y compte pas :
  le conseil ne lit pas un texte réservé à l'administration ; une pièce jointe d'affaire
  ou une annexe de fiche, que la liste écarte, n'y entrent pas ;
- **pas une lecture par contrat** : le nombre de requêtes de la liste des contrats est le
  même pour 2 et pour 10 contrats (`api-scaffold` §4) — l'assistant configuré compris,
  où la synthèse ✨ proposable se juge sur les documents que le compte lit (#3542).
"""

from __future__ import annotations

from collections import Counter

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from tests.aides_base import requetes_emises
from tests.aides_contrats_documents import (
    categorie_reservee,
    contrats_temoins,
    document_de,
    peupler_regimes,
)
from tests.aides_http import base_http, client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_synthese_contrat import _config as configurer_assistant

#: Les rôles qui lisent les contrats (`require_cs_or_admin`).
LECTEURS = (RoleUtilisateur.admin, RoleUtilisateur.conseil_syndical)


@pytest.mark.parametrize("role", LECTEURS)
def test_le_nombre_est_celui_de_la_liste_que_le_compte_lit(moteur, role):
    plein, vide = peupler_regimes(moteur)
    http, _ = client_http(moteur, role)
    contrats = http.get("/prestataires/contrats")
    assert contrats.status_code == 200, contrats.text
    servis = {c["id"]: c["nb_documents"] for c in contrats.json()}
    for ident in (plein, vide):
        lus = http.get("/documents", params={"contrat_id": ident})
        assert lus.status_code == 200, lus.text
        assert servis[ident] == len(lus.json()), (role, ident)
    #  Le cas zéro, écrit en clair : le conseil ne compte pas le texte réservé.
    attendu = 2 if role == RoleUtilisateur.admin else 1
    assert (servis[plein], servis[vide]) == (attendu, 0)


@pytest.mark.parametrize("role", LECTEURS)
def test_un_contrat_archive_sert_aussi_son_nombre(moteur, role):
    #  La carte d'un contrat rangé montre sa capsule comme une autre : sans le nombre
    #  servi par `…/contrats/archives`, elle dirait « 📄 0 » à tort.
    plein, _ = peupler_regimes(moteur)
    http, _ = client_http(moteur, role)
    rangement = http.patch(f"/prestataires/contrats/{plein}/archivage", json={"archivee": True})
    assert rangement.status_code == 204, rangement.text
    archives = {
        c["id"]: c["nb_documents"] for c in http.get("/prestataires/contrats/archives").json()
    }
    lus = http.get("/documents", params={"contrat_id": plein}).json()
    assert archives[plein] == len(lus) == (2 if role == RoleUtilisateur.admin else 1)


@pytest.mark.parametrize("role", LECTEURS)
def test_la_modification_d_un_contrat_rend_le_meme_nombre(moteur, role):
    plein, _ = peupler_regimes(moteur)
    http, _ = client_http(moteur, role)
    liste = {c["id"]: c for c in http.get("/prestataires/contrats").json()}
    corps = {
        k: liste[plein][k]
        for k in ("copropriete_id", "prestataire_id", "libelle", "date_debut", "type_equipement")
    }
    modifie = http.patch(f"/prestataires/contrats/{plein}", json=corps)
    assert modifie.status_code == 200, modifie.text
    assert modifie.json()["nb_documents"] == liste[plein]["nb_documents"]


def _requetes(n: int, role: RoleUtilisateur, assistant: bool) -> list[str]:
    with base_http() as moteur:
        http, _ = client_http(moteur, role)
        with Session(moteur) as s:
            #  L'assistant prêt, envoi des documents actif : le ✨ se juge alors sur les
            #  documents que le compte lit (`synthese_disponibilite`), pour toute la liste.
            if assistant:
                configurer_assistant(s)
            reservee = categorie_reservee(s)
            for i, ident in enumerate(contrats_temoins(s, n)):
                document_de(s, ident, f"doc-{i}")
                document_de(s, ident, f"reglement-{i}", categorie_id=reservee)
            s.commit()
        with requetes_emises(moteur) as vues:
            reponse = http.get("/prestataires/contrats")
        assert reponse.status_code == 200, reponse.text
        attendu = 2 if role == RoleUtilisateur.admin else 1
        assert {c["nb_documents"] for c in reponse.json()} == {attendu}
        #  Chaque contrat porte un document que le compte lit : proposable si l'assistant l'est.
        assert {c["synthese_disponible"] for c in reponse.json()} == {assistant}
        return vues


@pytest.mark.usefixtures("arbre_vide")
@pytest.mark.parametrize("role", LECTEURS)
@pytest.mark.parametrize("assistant", (False, True), ids=("sans-assistant", "assistant"))
def test_le_compte_de_requetes_ne_croit_pas_avec_les_contrats(role, assistant):
    peu, beaucoup = _requetes(2, role, assistant), _requetes(10, role, assistant)
    repetees = Counter(" ".join(v.split())[:120] for v in beaucoup).most_common(4)
    assert len(peu) == len(beaucoup), (
        f"{len(peu)} requêtes pour 2 contrats, {len(beaucoup)} pour 10 — une lecture se "
        f"fait contrat par contrat :\n{repetees}"
    )
