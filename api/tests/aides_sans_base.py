"""Les tests qui se passent de base se jouent aussi au poste (#4214).

Le rejeu confie pytest à la CI de la PR (#2571) et ne joue que les balayages, qui lisent le
dépôt. Or des milliers d'autres tests ne touchent aucune base — une règle pure, le schéma de
l'API, un gabarit de courriel : ils tournent au poste en une vingtaine de secondes, et leur
rouge n'arrivait qu'après 13 min de CI.

Module d'EXTENSION, chargé par `scripts/ci/balayages.sh` au poste seulement
(`-p tests.aides_sans_base`). Il ANTICIPE la suite, il n'en retire rien : la CI joue
toujours chacun de ces tests, avec sa base.

- Il marque `sans_base` les tests dont la base ne se déduit pas
  (`aides_balayages.fonctions_qui_prennent_la_base`), balayages exceptés.
- La déduction se trompe pour un sur quinze : la base se demande parfois par un chemin
  qu'elle ne suit pas. Un tel test la DEMANDE pendant qu'il joue ; son échec ne dit alors
  rien du lot, et il est rendu à la suite de la CI (« sauté »). Un test qui échoue sans
  avoir demandé la base échoue pour de bon.
"""

from __future__ import annotations

import ast
import functools
import pathlib

import pytest

from tests.aides_balayages import (
    declare_avec_base,
    declares_avec_base,
    fonctions_qui_prennent_la_base,
)
from tests.aides_processus import SERVEUR_INJOIGNABLE

#: Le module des mesures de durée.
DUREES = "tests.aides_durees"

#: La raison d'un test rendu à la suite ; `aides_rejeu` ne le compte pas parmi les sauts.
RENDU = "demande la base : joué par la suite de la CI"

#: Ce que dit un échec faute de serveur : `aides_base.url_des_tests`, et la connexion du
#: moteur de l'application — l'échec d'une fixture partagée se répète sans nouvelle demande.
SANS_SERVEUR = ("TESTS_BASE_URL absent", f"port {SERVEUR_INJOIGNABLE.rpartition(':')[2]} failed")


class _Demande:
    """La base a-t-elle été demandée depuis le début du test ?"""

    faite = False


def juge_une_duree(arbre: ast.Module) -> bool:
    """PURE. Le module mesure-t-il un temps de calcul (`aides_durees`) ? Il reste à la CI :
    au poste, tous les cœurs sont pris, et la mesure y dirait la charge, pas le code."""
    return any(isinstance(n, ast.ImportFrom) and n.module == DUREES for n in ast.walk(arbre))


def sans_base(arbre: ast.Module) -> set[str]:
    """PURE. Les tests du module que rien ne mène à la base."""
    if declare_avec_base(arbre) or juge_une_duree(arbre):
        return set()
    pris = fonctions_qui_prennent_la_base(arbre) | declares_avec_base(arbre)
    return {
        n.name
        for n in arbre.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and n.name.lower().startswith("test")
        and n.name not in pris
    }


@functools.cache
def _du_fichier(chemin: str) -> set[str]:
    return sans_base(ast.parse(pathlib.Path(chemin).read_text(encoding="utf-8")))


def rendu_a_la_suite(echoue: bool, demandee: bool, texte: str) -> bool:
    """PURE. L'échec vient-il de l'absence de base, et non du lot ?"""
    return echoue and (demandee or any(dit in texte for dit in SANS_SERVEUR))


def pytest_configure() -> None:
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    @event.listens_for(Engine, "do_connect")
    def _noter(*_):
        _Demande.faite = True


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items) -> None:
    for item in items:
        if not str(item.path).endswith(".py"):
            continue
        nom = item.cls.__name__ if getattr(item, "cls", None) else getattr(item, "originalname", "")
        if nom in _du_fichier(str(item.path)):
            item.add_marker(pytest.mark.sans_base)


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup() -> None:
    _Demande.faite = False


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item):
    rapport = (yield).get_result()
    if item.get_closest_marker("sans_base") is None or item.get_closest_marker("balayage"):
        return  # un balayage qui demande la base se déclare `avec_base` : il échoue
    if rendu_a_la_suite(rapport.failed, _Demande.faite, str(rapport.longrepr)):
        rapport.outcome = "skipped"
        rapport.longrepr = (str(item.path), 0, f"Skipped: {RENDU}")
