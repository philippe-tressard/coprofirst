"""Des refus dont le texte était calculé ailleurs se lisent dans la langue de la réponse (#3514).

Suite de #3307. Chacun sortait de `DYNAMIQUES` (`test_messages_api.py`) : une exception dont
le message était servi tel quel (`EtatDescriptifRefuse`), ou un texte passé à une aide qui le
levait (`annuaire.exiger_un_seul`). En français, rien ne change à l'octet.

Et ce qui ne se traduit pas, exprès : le `detail` de l'appairage d'une TV est un code de
protocole (RFC 8628) que l'app lit — il reste le même dans toutes les langues.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth import appairage_ecran
from app.main import app
from app.models.core import ConfigSite, RoleUtilisateur
from app.utils import messages_api
from app.utils import versement_transfert as versements
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

CS = RoleUtilisateur.conseil_syndical


@pytest.mark.parametrize(
    "langue, attendu",
    [
        ("fr", "Aucun état descriptif en attente."),
        ("en", "No schedule of units is pending."),
    ],
)
def test_appliquer_sans_etat_descriptif_se_refuse_dans_la_langue(moteur, langue, attendu):
    http, _ = client_http(moteur, CS, langue=langue)
    reponse = http.post("/lots/admin/etat-descriptif/appliquer")
    assert reponse.status_code == 409, reponse.text
    assert reponse.json()["detail"] == attendu


def _membre(**champs) -> dict:
    return {"genre": "M", "prenom": "Prénom", "nom": "Exemple", **champs}


_DEUX_PRESIDENTS = [_membre(est_president=True), _membre(est_president=True)]
_DEUX_PRINCIPAUX = [_membre(est_principal=True, telephone="0100000000")] * 2


@pytest.mark.parametrize(
    "chemin, membres, langue, attendu",
    [
        (
            "/admin/annuaire/cs",
            _DEUX_PRESIDENTS,
            "fr",
            "Il ne peut y avoir qu'un seul président du Conseil Syndical.",
        ),
        (
            "/admin/annuaire/cs",
            _DEUX_PRESIDENTS,
            "en",
            "There can be only one chair of the co-owners' council.",
        ),
        (
            "/admin/annuaire/syndic",
            _DEUX_PRINCIPAUX,
            "fr",
            "Il ne peut y avoir qu'un seul interlocuteur principal du syndic.",
        ),
        (
            "/admin/annuaire/syndic",
            _DEUX_PRINCIPAUX,
            "en",
            "There can be only one main contact for the managing agent.",
        ),
    ],
)
def test_un_seul_president_ou_principal_se_refuse_dans_la_langue(
    moteur, chemin, membres, langue, attendu
):
    http, _ = client_http(moteur, CS, langue=langue)
    reponse = http.put(chemin, json={"membres": membres})
    assert reponse.status_code == 400, reponse.text
    assert reponse.json()["detail"] == attendu


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_code_de_l_appairage_ne_se_traduit_pas(moteur, langue):
    """`inconnu`, `en_attente`, `ralentir` : l'app TV compare le `detail` à ces codes
    (`auth/appairage_ecran`). Traduits, ils casseraient l'appairage d'une TV réglée en
    anglais — ils restent hors du catalogue, déclarés dans `DYNAMIQUES`."""
    tv = TestClient(app, headers={"Accept-Language": langue})
    reponse = tv.post("/ecrans/appairage/jeton", json={"code_appareil": "BCDFGHJK"})
    assert (reponse.status_code, reponse.json()["detail"]) == (400, "inconnu")


@pytest.mark.parametrize(
    "code", [appairage_ecran.INCONNU, appairage_ecran.EN_ATTENTE, appairage_ecran.RALENTIR]
)
def test_aucun_code_de_l_appairage_n_est_au_catalogue(code):
    assert messages_api.traduire(code, "en") == (code, None)


def test_le_motif_d_une_affaire_close_reste_celui_d_avant():
    """Le refus est désormais la seule écriture du constat ; le motif placé dans le relevé et
    la cloche (`courriel_boite`, `courriel_transfert`) en dérive, à l'octet d'avant #3514."""
    assert versements.motif_affaire_close("TK-123456") == (
        "l'affaire #TK-123456 est close : elle ne reçoit plus rien"
    )
    assert versements.refus_affaire_close("TK-123456") == (
        "L'affaire #TK-123456 est close : elle ne reçoit plus rien."
    )


@pytest.mark.parametrize(
    "langue, attendu",
    [
        ("fr", "L'adresse du bridge commence par http:// ou https://."),
        ("en", "The bridge address starts with http:// or https://."),
    ],
)
def test_une_adresse_de_bridge_refusee_se_lit_dans_la_langue(moteur, langue, attendu):
    """`AdresseBridgeRefusee` porte le motif de `whatsapp.refus_adresse_bridge` : la même
    phrase que le refus d'écriture du réglage (`config.py:refus`)."""
    with Session(moteur) as s:
        s.add(ConfigSite(cle="whatsapp_api_url", valeur="ftp://whatsapp-bridge:8090"))
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.admin, langue=langue)
    reponse = http.get("/config/whatsapp-qr")
    assert reponse.status_code == 400, reponse.text
    assert reponse.json()["detail"] == attendu
