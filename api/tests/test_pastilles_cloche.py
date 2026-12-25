"""🔒 La cloche porte les pastilles du dossier dont elle parle (#4053).

`GET /notifications` et le geste « lue » servent `etiquettes` : les badges du Fil, puis le
lieu et la catégorie. Ce fichier tient ce qu'elles disent selon le dossier, ce qui n'en a
pas, qu'une ligne marquée lue garde les siennes, et qu'une longue cloche ne coûte pas une
requête par ligne (#1838). La bannière lit les mêmes : `test_jeton_avertissement.py`.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import Notification, RoleUtilisateur, Ticket
from app.utils.badges_fil import LIBELLES_BADGE_FIL, etiquettes_dossier
from app.utils.liens import lien_ticket, ticket_du_lien
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_requetes import compteur, repetees


def _dossier(http, **champs) -> int:
    corps = {"titre": "Porte du hall", "description": "<p>Texte.</p>", "categorie": "panne"}
    r = http.post("/tickets", json=corps | champs)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _sonner(moteur, compte_id: int, *liens: str | None) -> None:
    with Session(moteur) as s:
        for lien in liens:
            s.add(
                Notification(
                    destinataire_id=compte_id, type="ticket", titre="T", corps="C", lien=lien
                )
            )
        s.commit()


@pytest.mark.parametrize("lien", [lien_ticket(23), lien_ticket(23, 45)])
def test_un_lien_de_dossier_se_relit(lien):
    assert ticket_du_lien(lien) == 23


@pytest.mark.parametrize(
    "lien", [None, "", "/tickets", "/tickets/", "/tickets/abc", "/sondages/23", "/tickets/23/x"]
)
def test_un_autre_lien_ne_mene_a_aucun_dossier(lien):
    assert ticket_du_lien(lien) is None


def test_la_cloche_porte_les_pastilles_de_ses_dossiers(moteur):
    conseil, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    panne = _dossier(conseil)
    actualite = _dossier(conseil, categorie="actualite", urgente=True)
    _sonner(moteur, ident, lien_ticket(panne), lien_ticket(actualite), "/sondages/1", None)
    par_lien = {n["lien"]: n["etiquettes"] for n in conseil.get("/notifications").json()}
    textes = {lien: [e["texte"] for e in e_s] for lien, e_s in par_lien.items()}
    assert "Panne" in textes[lien_ticket(panne)]
    #  La catégorie d'une affaire est déjà un badge du Fil : elle ne se répète pas.
    assert len(textes[lien_ticket(panne)]) == len(set(textes[lien_ticket(panne)]))
    assert textes[lien_ticket(actualite)] == [
        LIBELLES_BADGE_FIL["urgente"],
        "Actualité",
    ]
    assert textes["/sondages/1"] == textes[None] == []


def test_marquer_lue_garde_les_pastilles(moteur):
    conseil, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    _sonner(moteur, ident, lien_ticket(_dossier(conseil)))
    avant = conseil.get("/notifications").json()[0]
    apres = conseil.patch(f"/notifications/{avant['id']}/lue").json()
    assert apres == avant | {"lue": True} and apres["etiquettes"]


def test_les_pastilles_se_disent_dans_la_langue(moteur):
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    ident = _dossier(conseil, categorie="actualite", urgente=True)
    with Session(moteur) as s:
        ticket = s.get(Ticket, ident)
        fr, en = (etiquettes_dossier(ticket, langue) for langue in ("fr", "en"))
    assert [e.texte for e in fr] != [e.texte for e in en]
    #  La teinte se lit sur le texte français : elle ne dépend pas de la langue.
    assert [e.teinte for e in fr] == [e.teinte for e in en]


def test_une_longue_cloche_ne_fait_pas_une_requete_par_ligne(moteur):
    conseil, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    comptes = []
    for combien in (3, 12):
        _sonner(moteur, ident, *(lien_ticket(_dossier(conseil)) for _ in range(combien)))
        with compteur(moteur) as vues:
            assert conseil.get("/notifications").status_code == 200
        comptes.append((len(vues), vues))
    assert comptes[0][0] == comptes[1][0], repetees(comptes[1][1])
