"""Les tests qui lisent la version du produit (#4215).

Une MEP ne rejoue pas la suite que son lot vient de passer : seul le numéro de version a
changé entre les deux (`scripts/ci/arbre_du_lot.py`). Ce qui LIT ce numéro peut pourtant
rendre un autre verdict ; ces tests-là jouent donc à chaque MEP, à part
(`postgresql.yml`, job « Tests qui lisent la version »).

Reconnus à ce qu'ils NOMMENT, jamais par une liste : un module qui écrit le chemin de l'un
des deux fichiers de version dans une chaîne de son code — hors commentaires et docstrings —,
ou qui importe une aide des tests qui le fait, de proche en proche. C'est plus large que les
vrais lecteurs, exprès : un test de trop coûte une seconde, un test manqué est un faux vert.

Les balayages n'en sont pas : le job des contrôles Python les rejoue tous à chaque MEP.
"""

from __future__ import annotations

import ast
import functools
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent
FICHIERS = ("package.json", "package-lock.json")


def _docstrings(arbre: ast.Module) -> set[int]:
    porteurs = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return {
        id(n.body[0].value)
        for n in ast.walk(arbre)
        if isinstance(n, porteurs) and n.body and isinstance(n.body[0], ast.Expr)
    }


def nomme_la_version(arbre: ast.Module) -> bool:
    """PURE. Une chaîne du CODE nomme-t-elle un des deux fichiers de version ?"""
    prose = _docstrings(arbre)
    return any(
        isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in prose
        and any(f in n.value for f in FICHIERS)
        for n in ast.walk(arbre)
    )


def aides_importees(arbre: ast.Module) -> set[str]:
    """PURE. Les modules de `tests` qu'il importe, où que l'import soit écrit."""
    noms = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] == "tests":
            suite = n.module.split(".")[1:]
            noms |= {suite[0]} if suite else {a.name for a in n.names}
        elif isinstance(n, ast.Import):
            noms |= {a.name.split(".")[1] for a in n.names if a.name.startswith("tests.")}
    return noms


@functools.cache
def _arbre(chemin: pathlib.Path) -> ast.Module:
    return ast.parse(chemin.read_text(encoding="utf-8"))


@functools.cache
def lit_la_version(chemin: pathlib.Path) -> bool:
    a_lire, vus = [chemin], set()
    while a_lire:
        module = a_lire.pop()
        #  `conftest` est importé par tous : il ne dit rien de ce que LE test lit.
        if module in vus or module.stem == "conftest" or not module.is_file():
            continue
        vus.add(module)
        if nomme_la_version(_arbre(module)):
            return True
        a_lire += [TESTS / f"{nom}.py" for nom in aides_importees(_arbre(module))]
    return False


def marquer(items, marque) -> None:
    """Pose `marque` sur les tests qui lisent la version, balayages exceptés."""
    for item in items:
        chemin = pathlib.Path(str(item.path))
        if item.get_closest_marker("balayage") or chemin.suffix != ".py":
            continue
        if lit_la_version(chemin):
            item.add_marker(marque)
