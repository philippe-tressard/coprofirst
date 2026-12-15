"""Le repli « Bât. N » d'un périmètre sans nœud dans la langue du lecteur (#3528).

Un contenu peut citer un périmètre dont le nœud a été supprimé depuis, ou qu'aucun arbre ne
porte encore : `perimetre_label_un` le nomme alors par la convention `bat:N` — « Bât. 5 ».
Ce repli est un texte du CODE : il suit la langue de la requête (« Block 5 », le terme
`batiment` du glossaire, celui de `libelle_batiment`). Un libellé de l'arbre, lui, est une
donnée que l'administration écrit (Admin › Copropriété › Périmètres) : il reste tel qu'écrit,
dans toutes les langues (règle de #3518).

Le contrôle passe par HTTP là où la langue voyage de la requête à la réponse : l'aperçu
d'une saisie (`POST /perimetres/libelle`), la carte d'une affaire (`GET /tickets/{id}`) et
le fil (`GET /flux`), la Suite qui précise un lieu (`GET /tickets/{id}/evolutions`). En français, le texte servi est celui d'avant, au caractère près.
"""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, TicketEvolution
from app.utils import perimetres as P
from app.utils.acces_perimetre import code_batiment
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_suivi import affaire_ouverte

#: Un bâtiment qu'aucun arbre ne porte : le nœud supprimé, ou jamais créé.
ORPHELIN = "bat:99"
REPLI = {"fr": "Bât. 99", "en": "Block 99"}


# ── 1. La règle ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_repli_d_un_batiment_sans_noeud_suit_la_langue(batiments, langue):
    assert P.perimetre_label_un(ORPHELIN, langue) == REPLI[langue]
    assert P.perimetre_label([ORPHELIN], langue) == REPLI[langue]
    assert P.perimetre_badge([ORPHELIN], langue) == REPLI[langue]


def test_le_repli_francais_est_celui_d_avant(batiments):
    """La casse du préfixe n'est pas lue, le suffixe est rendu tel quel — même vide."""
    assert P.perimetre_label_un("BAT:7", "fr") == "Bât. 7"
    assert P.perimetre_label_un("bat:", "fr") == "Bât. "
    assert P.perimetre_label_un("BAT:7", "en") == "Block 7"


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_un_code_inconnu_hors_convention_reste_brut(batiments, langue):
    assert P.perimetre_label_un("inconnu/x", langue) == "inconnu/x"


def test_un_libelle_de_l_arbre_reste_tel_qu_ecrit(batiments):
    """Le libellé d'un nœud est une donnée : l'anglais lit ce que le français lit."""
    code = code_batiment(batiments[0])
    francais = P.perimetre_label_un(code, "fr")
    assert francais and not francais.startswith("Block")
    assert P.perimetre_label_un(code, "en") == francais
    assert P.perimetre_label([code, ORPHELIN], "en").count("Block 99") == 1
    assert francais in P.perimetre_label([code, ORPHELIN], "en")


# ── 2. Servi par HTTP ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_l_apercu_d_une_saisie_dit_le_repli_dans_la_langue(moteur, langue):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.post("/perimetres/libelle", json={"codes": [ORPHELIN]})
    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"libelle": REPLI[langue], "badge": REPLI[langue]}


def _affaire_orpheline(moteur) -> int:
    return affaire_ouverte(moteur, "Porte du hall", perimetre_cible=json.dumps([ORPHELIN]))


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_la_carte_d_une_affaire_dit_le_repli_dans_la_langue(moteur, langue):
    ident = _affaire_orpheline(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get(f"/tickets/{ident}")
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["perimetre_libelle"] == REPLI[langue]


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_fil_dit_le_repli_dans_la_langue(moteur, langue):
    ident = _affaire_orpheline(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get("/flux")
    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    items = corps["items"] if isinstance(corps, dict) else corps
    libelles = [
        (i.get("meta") or {}).get("perimetre_libelle")
        for i in items
        if (i.get("meta") or {}).get("perimetre_codes") == [ORPHELIN]
    ]
    assert libelles, f"l'affaire {ident} manque au fil"
    assert set(libelles) == {REPLI[langue]}


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_la_suite_qui_precise_le_lieu_dit_le_repli_dans_la_langue(moteur, langue):
    """`perimetre_precise_libelle`, champ calculé de `TicketEvolutionRead` : il lit la
    langue que la lecture lui donne (`dans_la_langue`)."""
    ident = _affaire_orpheline(moteur)
    with Session(moteur) as s:
        s.add(
            TicketEvolution(
                ticket_id=ident,
                type="suite",
                contenu="Lieu précisé",
                perimetre_cible=json.dumps([ORPHELIN]),
            )
        )
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get(f"/tickets/{ident}/evolutions")
    assert reponse.status_code == 200, reponse.text
    precises = [e["perimetre_precise_libelle"] for e in reponse.json() if e["perimetre_cible"]]
    assert precises == [REPLI[langue]]
