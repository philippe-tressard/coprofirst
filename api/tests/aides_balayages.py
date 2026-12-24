"""Les balayages du dépôt se reconnaissent à ce qu'ils lisent (#3172, #3444).

Un BALAYAGE lit le dépôt (le code de `app/`, les tests eux-mêmes, un fichier nommé
de la racine) et ne touche aucune base : il tourne en secondes, et c'est lui qui
refuse une copie ou une route non déclarée. Le rejeu au poste ne joue plus pytest
(#2571) : ces refus ne se voyaient qu'après 13 min de CI. Le conftest les MARQUE
donc `balayage` d'après ce qu'ils lisent — aucune liste de fichiers à recopier —,
et `scripts/ci/balayages.sh` les joue sans base, au poste comme en CI.

Un fichier qui lit le dépôt ET exige la base le déclare :
`pytestmark = pytest.mark.avec_base` (🔒 test_balayages.py refuse une déclaration
qui ne sert plus).

Lire un fichier NOMMÉ — `(RACINE / "Caddyfile").read_text()` — est une lecture du
dépôt depuis #3444 : un chemin ANCRÉ à `__file__` ou à `racine_depot()`, directement
ou par un nom qui l'est (dans le module, ou importé d'une aide des tests). Avant,
70 fichiers qui ne lisaient que cela n'étaient joués qu'en CI.
"""

from __future__ import annotations

import ast
import functools
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent

#: Les aides qui lisent le dépôt. S'y ajoutent `ast.parse`, `glob`/`rglob`, et la
#: lecture d'un chemin ancré (`read_text`, `read_bytes`, `open`).
LECTEURS_DU_DEPOT = frozenset(
    {
        "modules_app",
        "module_app",
        "sources_api",
        "routeurs_declares",
        "routes_declarees",
        "routes_qui_atteignent",
        "atteint",
        #  La portée vue par git (`conftest`, #2939) : un balayage qui y passe pour
        #  ne plus lire `.claude/worktrees/` reste un balayage (#3241). C'est la
        #  seule lecture de git ls-files des tests (#3284).
        "fichiers_versionnes",
        "index_versionne",
        "scripts_shell_versionnes",
        #  Les refus levés dans `app/` (`aides_messages_api`) et les phrases des règles
        #  qui les rendent (`aides_sources_refus`, #3307).
        "details_leves",
        "arguments_des_portes",
        "textes_des_sources",
        "erreurs_de_validation",
    }
)

#: Les méthodes qui LISENT un chemin : sur un chemin ancré, c'est lire le dépôt.
_LECTURES = frozenset({"read_text", "read_bytes", "open"})


def _est_ancre(expression: ast.AST, ancres: frozenset[str] | set[str]) -> bool:
    """L'expression part-elle de `__file__`, de `racine_depot()` ou d'un nom ancré ?"""
    for n in ast.walk(expression):
        if isinstance(n, ast.Name) and (n.id == "__file__" or n.id in ancres):
            return True
        if isinstance(n, ast.Call):
            f = n.func
            nom = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
            if nom == "racine_depot":
                return True
    return False


def _ancres_affectees(corps: list[ast.stmt], ancres: set[str]) -> set[str]:
    """`ancres`, augmenté des noms que `corps` affecte à une expression ancrée (point fixe)."""
    ancres = set(ancres)
    change = True
    while change:
        change = False
        for n in corps:
            for sous in ast.walk(n):
                if isinstance(sous, (ast.Assign, ast.AnnAssign)) and sous.value is not None:
                    cibles = sous.targets if isinstance(sous, ast.Assign) else [sous.target]
                    noms = {c.id for c in cibles if isinstance(c, ast.Name)} - ancres
                    if noms and _est_ancre(sous.value, ancres):
                        ancres |= noms
                        change = True
    return ancres


