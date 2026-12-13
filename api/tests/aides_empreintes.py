"""L'empreinte d'une définition, aux noms locaux près (#3440, #3441).

`aides_sources.empreinte_du_corps` compare deux corps au texte près : `with
base_http() as m` et `with base_http() as moteur` y diffèrent, et cinquante-quatre
copies de la même fixture passaient ainsi le garde des copies. Ici, les noms LOCAUX
d'une fonction (paramètres, variables, cibles d'un `with` ou d'un `for`) sont
renommés dans l'ordre où ils apparaissent : deux corps qui ne diffèrent que par eux
ont la même empreinte. Les noms globaux (aides importées, modèles) restent : ils
disent ce que le corps fait.
"""

from __future__ import annotations

import ast
import copy

from tests.aides_sources import docstrings


def _locaux(fonction: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    """Les noms locaux d'une fonction, dans leur ordre d'apparition."""
    vus: dict[str, None] = {}
    a = fonction.args
    for arg in [*a.posonlyargs, *a.args, a.vararg, *a.kwonlyargs, a.kwarg]:
        if arg is not None:
            vus.setdefault(arg.arg, None)
    for noeud in ast.walk(fonction):
        if isinstance(noeud, ast.Name) and isinstance(noeud.ctx, ast.Store):
            vus.setdefault(noeud.id, None)
        elif isinstance(noeud, ast.arg) and noeud is not fonction:
            vus.setdefault(noeud.arg, None)
    return list(vus)


class _Renommer(ast.NodeTransformer):
    def __init__(self, table: dict[str, str]):
        self.table = table

    def visit_Name(self, noeud: ast.Name) -> ast.Name:
        noeud.id = self.table.get(noeud.id, noeud.id)
        return noeud

    def visit_arg(self, noeud: ast.arg) -> ast.arg:
        noeud.arg = self.table.get(noeud.arg, noeud.arg)
        noeud.annotation = None
        return noeud


def _sans_docstrings(noeud: ast.AST) -> ast.AST:
    exclues = docstrings(noeud)
    for parent in ast.walk(noeud):
        corps = getattr(parent, "body", None)
        if isinstance(corps, list):
            parent.body = [
                i for i in corps if not (isinstance(i, ast.Expr) and id(i.value) in exclues)
            ] or [ast.Pass()]
    return noeud


def _decorateur(noeud: ast.expr) -> ast.expr:
    """`@pytest.fixture` vaut `@pytest.fixture()`, et `name=` n'est qu'un nom : il
    n'entre pas plus dans l'empreinte que celui de la fonction."""
    if isinstance(noeud, ast.Call):
        noeud.keywords = [k for k in noeud.keywords if k.arg != "name"]
        if not noeud.args and not noeud.keywords:
            return noeud.func
    return noeud


def est_une_fixture(definition: ast.AST) -> bool:
    return any("fixture" in ast.unparse(d) for d in getattr(definition, "decorator_list", []))


def empreinte_normalisee(definition: ast.AST) -> str:
    """Signature, décorateurs et corps d'une fonction ou d'une classe, docstrings
    écartées, noms locaux renommés. Le NOM de la définition n'y entre pas. PURE."""
    noeud = _sans_docstrings(copy.deepcopy(definition))
    fonctions = [
        n for n in ast.walk(noeud) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    #  Les paramètres d'une fixture ou d'un test sont les fixtures qu'il demande :
    #  pytest les injecte PAR LEUR NOM, ils disent ce que fait la définition.
    injectes = (
        {a.arg for a in definition.args.args}
        if est_une_fixture(definition) or getattr(definition, "name", "").startswith("test")
        else set()
    )
    for fonction in fonctions:
        locaux = [n for n in _locaux(fonction) if fonction is not noeud or n not in injectes]
        table = {nom: f"_v{i}" for i, nom in enumerate(locaux)}
        for enfant in [*fonction.body, fonction.args]:
            _Renommer(table).visit(enfant)
        fonction.returns = None
    for n in ast.walk(noeud):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            n.decorator_list = [_decorateur(d) for d in n.decorator_list]
    noeud.name = "_"
    return ast.dump(noeud, annotate_fields=False)


def taille(definition: ast.AST) -> int:
    """Le nombre d'instructions du corps, docstrings écartées."""
    exclues = docstrings(definition)
    return sum(
        isinstance(n, ast.stmt) and not (isinstance(n, ast.Expr) and id(n.value) in exclues)
        for c in definition.body
        for n in ast.walk(c)
    )
