"""Le registre d'un élément du Fil — UNE règle, `utils/registre_fil.registre_de` (#3169).

Elle était écrite quatre fois : le site (`estUrgent`, `estEpingle`), les apps iOS et
Android, et l'écran de hall (v3.129.0), qui divergeait sur deux points. La table de
vérité ci-dessous est celle des trois clients (règle majoritaire), enrichie d'un cas :
une affaire close n'est jamais urgente. La concordance du Fil et de l'écran de hall pour
un même objet vit dans `test_ecrans_fil.py`, qui fabrique ces objets.
"""

from __future__ import annotations

import pytest

from app.routers.flux import tickets as cartes_affaires
from app.routers.flux.commun import registre_de_la_carte
from app.utils.registre_fil import TYPES_DE_SUITE, registre_de

#: (actualité, priorité haute, close, épinglée, sans suite) → registre.
TABLE = [
    #  Une actualité urgente l'est, épinglée ou non : le plus grave l'emporte.
    ((True, True, False, True, False), "urgent"),
    ((True, True, False, False, False), "urgent"),
    #  Une actualité épinglée, non urgente : le bandeau Épinglé.
    ((True, False, False, True, False), "epingle"),
    ((True, False, False, False, False), "fil"),
    #  Enrichi : une actualité close n'est plus urgente (le site comparait `resolu` sans accent).
    ((True, True, True, True, False), "epingle"),
    #  Une affaire urgente SANS SUITE — la carte « Nouvelle affaire » du Fil.
    ((False, True, False, False, True), "urgent"),
    #  …une suite (réponse, commentaire, changement d'état) la fait sortir du bandeau.
    ((False, True, False, False, False), "fil"),
    #  Une affaire suivie épinglée reste au fil : seule l'actualité porte l'épingle au Fil.
    ((False, False, False, True, True), "fil"),
    ((False, True, True, False, True), "fil"),
]


@pytest.mark.parametrize("entrees,attendu", TABLE)
def test_la_table_de_verite(entrees, attendu):
    actualite, priorite_haute, close, epingle, sans_suite = entrees
    assert (
        registre_de(
            actualite=actualite,
            priorite_haute=priorite_haute,
            close=close,
            epingle=epingle,
            sans_suite=sans_suite,
        )
        == attendu
    )


def test_une_suite_est_ce_que_le_fil_compte_comme_telle():
    """`TYPES_DE_SUITE` est ce que le collecteur des affaires lit : `etat` et `_MISES_A_JOUR`."""
    assert set(TYPES_DE_SUITE) == {"etat"} | {t for t, *_ in cartes_affaires._MISES_A_JOUR}


@pytest.mark.parametrize(
    "type_carte,affaire,attendu",
    [
        ("ticket_ouvert", {"priorite": "haute", "close": False}, "urgent"),
        ("ticket_mis_a_jour", {"priorite": "haute", "close": False}, "fil"),
        ("publication", {"priorite": "normale", "close": False, "epingle": True}, "epingle"),
        ("publication", {"priorite": "haute", "close": False, "epingle": True}, "urgent"),
        ("ticket_ouvert", {"priorite": "normale", "epingle": True}, "fil"),
    ],
)
def test_la_carte_du_fil_lit_la_regle(type_carte, affaire, attendu):
    assert registre_de_la_carte(type_carte, {"affaire": affaire}) == attendu


def test_une_carte_sans_affaire_est_au_fil():
    assert registre_de_la_carte("sondage_ouvert", {}) == "fil"
    assert registre_de_la_carte("publication", {"affaire": "illisible"}) == "fil"
