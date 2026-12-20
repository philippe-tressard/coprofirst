"""Les contacts d'un prestataire servis AVEC leur `nom_affiche` (#3789).

## Ce qui est arrivé (20/12/2026)

`lire_prestataires` affectait `data.contacts = json.loads(p.contacts_json)` sur un
`PrestataireRead` déjà construit. Pydantic ne revalide pas une affectation : la liste
servie était faite de dictionnaires bruts, sans le champ calculé `nom_affiche` que le
contrat déclare REQUIS (`PrestataireContactLu`, #2633).

L'app iOS l'exige. Une seule fiche portant un contact faisait échouer le décodage de
toute la liste, et les trois onglets de Prestataires, chargés ensemble, affichaient
« La résidence n'a pas pu répondre » sur iPad. Le site, lui, perdait en silence le
nom du contact (`CartePrestataire` lit `c.nom_affiche`).

La classe — une valeur servie qui n'est pas le schéma déclaré — est tenue par
`pytest.ini` : l'avertissement de sérialisation de Pydantic y est une erreur.
"""

from __future__ import annotations

import json

from app.models.core import RoleUtilisateur
from app.models.prestataires import Prestataire
from tests.aides_base import poser
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

CONTACTS = [
    {
        "prenom": "Jean-Baptiste",
        "nom": "Fort",
        "fonction": "Technicien",
        "telephone": "01 99 00 00 13",
    },
    #  Sans prénom : le nom affiché tient quand même, sans espace en trop.
    {"nom": "Fort", "telephone": "01 99 00 00 14"},
    #  Sans nom ni prénom : `''`, jamais absent ni `None`.
    {"fonction": "Astreinte", "telephone": "01 99 00 00 15"},
]


def test_chaque_contact_servi_porte_son_nom_affiche(moteur):
    poser(
        moteur,
        Prestataire(
            nom="Ascenseurs Exemple",
            specialite="ascenseur",
            contacts_json=json.dumps(CONTACTS),
        ),
    )
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    servis = http.get("/prestataires").json()
    contacts = [c for p in servis for c in p["contacts"]]
    assert [c["nom_affiche"] for c in contacts] == ["Jean-Baptiste FORT", "FORT", ""]
    assert contacts[0]["telephone"] == "01 99 00 00 13"


def test_un_json_abime_en_base_ne_casse_pas_la_liste(moteur):
    poser(
        moteur,
        Prestataire(nom="Ascenseurs Durand", specialite="ascenseur", contacts_json="{pas du json"),
        Prestataire(nom="Ascenseurs Exemple", specialite="ascenseur", contacts_json='["un texte"]'),
    )
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    reponse = http.get("/prestataires")
    assert reponse.status_code == 200
    assert [p["contacts"] for p in reponse.json()] == [[], []]
