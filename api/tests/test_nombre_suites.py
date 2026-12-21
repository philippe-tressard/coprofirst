"""Le nombre de suites d'un dossier, servi pour sa gouttière (#3853).

Arbitré le 21/12/2026 sur maquette (B « Gouttière ») : la carte repliée dit combien
de suites porte le dossier, au Fil comme dans Dossiers. Le nombre est SERVI
(`utils/nombre_suites`) — les apps le lisent tel quel —, et il doit valoir ce que
le lecteur trouve en ouvrant : les entrées de `GET /tickets/{id}/evolutions`, hors
synthèse (la rubrique « La suite · n » de la carte dépliée).

Ces tests passent par les vraies routes : la fiche, la liste, le fil — et le
masquage d'un auteur (#2861), qui retire ses suites du fil comme du compte.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.models.tickets import TicketEvolution
from tests.aides_base import compte, poser
from tests.aides_http import client_http
from tests.aides_suivi import affaire_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

pytestmark = pytest.mark.avec_base


def _voisin(moteur) -> int:
    with Session(moteur) as s:
        return compte(s, prefixe="voisin", nom="Morel", prenom="Aline").id


def _suites_vues(http, affaire: int) -> int:
    """Ce que la carte dépliée compte : le fil servi, hors synthèse (`entreesDuFil`)."""
    r = http.get(f"/tickets/{affaire}/evolutions")
    assert r.status_code == 200, r.text
    return sum(1 for e in r.json() if e["type"] != "synthese")


def _servi(http, affaire: int) -> tuple[int, int, set[int]]:
    """Le nombre servi par la fiche, par la liste et par chaque carte du fil."""
    fiche = http.get(f"/tickets/{affaire}").json()["nombre_suites"]
    liste = next(t for t in http.get("/tickets").json() if t["id"] == affaire)["nombre_suites"]
    fil = {
        i["meta"]["affaire"]["nombre_suites"]
        for i in http.get("/flux").json()["items"]
        if i["meta"].get("ticket_id") == affaire and "affaire" in i["meta"]
    }
    return fiche, liste, fil


def test_le_nombre_servi_vaut_le_fil_ouvert(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    affaire = affaire_ouverte(moteur, "Fuite au parking")
    poser(
        moteur,
        TicketEvolution(ticket_id=affaire, type="commentaire", contenu="Constat."),
        TicketEvolution(ticket_id=affaire, type="etat", contenu="Pris en charge."),
        TicketEvolution(ticket_id=affaire, type="reponse", contenu="Merci."),
        TicketEvolution(ticket_id=affaire, type="relance", contenu="Relance syndic."),
        #  Une synthèse n'est pas une suite : la rubrique dépliée l'écarte aussi.
        TicketEvolution(ticket_id=affaire, type="synthese", contenu="Synthèse."),
    )
    fiche, liste, fil = _servi(http, affaire)
    assert _suites_vues(http, affaire) == 4
    assert (fiche, liste) == (4, 4)
    assert fil == {4}, "chaque carte du fil porte le nombre de son dossier"


def test_sans_suite_le_nombre_vaut_zero(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    affaire = affaire_ouverte(moteur, "Interphone muet")
    fiche, liste, fil = _servi(http, affaire)
    assert (fiche, liste) == (0, 0)
    assert fil <= {0}


def test_les_suites_d_un_auteur_masque_ne_comptent_pas(moteur):
    """Ce lecteur ne les verrait pas en ouvrant : la gouttière ne les compte pas."""
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    voisin = _voisin(moteur)
    affaire = affaire_ouverte(moteur, "Fuite au 3e")
    poser(
        moteur,
        TicketEvolution(
            ticket_id=affaire, type="commentaire", contenu="Du voisin", auteur_id=voisin
        ),
        TicketEvolution(ticket_id=affaire, type="commentaire", contenu="D'un autre"),
    )
    assert _servi(http, affaire)[:2] == (2, 2)
    masque = http.post("/masquages", json={"auteur_id": voisin})
    #  Le masque ne se pose que sur un auteur lu : il l'est, par sa suite.
    assert masque.status_code == 201, masque.text
    fiche, liste, fil = _servi(http, affaire)
    assert _suites_vues(http, affaire) == 1
    assert (fiche, liste) == (1, 1)
    assert fil <= {1}
    #  Le conseil, qui ne masque rien, en lit toujours deux.
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert _servi(conseil, affaire)[:2] == (2, 2)
