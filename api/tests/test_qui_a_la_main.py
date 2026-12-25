"""Qui a la main sur un dossier, servi à sa carte (maquette B, 25/12/2026).

Le pied de la gouttière dit le mot court (CS, AG, Syndic, Prestataire, ou l'état
final) et la dernière ligne nomme les prestataires. Les deux sont SERVIS, et la fiche,
la liste et le fil disent la même chose : passé par les vraies routes.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.models.prestataires import Prestataire
from app.models.tickets import StatutTicket, Ticket
from app.utils.prestataires_affaire import poser as poser_prestataires
from app.utils.qui_a_la_main import a_la_main
from tests.aides_http import (
    client_http,
    moteur_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_suivi import affaire_ouverte

ASCENSEURS = "Ascenseurs Témoin"
PLOMBERIE = "Plomberie Témoin"


def _designer(moteur, affaire: int, *noms: str) -> None:
    with Session(moteur) as s:
        lignes = [Prestataire(nom=n, specialite="Entretien") for n in noms]
        s.add_all(lignes)
        s.flush()
        poser_prestataires(s, s.get(Ticket, affaire), [p.id for p in lignes])
        s.commit()


def _servi(http, affaire: int) -> tuple[str, str]:
    """(le mot, les noms) — les mêmes sur la fiche, la liste et chaque carte du fil."""
    lus = [
        http.get(f"/tickets/{affaire}").json(),
        next(t for t in http.get("/tickets").json() if t["id"] == affaire),
    ]
    fil = [
        i["meta"]["affaire"]
        for i in http.get("/flux").json()["items"]
        if i["meta"].get("ticket_id") == affaire and "affaire" in i["meta"]
    ]
    assert fil, "le dossier a sa carte au fil"
    rendus = {(a["a_la_main"], a["prestataires_en_main"]) for a in lus + fil}
    assert len(rendus) == 1, rendus
    return rendus.pop()


@pytest.mark.parametrize(
    ("statut", "mot"),
    [
        ("ouvert", "CS"),
        ("en_ag", "AG"),
        ("en_cours", "Syndic"),
        ("chez_prestataire", "Prestataire"),
        ("résolu", "Résolu"),
        ("annulé", "Annulé"),
    ],
)
def test_le_mot_de_chaque_etat(statut, mot):
    assert a_la_main(Ticket(categorie="panne", statut=statut)) == mot


def test_aucun_etat_sans_mot():
    """Un état ajouté au cycle doit dire qui a la main, ou son libellé — jamais rien."""
    for statut in StatutTicket:
        assert a_la_main(Ticket(categorie="panne", statut=statut)), statut


def test_une_actualite_dit_son_suivi_ou_rien():
    actualite = Ticket(categorie="actualite", statut="publie")
    assert a_la_main(actualite) == ""
    actualite.suivi_actualite = "ouvert"
    assert a_la_main(actualite) == "Ouvert"


def test_le_mot_se_dit_dans_la_langue():
    assert a_la_main(Ticket(categorie="panne", statut="en_cours"), "en") == "Managing agent"


def test_les_prestataires_sont_nommes_dans_l_ordre(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    affaire = affaire_ouverte(moteur, "Ascenseur bloqué", statut="chez_prestataire")
    _designer(moteur, affaire, PLOMBERIE, ASCENSEURS)
    assert _servi(http, affaire) == ("Prestataire", f"{PLOMBERIE}, {ASCENSEURS}")


def test_designe_mais_pas_saisi_il_n_a_pas_la_main(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    affaire = affaire_ouverte(moteur, "Ascenseur bruyant", statut="en_cours")
    _designer(moteur, affaire, ASCENSEURS)
    assert _servi(http, affaire) == ("Syndic", "")


def test_chez_un_prestataire_que_personne_n_a_designe(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    affaire = affaire_ouverte(moteur, "Porte du garage", statut="chez_prestataire")
    assert _servi(http, affaire) == ("Prestataire", "")
