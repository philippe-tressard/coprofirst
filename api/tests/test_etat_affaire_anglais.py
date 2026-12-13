"""L'état d'une affaire et son échéance se disent dans la langue du lecteur (#3389).

Relevé à la version 1.4 de l'app iOS, la première en anglais : le serveur servait
« Chez le syndic », « Résolu », « Jour J », « J-2 » à un lecteur anglais, alors que la
traduction existait au catalogue — `libelle_etat(statut)` était appelé sans la langue.

Ces tests passent par HTTP, et non par `ticket_read` appelé en fonction : la langue
voyage sur l'instance jusqu'à la sérialisation (`schemas_libelles_langue`), et c'est le
passage par `response_model` qui pourrait la perdre. Le garde-fou de la CLASSE (un appel
qui laisse la langue au français) est `test_langue_explicite.py`.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session

from app.models.affaires_liees import AffaireLiee
from app.models.core import RoleUtilisateur
from app.utils import horloge, messages_api
from tests.aides_http import base_http, client_http
from tests.aides_suivi import affaire_ouverte


@pytest.fixture()
def moteur():
    with base_http() as m:
        yield m


def _francais_restes(valeur, chemin: str = "") -> list[str]:
    """Chaque `*libelle` servi qui est un libellé français du catalogue, d'anglais
    différent : ce qu'un lecteur anglais ne devrait jamais lire."""
    textes = messages_api.catalogue().textes
    restes: list[str] = []
    if isinstance(valeur, dict):
        for cle, sous in valeur.items():
            if cle.endswith("libelle") and isinstance(sous, str):
                if sous in textes and textes[sous] != sous:
                    restes.append(f"{chemin}.{cle} = « {sous} »")
            else:
                restes += _francais_restes(sous, f"{chemin}.{cle}")
    elif isinstance(valeur, list):
        for rang, sous in enumerate(valeur):
            restes += _francais_restes(sous, f"{chemin}[{rang}]")
    return restes


def _affaires(moteur) -> tuple[int, int]:
    """Une affaire chez le syndic, datée dans trois jours, liée à une affaire résolue."""
    dans_trois_jours = horloge.maintenant() + timedelta(days=3)
    principale = affaire_ouverte(moteur, "Ascenseur", statut="en_cours", debut=dans_trois_jours)
    liee = affaire_ouverte(moteur, "Ascenseur, la veille", statut="résolu")
    with Session(moteur) as s:
        s.add(AffaireLiee(affaire_id=min(principale, liee), liee_id=max(principale, liee)))
        s.commit()
    return principale, liee


def _carte_du_fil(http, ident: int) -> dict:
    fil = http.get("/flux").json()
    cartes = fil["items"] if isinstance(fil, dict) else fil
    trouvees = [c for c in cartes if (c.get("meta") or {}).get("ticket_id") == ident]
    assert trouvees, "l'affaire n'est pas au fil"
    return trouvees[0]


def _parcours_anglais(http, ident: int) -> None:
    fiche = http.get(f"/tickets/{ident}")
    assert fiche.status_code == 200, fiche.text
    servie = fiche.json()
    assert servie["statut_libelle"] == "With the managing agent"
    assert servie["categorie_libelle"] == "Fault"
    assert [a["statut_libelle"] for a in servie["affaires_liees"]] == ["Resolved"]
    liste = [t for t in http.get("/tickets").json() if t["id"] == ident]
    assert liste and liste[0]["statut_libelle"] == "With the managing agent"
    carte = _carte_du_fil(http, ident)
    assert carte["meta"]["statut_libelle"] == "With the managing agent"
    assert carte["meta"]["affaire"]["statut_libelle"] == "With the managing agent"
    assert carte["meta"]["affaire"]["echeance"]["libelle"].startswith("D-")
    choix = {c["id"]: c["statut_libelle"] for c in http.get("/tickets/choix").json()}
    assert choix[ident] == "With the managing agent"
    for reponse in (servie, liste, carte):
        assert not _francais_restes(reponse), _francais_restes(reponse)


def test_le_choix_du_compte_sert_l_anglais(moteur):
    principale, _ = _affaires(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue="en")
    _parcours_anglais(http, principale)


def test_sans_choix_l_appareil_decide(moteur):
    """La règle de `langue_de_la_requete` (#3301) : le compte, sinon l'appareil."""
    principale, _ = _affaires(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    http.headers["Accept-Language"] = "en-GB,en;q=0.9"
    _parcours_anglais(http, principale)


def test_le_francais_ne_change_pas(moteur):
    principale, _ = _affaires(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    servie = http.get(f"/tickets/{principale}").json()
    assert servie["statut_libelle"] == "Chez le syndic"
    assert [a["statut_libelle"] for a in servie["affaires_liees"]] == ["Résolu"]
    echeance = _carte_du_fil(http, principale)["meta"]["affaire"]["echeance"]
    assert echeance["libelle"] == f"J-{echeance['jours']}"


def test_une_suite_dit_l_etat_qu_elle_donne_en_anglais(moteur):
    principale, _ = _affaires(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue="en")
    cree = http.post(
        f"/tickets/{principale}/evolutions",
        json={"type": "etat", "nouveau_statut": "résolu", "contenu": "Réparé."},
    )
    assert cree.status_code == 201, cree.text
    assert cree.json()["nouveau_statut_libelle"] == "Resolved"
    fil = http.get(f"/tickets/{principale}/evolutions").json()
    assert "Resolved" in {e["nouveau_statut_libelle"] for e in fil}
    assert not _francais_restes(fil), _francais_restes(fil)


def test_le_compte_rendu_du_conseil_dit_l_etat_decide_en_anglais(moteur):
    principale, _ = _affaires(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue="en")
    ouvert = http.post(
        "/points-conseil",
        json={"mode": "affaires", "debut": "2026-12-13T17:00:00", "presents": []},
    )
    assert ouvert.status_code == 201, ouvert.text
    point = ouvert.json()["point"]["id"]
    ecrit = http.put(
        f"/points-conseil/{point}/affaires/{principale}",
        json={"contenu": "<p>Devis reçu.</p>", "conseil_seul": False, "etat_cible": "résolu"},
    )
    assert ecrit.status_code == 200, ecrit.text
    libelles = {a["cr"]["etat_cible_libelle"] for a in ecrit.json()["abordees"]}
    assert libelles == {"Resolved"}
