"""Un Vigik actif ouvre ses bâtiments ET les portillons (arbitré le 17/12/2026).

> « L'accès des badges Actif doit avoir en plus d'un ou plusieurs bâtiments, les
>   Portillons » — badges existants compris, télécommandes exclues ; « Copropriété
>   entière » : « plutôt mettre tous les bâtiments et portillons (c'est plus explicite) ».

Ce fichier tient les trois faces de la règle :

* la fonction PURE (`codes_complets`) et sa copie dans la migration 0364, sur les
  mêmes cas — la migration ne peut pas importer le code de l'application ;
* les ÉCRITURES : la création, la correction (un badge qui redevient actif), le
  portillon ajouté aux fixes, la migration sur un parc déjà enregistré ;
* ce qu'elles ne touchent pas : une télécommande, un badge perdu, un accès inconnu.

L'arbre d'essai est celui de `test_acces_choix.py` : aucun code du seed réel.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
from types import SimpleNamespace

import pytest

from app.models.acces import StatutAcces, Telecommande, Vigik
from app.models.perimetre import Perimetre
from app.utils.acces_choix import codes_complets, completer_acces, fixer_acces
from app.utils.acces_gestes import _acces_json
from app.utils.perimetres import invalider_cache
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.test_acces_choix import PORTAILS, PORTILLONS, arbre_dessai  # noqa: F401

TOUS = ["copro:b1", "copro:b2"]

_MIGRATION = (
    pathlib.Path(__file__).resolve().parents[1] / "alembic/versions/0364_vigik_actifs_portillons.py"
)


def _migration():
    spec = importlib.util.spec_from_file_location("migration_0364", _MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
def test_la_regle_et_sa_copie_dans_la_migration_disent_la_meme_chose(codes, attendus):
    args = (codes, "r", ["b1", "b2"], ["p"])
    assert codes_complets(*args) == attendus
    assert _migration()._codes_complets(*args) == attendus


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


def test_la_migration_rattrape_le_parc_deja_enregistre(arbre_dessai):
    session, _ = arbre_dessai
    badges = {
        "M1": Vigik(code="M1", perimetre_cible='["copro:b2"]'),
        "M2": Vigik(code="M2", perimetre_cible='["copro:tout"]'),
        "M3": Vigik(code="M3", perimetre_cible='["copro:b1"]', statut=StatutAcces.perdu),
        "M4": Vigik(code="M4", perimetre_cible=None),
        "M5": Vigik(code="M5", perimetre_cible="[]"),
    }
    tc = Telecommande(code="M6", perimetre_cible=json.dumps(PORTAILS[:1]))
    session.add_all([*badges.values(), tc])
    session.commit()

    migration = _migration()
    migration.op = SimpleNamespace(get_bind=session.connection)
    migration.upgrade()
    session.commit()

    for objet in (*badges.values(), tc):
        session.refresh(objet)
    lus = {code: b.perimetre_cible for code, b in badges.items()}
    assert json.loads(lus["M1"]) == ["copro:b2", *PORTILLONS]
    assert json.loads(lus["M2"]) == [*TOUS, *PORTILLONS]
    assert json.loads(lus["M3"]) == ["copro:b1"]  # perdu : son histoire reste
    assert lus["M4"] is None and lus["M5"] == "[]"  # « on ne sait pas »
    assert json.loads(tc.perimetre_cible) == PORTAILS[:1]
    for objet in (*badges.values(), tc):
        session.delete(objet)
    session.commit()
