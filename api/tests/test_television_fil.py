"""Ce que la TV d'un compte ne montre pas du Fil : l'extrait de la dernière suite d'un dossier, et la
question au règlement d'une autre personne (`auth/jetons_appareil.PORTEES`).

Le téléphone du même compte reçoit les deux ; la carte du dossier et la question que le compte a
posée restent sur la TV.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.models.core import RoleUtilisateur
from app.models.reglement import QuestionReglement, TexteReglement
from app.models.tickets import Ticket, TicketEvolution
from tests.aides_appareils import jeton_de_tv
from tests.aides_base import compte, poser
from tests.aides_hasard import marque_unique
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

SUITE = "Le plombier passe mardi"


@pytest.fixture()
def fils(moteur) -> tuple[dict, dict]:
    """Le Fil d'un membre du conseil, sur son téléphone et sur sa TV."""
    telephone, moi = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        voisin = compte(s, prefixe="voisin").id
    dossier, texte = poser(
        moteur,
        Ticket(numero=marque_unique(8), titre="Fuite", description="<p>Eau</p>", auteur_id=voisin),
        TexteReglement(titre="RCP", nom_fichier="rcp.md", contenu="Article 1", empreinte="e"),
    )
    poser(
        moteur,
        TicketEvolution(
            ticket_id=dossier, type="commentaire", contenu=f"<p>{SUITE}</p>", auteur_id=voisin
        ),
        *(
            QuestionReglement(
                question=question, verdict="oui", reponse="Oui", texte_id=texte, auteur_id=auteur
            )
            for question, auteur in (("La mienne ?", moi), ("Celle du voisin ?", voisin))
        ),
    )
    tv = TestClient(app, headers={"Authorization": f"Bearer {jeton_de_tv(moteur, telephone)}"})
    lus = telephone.get("/flux"), tv.get("/flux")
    assert [r.status_code for r in lus] == [200, 200]
    return lus[0].json(), lus[1].json()


def _questions(fil: dict) -> set[str]:
    return {i["titre"] for i in fil["items"] if i["type"] == "question_reglement"}


def test_la_question_d_une_autre_personne_reste_au_telephone(fils):
    telephone, tv = fils
    assert _questions(telephone) == {"La mienne ?", "Celle du voisin ?"}
    assert _questions(tv) == {"La mienne ?"}


def test_la_carte_du_dossier_reste_sans_l_extrait_de_sa_suite(fils):
    telephone, tv = fils

    def extraits(fil):
        return [i["meta"]["evol_contenu"] for i in fil["items"] if "evol_contenu" in i["meta"]]

    assert extraits(telephone) == [SUITE]
    assert extraits(tv) == [None]
    assert len(tv["items"]) == len(telephone["items"]) - 1
