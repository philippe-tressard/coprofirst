"""Ce que la lecture IA de l'état descriptif sert au conseil ne porte aucun nom.

Décision de Philippe du 14/12/2026 : les données que l'assistant extrait du règlement
(lots, nature, tantièmes, page source) sont lisibles par le conseil syndical, qui ouvre
l'atelier (`routers/lots_etat_descriptif`, `require_cs_or_admin`) — à condition
qu'elles ne portent aucun nom de personne. Ce test tient la condition sur le contrat de
la réponse : un champ qui nommerait une personne (propriétaire, notaire, partie…)
dans la réponse de l'atelier le fait échouer, quel que soit le modèle imbriqué qui
l'ajoute.
"""

from __future__ import annotations

import re

import pytest

from app.main import app

#: Les routes de l'atelier qui servent l'état lu : la lecture IA le rend aussitôt,
#: l'écran le relit ensuite par le GET jusqu'à l'issue.
ROUTES = (
    ("/lots/admin/etat-descriptif/lire-reglement", "post", "202"),
    ("/lots/admin/etat-descriptif", "get", "200"),
)

#: Un mot de champ qui désigne une personne ou de quoi la joindre.
MOTS_DE_NOM = frozenset(
    {
        "nom",
        "noms",
        "prenom",
        "prenoms",
        "notaire",
        "notaires",
        "partie",
        "parties",
        "proprietaire",
        "proprietaires",
        "coproprietaire",
        "coproprietaires",
        "titulaire",
        "titulaires",
        "acquereur",
        "vendeur",
        "personne",
        "personnes",
        "email",
        "courriel",
        "telephone",
    }
)


def _schema(ref: str, composants: dict) -> dict:
    return composants[ref.rsplit("/", 1)[-1]]


def champs_de(schema: dict, composants: dict, vus: set[str] | None = None) -> set[str]:
    """Les noms de tous les champs que le schéma sert, modèles imbriqués compris."""
    vus = set() if vus is None else vus
    if "$ref" in schema:
        nom = schema["$ref"].rsplit("/", 1)[-1]
        if nom in vus:
            return set()
        vus.add(nom)
        return champs_de(_schema(schema["$ref"], composants), composants, vus)
    champs: set[str] = set()
    for cle in ("anyOf", "oneOf", "allOf"):
        for sous in schema.get(cle, []):
            champs |= champs_de(sous, composants, vus)
    if "items" in schema:
        champs |= champs_de(schema["items"], composants, vus)
    if isinstance(schema.get("additionalProperties"), dict):
        champs |= champs_de(schema["additionalProperties"], composants, vus)
    for nom, sous in schema.get("properties", {}).items():
        champs.add(nom)
        champs |= champs_de(sous, composants, vus)
    return champs


def nomme_une_personne(champ: str) -> bool:
    return any(mot in MOTS_DE_NOM for mot in re.split(r"[_\W]+", champ.lower()))


def test_le_detecteur_reconnait_un_champ_de_nom():
    """Le contrôle lui-même : sans lui, un détecteur muet rendrait le test vert."""
    assert nomme_une_personne("nom_proprietaire")
    assert nomme_une_personne("notaire")
    assert nomme_une_personne("prenom")
    assert not nomme_une_personne("nature_libelle")
    assert not nomme_une_personne("denominateur")


@pytest.mark.parametrize(("chemin", "methode", "code"), ROUTES)
def test_la_reponse_de_l_atelier_ne_porte_aucun_champ_de_nom(chemin, methode, code):
    contrat = app.openapi()
    composants = contrat["components"]["schemas"]
    reponse = contrat["paths"][chemin][methode]["responses"][code]
    schema = reponse["content"]["application/json"]["schema"]
    champs = champs_de(schema, composants)
    #  Le cas zéro : un schéma illisible ne rendrait aucun champ, donc aucun nom.
    assert {"lignes", "quotes", "nature", "source", "cles"} <= champs, sorted(champs)
    fautifs = sorted(c for c in champs if nomme_une_personne(c))
    assert not fautifs, (
        f"{methode.upper()} {chemin} servirait au conseil un champ qui nomme une "
        f"personne : {fautifs}. Décision du 14/12/2026 : l'état descriptif lu ne porte "
        "aucun nom (`routers/lots_etat_descriptif`)."
    )