@functools.lru_cache(maxsize=None)
def _ancres_du_module(nom: str) -> frozenset[str]:
    """Les noms ancrés qu'une aide des tests (`tests.<nom>`, `conftest`) exporte."""
    chemin = TESTS / f"{nom}.py"
    if not chemin.is_file():
        return frozenset()
    _EN_COURS.add(nom)
    try:
        return frozenset(noms_ancres(ast.parse(chemin.read_text(encoding="utf-8"))))
    finally:
        _EN_COURS.discard(nom)


#: Les aides en cours de lecture : un import circulaire entre aides ne boucle pas.
_EN_COURS: set[str] = set()


def noms_ancres(arbre: ast.Module) -> set[str]:
    """Les noms du module qui désignent un chemin du dépôt : affectés au niveau du
    module à une expression ancrée, ou importés d'une aide des tests qui les ancre
    (elle-même lue ainsi, de proche en proche)."""
    importes: set[str] = set()
    for n in arbre.body:
        if isinstance(n, ast.ImportFrom) and n.module:
            module = n.module.removeprefix("tests.")
            if module in ("tests", "") or "." in module or module in _EN_COURS:
                continue
            exportes = _ancres_du_module(module)
            importes |= {a.asname or a.name for a in n.names if a.name in exportes}
    return _ancres_affectees(
        [n for n in arbre.body if isinstance(n, (ast.Assign, ast.AnnAssign))], importes
    )


def _lit_le_depot(fonction: ast.AST, lecteurs_du_module: set[str], ancres: set[str]) -> bool:
    locales = _ancres_affectees(list(getattr(fonction, "body", [])), ancres)
    for noeud in ast.walk(fonction):
        if not isinstance(noeud, ast.Call):
            continue
        f = noeud.func
        if isinstance(f, ast.Name):
            if f.id in LECTEURS_DU_DEPOT or f.id in lecteurs_du_module:
                return True
            if f.id == "open" and noeud.args and _est_ancre(noeud.args[0], locales):
                return True
        if isinstance(f, ast.Attribute):
            if f.attr == "parse" and isinstance(f.value, ast.Name) and f.value.id == "ast":
                return True
            if f.attr in ("glob", "rglob"):
                return True
            if f.attr in _LECTURES and _est_ancre(f.value, locales):
                return True
    return False


def fonctions_qui_balaient(arbre: ast.Module) -> set[str]:
    """Les tests du module qui lisent le dépôt — directement, ou par une fonction
    ou une fixture du même module (fermeture)."""
    ancres = noms_ancres(arbre)
    fonctions = {
        n.name: n for n in arbre.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    lecteurs: set[str] = set()
    change = True
    while change:
        change = False
        for nom, f in fonctions.items():
            if nom in lecteurs:
                continue
            fixtures = {a.arg for a in f.args.args}
            if _lit_le_depot(f, lecteurs, ancres) or fixtures & lecteurs:
                lecteurs.add(nom)
                change = True
    return {nom for nom in lecteurs if nom.startswith("test")}


def declare_avec_base(arbre: ast.Module) -> bool:
    """Le module déclare-t-il `pytestmark = pytest.mark.avec_base` ?"""
    for n in arbre.body:
        if isinstance(n, ast.Assign) and any(
            isinstance(c, ast.Name) and c.id == "pytestmark" for c in n.targets
        ):
            if "avec_base" in ast.unparse(n.value):
                return True
    return False


@functools.lru_cache(maxsize=None)
def est_un_balayage(chemin: str) -> bool:
    """Un fichier de tests qui lit le dépôt sans se déclarer `avec_base`."""
    arbre = ast.parse(pathlib.Path(chemin).read_text(encoding="utf-8"))
    return bool(fonctions_qui_balaient(arbre)) and not declare_avec_base(arbre)


def remise_a_neuf_requise(schema, chemin: str) -> bool:
    """PURE. Un module de balayages ne touche aucune base (`balayages.sh` les joue sans) :
    la remettre à neuf avant lui ne servait à rien, 185 fois par passage (#3461). Le
    module suivant qui s'en sert la remet à neuf lui-même. Lue par `conftest.py`."""
    return schema is not None and not est_un_balayage(chemin)
