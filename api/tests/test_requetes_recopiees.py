"""Une requête qui dit une notion s'écrit une fois (#3432, `standards/02` §1 ter).

`test_copies_de_code_api.py` lit les corps de fonction et les phrases : une requête
recopiée lui échappe, car elle n'est qu'une expression au milieu d'un corps qui fait
autre chose. Le 13/12/2026, « le fil de cette affaire, dans l'ordre » s'écrivait neuf
fois dans sept fichiers, « le lien de ce compte à ce lot » six fois, « les comptes
ouverts » six fois — dix-sept formes en tout. Aucune ne divergeait encore : c'est le
prochain changement de règle (un tri, un fait masqué) qui aurait dû être porté neuf fois.

Le relevé : chaque `select(Modele)…where(…)` de `app/`, la chaîne entière, une fois
EFFACÉS les noms locaux, leurs attributs et les littéraux. Une forme écrite trois fois,
dans deux modules au moins, est une notion sans porte : une fonction la porte, rangée avec
son modèle ou son utilitaire, et les sites l'appellent. Un `select(modele)` dont le modèle
est une variable n'est pas une notion : c'est l'aide générique qui le reçoit.

`REQUETES_ADMISES` reçoit une forme qui doit rester écrite à plusieurs endroits, avec sa
raison ; elle ne fait que baisser, et une admission qui ne se répète plus échoue.
"""

from __future__ import annotations

import ast
import collections
import copy
import pathlib

from tests.aides_sources import Module, modules_app

OCCURRENCES_MIN = 3

#: Les mots du langage des requêtes : ils disent ce que la requête fait, ils restent.
MOTS_SQL = frozenset(
    {"and_", "asc", "case", "col", "desc", "exists", "func", "literal", "not_", "null", "or_"}
)

#: Forme normalisée → pourquoi elle reste écrite à plusieurs endroits. Liste qui BAISSE.
REQUETES_ADMISES: dict[str, str] = {}


def _est_local(nom: str) -> bool:
    return nom not in MOTS_SQL and nom != "select" and not nom[:1].isupper()


class _Effacer(ast.NodeTransformer):
    """Les noms locaux, leurs attributs et les littéraux deviennent `_`."""

    def visit_Name(self, noeud: ast.Name) -> ast.AST:
        return ast.Name("_", ast.Load()) if _est_local(noeud.id) else noeud

    def visit_Attribute(self, noeud: ast.Attribute) -> ast.AST:
        base = noeud.value
        while isinstance(base, ast.Attribute):
            base = base.value
        if isinstance(base, ast.Name) and _est_local(base.id):
            return ast.Name("_", ast.Load())
        self.generic_visit(noeud)
        return noeud

    def visit_Constant(self, noeud: ast.Constant) -> ast.AST:
        return ast.Constant("_")


def _selection(noeud: ast.AST) -> ast.Call | None:
    """Le `select(…)` au pied d'une chaîne d'appels et d'attributs, s'il y en a un."""
    while True:
        if isinstance(noeud, ast.Call):
            if isinstance(noeud.func, ast.Name) and noeud.func.id == "select":
                return noeud
            if not isinstance(noeud.func, ast.Attribute):
                return None
            noeud = noeud.func.value
        elif isinstance(noeud, ast.Attribute):
            noeud = noeud.value
        else:
            return None


def formes_des_requetes(arbre: ast.AST) -> list[tuple[str, int]]:
    """(forme normalisée, ligne) de chaque requête filtrée d'un module. PURE."""
    chaines, internes = [], set()
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute):
            if _selection(noeud.func.value) is not None:
                chaines.append(noeud)
                internes.add(id(noeud.func.value))
    formes = []
    for chaine in chaines:
        if id(chaine) in internes:
            continue  # un maillon : la chaîne entière est relevée par son bout
        modeles = _selection(chaine).args
        if not modeles or not all(isinstance(m, ast.Name) and m.id[:1].isupper() for m in modeles):
            continue  # `select(modele)` : l'aide générique, pas une notion
        forme = ast.unparse(_Effacer().visit(copy.deepcopy(chaine)))
        if ".where(" in forme:
            formes.append((forme, chaine.lineno))
    return formes


def requetes_recopiees(modules) -> dict[str, list[str]]:
    """Forme → lieux (`module:ligne`), pour celles écrites trois fois dans deux modules. PURE."""
    lieux: dict[str, list[str]] = collections.defaultdict(list)
    for m in modules:
        for forme, ligne in formes_des_requetes(m.arbre):
            lieux[forme].append(f"{m.rel}:{ligne}")
    return {
        forme: sorted(ici)
        for forme, ici in lieux.items()
        if len(ici) >= OCCURRENCES_MIN and len({lieu.split(":")[0] for lieu in ici}) >= 2
    }


def _module(rel: str, source: str) -> Module:
    return Module(pathlib.Path(rel), rel, source)


def test_le_releve_voit_une_requete_recopiee_sous_d_autres_noms():
    a = _module(
        "a.py",
        "def f(s, t):\n"
        "    return s.exec(select(Evol).where(Evol.ticket_id == t.id).order_by(Evol.cree_le))\n"
        "def g(s, ticket_id):\n"
        "    return s.exec(select(Evol).where(Evol.ticket_id == ticket_id).order_by(Evol.cree_le))\n",
    )
    b = _module(
        "b.py",
        "def h(session, x):\n"
        "    return session.exec(select(Evol).where(Evol.ticket_id == x).order_by(Evol.cree_le))\n"
        "def generique(session, modele, x):\n"
        "    return session.exec(select(modele).where(modele.id == x))\n"
        "def seul(session):\n"
        "    return session.exec(select(Autre).where(Autre.actif == True))\n",
    )
    assert requetes_recopiees([a, b]) == {
        "select(Evol).where(Evol.ticket_id == _).order_by(Evol.cree_le)": [
            "a.py:2",
            "a.py:4",
            "b.py:2",
        ]
    }
    #  Trois fois dans UN module : une affaire de ce module, pas une notion partagée.
    assert requetes_recopiees([a, _module("c.py", "x = 1\n")]) == {}


def test_aucune_requete_recopiee_sans_porte():
    recopiees = requetes_recopiees(modules_app(minimum=100))
    neuves = {f: ici for f, ici in recopiees.items() if f not in REQUETES_ADMISES}
    assert not neuves, (
        "Requête(s) écrite(s) trois fois dans plusieurs modules de `app/` — une fonction la "
        "porte, rangée avec son modèle ou son utilitaire (#3432) :\n"
        + "\n".join(f"  • {f}\n      {', '.join(ici)}" for f, ici in sorted(neuves.items()))
    )
    perimees = sorted(set(REQUETES_ADMISES) - set(recopiees))
    assert not perimees, f"requête admise qui ne se répète plus — la retirer : {perimees}"
