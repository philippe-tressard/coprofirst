"""Le registre d'un élément du Fil — UNE règle, `utils/registre_fil.registre_de` (#3169).

Elle était écrite quatre fois : le site (`estUrgent`, `estEpingle`), les apps iOS et
Android, et l'écran de hall (v3.129.0), qui divergeait sur deux points. La table de
vérité ci-dessous : une affaire urgente l'est jusqu'à sa clôture, suites comprises (#4339) ;
une affaire épinglée non close est au bandeau Épinglé (#3653).
"""

from __future__ import annotations

import pytest

from app.routers.flux.commun import registre_de_la_carte
from app.utils.registre_fil import registre_de

#: (actualité, priorité haute, close, épinglée) → registre.
TABLE = [
    #  Une actualité urgente l'est, épinglée ou non : le plus grave l'emporte.
    ((True, True, False, True), "urgent"),
    ((True, True, False, False), "urgent"),
    #  Une actualité épinglée, non urgente : le bandeau Épinglé.
    ((True, False, False, True), "epingle"),
    ((True, False, False, False), "fil"),
    #  Enrichi : une actualité close n'est plus urgente (le site comparait `resolu` sans accent).
    ((True, True, True, True), "epingle"),
    ((True, True, True, False), "fil"),
    #  Une affaire urgente l'est jusqu'à sa clôture, épinglée ou non (#4339).
    ((False, True, False, False), "urgent"),
    ((False, True, False, True), "urgent"),
    #  Une affaire épinglée non close : le bandeau Épinglé (#3653).
    ((False, False, False, True), "epingle"),
    ((False, False, False, False), "fil"),
    #  …close, elle retourne au fil : il n'y a plus rien à garder en vue.
    ((False, False, True, True), "fil"),
    ((False, True, True, False), "fil"),
    ((False, True, True, True), "fil"),
]


@pytest.mark.parametrize("entrees,attendu", TABLE)
def test_la_table_de_verite(entrees, attendu):
    actualite, priorite_haute, close, epingle = entrees
    assert (
        registre_de(
            actualite=actualite,
            priorite_haute=priorite_haute,
            close=close,
            epingle=epingle,
        )
        == attendu
    )


@pytest.mark.parametrize(
    "type_carte,affaire,attendu",
    [
        ("ticket_ouvert", {"priorite": "haute", "close": False}, "urgent"),
        #  Une suite n'éteint pas l'urgence (#4339) ; la clôture, si.
        ("ticket_mis_a_jour", {"priorite": "haute", "close": False}, "urgent"),
        ("ticket_resolu", {"priorite": "haute", "close": True}, "fil"),
        ("ticket_mis_a_jour", {"priorite": "normale", "close": False}, "fil"),
        ("publication", {"priorite": "normale", "close": False, "epingle": True}, "epingle"),
        ("publication", {"priorite": "haute", "close": False, "epingle": True}, "urgent"),
        ("ticket_ouvert", {"priorite": "normale", "epingle": True}, "epingle"),
        #  Le cas signalé le 16/12/2026 (#3653) : urgente, épinglée, déjà suivie.
        ("ticket_mis_a_jour", {"priorite": "haute", "close": False, "epingle": True}, "urgent"),
        ("ticket_mis_a_jour", {"priorite": "normale", "epingle": True}, "epingle"),
        ("ticket_resolu", {"priorite": "normale", "close": True, "epingle": True}, "fil"),
    ],
)
def test_la_carte_du_fil_lit_la_regle(type_carte, affaire, attendu):
    assert registre_de_la_carte(type_carte, {"affaire": affaire}) == attendu


def test_une_carte_sans_affaire_est_au_fil():
    assert registre_de_la_carte("sondage_ouvert", {}) == "fil"
    assert registre_de_la_carte("publication", {"affaire": "illisible"}) == "fil"
