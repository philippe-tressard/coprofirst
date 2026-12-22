"""Relever ce qui touche la base DANS le fil de la boucle d'événements (#3481, #3897).

L'API sert d'un seul processus : ce qui s'exécute dans le fil de la boucle fige toutes
les requêtes le temps de son aller-retour avec PostgreSQL — et, si la connexion manque,
le temps de l'attendre (`app/boucle`). `run_in_threadpool` l'exécute dans un fil du
pool, où aucune boucle ne tourne : c'est ce que `boucle.dans_le_fil` distingue.

Deux relevés :

- **`sql_sur_la_boucle`**, à la demande d'un test : les instructions SQL d'une
  coroutine jouée seule (#3481) ;
- **`rien_sur_la_boucle`**, sur TOUTE la suite (fixture autouse, #3897) : chaque test
  échoue si une requête qu'il a fait servir a, dans le fil de la boucle, pris une
  connexion, émis une instruction, ou consulté une valeur relue en base
  (`utils/cache_relu`). Ce dernier relevé ne dépend ni de la fraîcheur du cache ni de
  l'occupation du pool : le 22/12/2026, le défaut ne lisait la base qu'une fois toutes
  les trente secondes, et aucun test ne tombait dessus.
"""

from __future__ import annotations

import traceback
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

_APPLICATION = str(Path(__file__).resolve().parent.parent / "app") + "/"


@contextmanager
def sql_sur_la_boucle(moteur=Engine):
    """Les instructions émises DANS le fil de la boucle, pendant le bloc — sur ce moteur,
    ou sur tous (`Engine`, le défaut : le registre a le sien)."""
    from app import boucle

    vues: list[str] = []

    def _noter(_conn, _curseur, instruction, *_args):
        if boucle.dans_le_fil():  # sinon un fil du pool, ou du code synchrone
            vues.append(" ".join(instruction.split())[:120])

    event.listen(moteur, "before_cursor_execute", _noter)
    try:
        yield vues
    finally:
        event.remove(moteur, "before_cursor_execute", _noter)


def exiger_aucune(vues: list[str]) -> None:
    """Le relevé de `sql_sur_la_boucle` est vide — sinon, les instructions vues."""
    assert not vues, f"{len(vues)} instruction(s) SQL sur la boucle :\n" + "\n".join(vues)


def jouer_hors_boucle(coroutine):
    """Joue la coroutine sur une boucle neuve, et rend son résultat ; échoue si elle a
    émis une instruction SQL dans le fil de la boucle."""
    import asyncio

    with sql_sur_la_boucle() as vues:
        rendu = asyncio.run(coroutine)
    exiger_aucune(vues)
    return rendu


# ── Sur toute la suite : ce qu'une requête SERVIE fait dans le fil de la boucle ──

#: Les fautes relevées depuis le dernier test, dans l'ordre : « quoi — d'où ».
_FAUTES: list[str] = []
_POSE: list[bool] = []


def _d_ou() -> str:
    """Les quatre derniers appels de l'application qui mènent ici, le plus proche d'abord."""
    appels = [a for a in traceback.extract_stack() if a.filename.startswith(_APPLICATION)]
    return " ← ".join(
        f"{a.filename[len(_APPLICATION) :]}:{a.lineno} {a.name}" for a in reversed(appels[-4:])
    )


def _surveiller() -> None:
    """Pose les trois relevés, une fois par processus.

    La question est celle de la production, `boucle.retient_le_service` : le fil de la
    boucle, pendant qu'une requête est servie. Les deux portes de la base la posent
    avant d'y toucher (`cache_relu.valeur`, `database.ReserveBornee`) ; l'enveloppe la
    relève donc à chaque consultation, que la valeur soit fraîche ou non. Les deux
    écouteurs voient le reste : une connexion prise sur un autre pool, une instruction
    émise sur une connexion déjà tenue.
    """
    if _POSE:
        return
    from sqlalchemy.pool import Pool

    from app import boucle

    question = boucle.retient_le_service

    def _prise(*_args) -> None:
        if question():
            _FAUTES.append(f"connexion prise — {_d_ou()}")

    def _instruction(_conn, _curseur, instruction, *_args) -> None:
        if question():
            _FAUTES.append(f"instruction SQL « {' '.join(instruction.split())[:80]} » — {_d_ou()}")

    def _demandee() -> bool:
        reponse = question()
        if reponse:
            _FAUTES.append(f"valeur relue en base consultée, ou connexion demandée — {_d_ou()}")
        return reponse

    event.listen(Pool, "checkout", _prise)
    event.listen(Engine, "before_cursor_execute", _instruction)
    boucle.retient_le_service = _demandee
    _POSE.append(True)


@contextmanager
def fautes_attendues():
    """Pour le test du garde-fou lui-même : le bloc DOIT fauter. Ses fautes lui sont
    rendues, et le test n'en répond pas."""
    _surveiller()
    avant = len(_FAUTES)
    relevees: list[str] = []
    try:
        yield relevees
    finally:
        relevees.extend(_FAUTES[avant:])
        del _FAUTES[avant:]


def au_fil_de_la_boucle(geste):
    """Joue `geste()` là où une requête le jouerait : dans le fil d'une boucle, pendant
    qu'elle sert — et rend son résultat. Pour éprouver les deux portes de la base ; les
    fautes que le geste provoque sont le sujet du test, il n'en répond pas."""
    import asyncio

    from app import boucle

    async def _servir():
        with boucle.requete_servie():
            return geste()

    with fautes_attendues():
        return asyncio.run(_servir())


@pytest.fixture(autouse=True)
def rien_sur_la_boucle():
    """🔒 Aucune requête servie par ce test n'a touché la base dans le fil de la boucle."""
    _surveiller()
    yield
    if not _FAUTES:
        return
    fautes = Counter(_FAUTES)
    _FAUTES.clear()
    pytest.fail(
        "Une requête a touché la base DANS LE FIL DE LA BOUCLE (#3897) — elle retient "
        "toutes les autres, et le site se fige si la connexion manque. Un champ calculé "
        "ne lit rien (`perimetres/servi.LieuxServis`) ; une coroutine confie la base à "
        "`run_in_threadpool` (`app/boucle`).\n"
        + "\n".join(f"  {n} × {faute}" for faute, n in fautes.most_common()),
        pytrace=False,
    )
