"""Les usages de l'assistant IA se décrivent dans la langue du lecteur (#3491).

L'écran Admin › Services › IA rend un bloc par usage, reçu de `GET /config/llm-usages`
(`llm_usages.decrire`) : son intitulé, sa description et les niveaux d'effort partaient en
français à un administrateur en anglais, et un refus qui nomme l'usage (« Aucun modèle
n'est indiqué pour « … » ») glissait ce libellé français dans sa phrase anglaise.
Le prompt d'origine reste en français : c'est ce que le modèle reçoit, pas l'écran.
"""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from app.utils import messages_api
from app.utils.llm_usages import EFFORTS, USAGES, decrire
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`


def _textes_des_usages() -> set[str]:
    return (
        {u.libelle for u in USAGES.values()}
        | {u.description for u in USAGES.values()}
        | {libelle for _, libelle, _ in EFFORTS}
    )


def test_chaque_texte_d_un_usage_a_son_anglais():
    textes = messages_api.catalogue().textes
    absents = sorted(t for t in _textes_des_usages() if t not in textes)
    assert not absents, "Textes d'usage sans anglais (`textes` du catalogue) :\n  " + "\n  ".join(
        absents
    )


def test_la_description_francaise_ne_bouge_pas():
    for servi, usage in zip(decrire("fr"), USAGES.values(), strict=True):
        assert (servi["libelle"], servi["description"]) == (usage.libelle, usage.description)
        assert [e["label"] for e in servi["efforts"]] == [libelle for _, libelle, _ in EFFORTS]


def test_la_description_anglaise_est_traduite():
    servis = {d["code"]: d for d in decrire("en")}
    contrat = servis["synthese_contrat"]
    assert contrat["libelle"] == "Contract summary"
    assert contrat["description"].startswith("The ✨ icon in the header of a contract")
    assert [e["label"] for e in contrat["efforts"]] == [
        "Low effort",
        "Medium effort",
        "High effort",
    ]
    #  Le prompt reste celui que reçoit le modèle.
    assert contrat["prompt_defaut"] == USAGES["synthese_contrat"].prompt_defaut


@pytest.mark.parametrize(
    "langue, attendu", [("fr", "Synthèse de contrat"), ("en", "Contract summary")]
)
def test_la_route_sert_la_langue_du_lecteur(moteur, langue, attendu):
    http, _ = client_http(moteur, RoleUtilisateur.admin, langue=langue)
    reponse = http.get("/config/llm-usages")
    assert reponse.status_code == 200, reponse.text
    assert {d["code"]: d["libelle"] for d in reponse.json()}["synthese_contrat"] == attendu


@pytest.mark.parametrize(
    "francais, anglais",
    [
        (
            "Aucun modèle n'est indiqué pour « Synthèse de contrat ».",
            "No model is set for “Contract summary”.",
        ),
        (
            "L'usage « Tarif d'un modèle » est désactivé dans l'administration.",
            "The use “Model price” is switched off in the administration.",
        ),
    ],
)
def test_le_refus_qui_nomme_l_usage_le_traduit(francais, anglais):
    assert messages_api.traduire(francais, "en")[0] == anglais
    assert messages_api.traduire(francais, "fr")[0] == francais
