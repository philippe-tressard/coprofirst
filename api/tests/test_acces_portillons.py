"""Un Vigik actif ouvre ses bâtiments ET les portillons (arbitré le 17/12/2026).

> « L'accès des badges Actif doit avoir en plus d'un ou plusieurs bâtiments, les
>   Portillons » — badges existants compris, télécommandes exclues ; « Copropriété
>   entière » : « plutôt mettre tous les bâtiments et portillons (c'est plus explicite) ».

Ce fichier tient les trois faces de la règle :

* la fonction PURE (`codes_complets`) ;
* les ÉCRITURES : la création, la correction (un badge qui redevient actif), le
  portillon ajouté aux fixes ;
* ce qu'elles ne touchent pas : une télécommande, un badge perdu, un accès inconnu.

L'arbre d'essai est celui de `aides_arbre_acces.py` : aucun code du seed réel.

La migration 0364, qui a rattrapé le parc déjà enregistré, est livrée (v3.155.12) :
son test est retiré, elle ne se rejoue plus (#3439, #3691).
"""

from __future__ import annotations

import json

import pytest

from app.models.acces import StatutAcces, Telecommande, Vigik
from app.models.perimetre import Perimetre
from app.utils.acces_choix import codes_complets, completer_acces, fixer_acces
from app.utils.acces_gestes import _acces_json
from app.utils.perimetres import invalider_cache
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_arbre_acces import PORTAILS, PORTILLONS, fixture_arbre_dessai  # noqa: F401 — la fixture

TOUS = ["copro:b1", "copro:b2"]


#: (codes enregistrés, codes complets) — racine « r », bâtiments b1 b2, portillon p.
CAS = [
    (["b2"], ["b2", "p"]),
    (["b1", "b2"], ["b1", "b2", "p"]),
    (["r"], ["b1", "b2", "p"]),
    (["r", "p"], ["b1", "b2", "p"]),
    (["p", "b2"], ["b2", "p"]),  # l'ordre de l'écran : bâtiments, puis portillons
    (["b2", "p"], ["b2", "p"]),  # déjà complet : inchangé
    (["p"], ["p"]),  # portillons seuls : aucun bâtiment décidé, rien n'est ajouté
    ([], []),  # « on ne sait pas » (#953)
    (["b1", "inconnu"], ["b1", "p", "inconnu"]),  # un code hors liste garde sa place, à la fin
]


@pytest.mark.parametrize("codes,attendus", CAS)
def test_la_regle_complete_les_batiments_par_les_portillons(codes, attendus):
    assert codes_complets(codes, "r", ["b1", "b2"], ["p"]) == attendus


def test_cas_zero_sans_batiment_dans_l_arbre_la_racine_reste():
    assert codes_complets(["r"], "r", [], ["p"]) == ["r"]
    assert codes_complets(["b1"], "r", ["b1"], []) == ["b1"]  # aucun portillon configuré


def test_la_creation_complete_un_acces_saisi_ou_deduit(arbre_dessai):
    session, _ = arbre_dessai
    #  « Copropriété entière » saisie : tous les bâtiments, puis les portillons.
    assert json.loads(_acces_json(session, VIGIK, ["copro:tout"], None, None)) == [
        *TOUS,
        *PORTILLONS,
    ]
    assert json.loads(_acces_json(session, VIGIK, ["copro:b2"], None, None)) == [
        "copro:b2",
        *PORTILLONS,
    ]
    #  Une liste vide reste « on ne sait pas ».
    assert _acces_json(session, VIGIK, [], None, None) is None


def test_ni_telecommande_ni_badge_perdu_ne_sont_completes(arbre_dessai):
    session, _ = arbre_dessai
    assert json.loads(_acces_json(session, TELECOMMANDE, PORTAILS[:1], None, None)) == PORTAILS[:1]
    perdu = _acces_json(session, VIGIK, ["copro:b1"], None, None, StatutAcces.perdu)
    assert json.loads(perdu) == ["copro:b1"]
    #  … et il les reçoit en redevenant actif : la correction complète après tout.
    assert json.loads(completer_acces(session, VIGIK, perdu, StatutAcces.actif)) == [
        "copro:b1",
        *PORTILLONS,
    ]


def test_un_portillon_devenu_fixe_s_ajoute_aux_vigik_actifs(arbre_dessai):
    session, _ = arbre_dessai
    dehors = session.exec(Perimetre.__table__.select().where(Perimetre.code == "dehors")).first()
    session.add(Perimetre(code="dehors:second", libelle="Second portillon", parent_id=dehors.id))
    actif = Vigik(code="PA1", perimetre_cible='["copro:b1"]')
    perdu = Vigik(code="PA2", perimetre_cible='["copro:b1"]', statut=StatutAcces.perdu)
    tc = Telecommande(code="PA3", perimetre_cible=json.dumps(PORTAILS))
    session.add_all([actif, perdu, tc])
    session.commit()
    invalider_cache()

    fixer_acces(session, "dehors:second", ["vigik"])
    session.commit()

    for objet in (actif, perdu, tc):
        session.refresh(objet)
    assert json.loads(actif.perimetre_cible) == ["copro:b1", *PORTILLONS, "dehors:second"]
    assert json.loads(perdu.perimetre_cible) == ["copro:b1"]
    assert json.loads(tc.perimetre_cible) == PORTAILS
    for objet in (actif, perdu, tc):
        session.delete(objet)
    session.commit()


#  ── L'exception décidée par le conseil (18/12/2026) ─────────────────────────


def test_une_exception_du_conseil_n_est_pas_completee(arbre_dessai):
    """Le conseil retire les portillons d'un badge : l'enregistrement ne les rend pas."""
    session, _ = arbre_dessai
    assert json.loads(_acces_json(session, VIGIK, ["copro:b1"], None, None, exception=True)) == [
        "copro:b1"
    ]
    assert json.loads(
        completer_acces(session, VIGIK, '["copro:b1"]', StatutAcces.actif, exception=True)
    ) == ["copro:b1"]


def test_un_portillon_devenu_fixe_ne_touche_pas_une_exception(arbre_dessai):
    session, _ = arbre_dessai
    dehors = session.exec(Perimetre.__table__.select().where(Perimetre.code == "dehors")).first()
    session.add(Perimetre(code="dehors:tiers", libelle="Troisième portillon", parent_id=dehors.id))
    exception = Vigik(code="EX1", perimetre_cible='["copro:b1"]', exception_cs=True)
    session.add(exception)
    session.commit()
    invalider_cache()

    fixer_acces(session, "dehors:tiers", ["vigik"])
    session.commit()

    session.refresh(exception)
    assert json.loads(exception.perimetre_cible) == ["copro:b1"]
    session.delete(exception)
    session.commit()
