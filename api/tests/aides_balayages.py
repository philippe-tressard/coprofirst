"""Les balayages du dépôt se reconnaissent à ce qu'ils lisent (#3172, #3444).

Un BALAYAGE lit le dépôt (le code de `app/`, les tests eux-mêmes, un fichier nommé
de la racine) et ne touche aucune base : il tourne en secondes, et c'est lui qui
refuse une copie ou une route non déclarée. Le rejeu au poste ne joue plus pytest
(#2571) : ces refus ne se voyaient qu'après 13 min de CI. Le conftest les MARQUE
donc `balayage` d'après ce qu'ils lisent — aucune liste de fichiers à recopier —,
et `scripts/ci/balayages.sh` les joue sans base, au poste comme en CI.

La reconnaissance suit ce qu'un test MENTIONNE, de proche en proche entre les modules des
tests (#4003) : une aide neuve qui lit le dépôt est reconnue seule. Une liste d'aides la
tenait avant, et un oubli ne se voyait qu'en CI : quatre fichiers y échappaient le
24/12/2026, dont `test_cloche_langue`, qui a coûté un tour.

La base se déduit de la même façon. Un fichier dont un test la prend est MIXTE : seuls ses
tests qui lisent le dépôt sans elle sont des balayages, les autres vont à la suite. Ce que
la déduction ne voit pas se déclare `pytest.mark.avec_base` — sur le module
(`pytestmark = …`), qui le rend mixte, ou sur un test, qui l'écarte (🔒 test_balayages.py
refuse une déclaration qui ne sert plus).

Lire un fichier NOMMÉ — `(RACINE / "Caddyfile").read_text()` — est une lecture du
dépôt depuis #3444 : un chemin ANCRÉ à `__file__` ou à `racine_depot()`, directement
ou par un nom qui l'est (dans le module, ou importé d'une aide des tests). Avant,
70 fichiers qui ne lisaient que cela n'étaient joués qu'en CI.
"""

from __future__ import annotations

import ast
import dataclasses
import functools
import pathlib

TESTS = pathlib.Path(__file__).resolve().parent

#: Ce que la syntaxe ne dit pas : la lecture de `git ls-files` et l'adresse du serveur de
#: base, chacune écrite une fois (🔒 test_balayages.py exige que les deux existent).
PORTE_DE_GIT = ("conftest", "_ls_files")
PORTE_DE_LA_BASE = ("aides_base", "url_des_tests")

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


@functools.lru_cache(maxsize=None)
def _fixtures_renommees(module: str) -> dict[str, str]:
    """`{fonction: nom demandé}` des fixtures d'une aide écrites `@pytest.fixture(name=…)`."""
    arbre = ast.parse((TESTS / f"{module}.py").read_text(encoding="utf-8"))
    return {
        f.name: k.value.value
        for f in arbre.body
        if isinstance(f, ast.FunctionDef)
        for d in f.decorator_list
        if isinstance(d, ast.Call)
        for k in d.keywords
        if k.arg == "name" and isinstance(k.value, ast.Constant)
    }


def _imports(arbre: ast.Module) -> tuple[dict[str, tuple[str, str]], dict[str, str]]:
    """Ce que le module prend aux modules des tests, à tout niveau (un import dans une
    fonction compte) : `{nom: (module, nom d'origine)}`, et `{alias: module}` pour un
    module importé entier."""
    noms: dict[str, tuple[str, str]] = {}
    modules: dict[str, str] = {}
    for n in ast.walk(arbre):
        if isinstance(n, ast.ImportFrom) and n.module == "tests":
            modules |= {a.asname or a.name: a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            module = n.module.removeprefix("tests.")
            if (TESTS / f"{module}.py").is_file():
                noms |= {a.asname or a.name: (module, a.name) for a in n.names}
                renommees = _fixtures_renommees(module)
                noms |= {
                    renommees[a.name]: (module, a.name) for a in n.names if a.name in renommees
                }
        elif isinstance(n, ast.Import):
            for a in n.names:
                module = a.name.removeprefix("tests.")
                if a.asname and (TESTS / f"{module}.py").is_file():
                    modules[a.asname] = module
    return noms, modules


def _definitions(arbre: ast.Module) -> dict[str, list[ast.AST]]:
    """Ce que le module définit à son premier niveau : fonctions, classes, et constantes
    (une table remplie en lisant le dépôt le lit)."""
    definitions: dict[str, list[ast.AST]] = {}
    for n in arbre.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            definitions.setdefault(n.name, []).append(n)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            for cible in n.targets if isinstance(n, ast.Assign) else [n.target]:
                for c in ast.walk(cible):
                    if isinstance(c, ast.Name):
                        definitions.setdefault(c.id, []).append(n.value)
    return definitions


def _lit_directement(noeud: ast.AST, ancres: set[str]) -> bool:
    """Le nœud lit-il le dépôt LUI-MÊME : `ast.parse`, `glob`/`rglob`, le parcours
    d'un paquet, un chemin ancré ouvert ou lu ?"""
    locales = _ancres_affectees(list(getattr(noeud, "body", [])), ancres)
    for n in ast.walk(noeud):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Name) and f.id == "open" and n.args and _est_ancre(n.args[0], locales):
            return True
        if isinstance(f, ast.Attribute):
            if f.attr == "parse" and isinstance(f.value, ast.Name) and f.value.id == "ast":
                return True
            if f.attr in ("glob", "rglob", "walk_packages"):
                return True
            if f.attr in _LECTURES and _est_ancre(f.value, locales):
                return True
    return False


#: Le module qu'on interroge : il n'a pas de fichier quand c'est un source d'essai.
ICI = ""


@dataclasses.dataclass
class _Module:
    """Un module des tests : qui y lit le dépôt, qui y prend la base, et ce que chaque
    nom mentionne."""

    lecteurs: set[str]
    #: ceux qui demandent la base : sa porte, ou un nom d'`app.database`
    preneurs: set[str]
    #: nom défini → les noms qu'il mentionne, chacun rendu à son module
    mentions: dict[str, set[tuple[str, str]]]


def _noms_de_la_base(arbre: ast.Module) -> set[str]:
    """Les noms importés d'`app.database` : le moteur de l'application, ou une session."""
    return {
        a.asname or a.name
        for n in ast.walk(arbre)
        if isinstance(n, ast.ImportFrom) and n.module == "app.database"
        for a in n.names
    }


def _mots(noeud: ast.AST) -> tuple[set[str], set[str]]:
    """Les noms qu'un nœud mentionne, et les fixtures qu'il demande — par `usefixtures("…")`
    ou par un argument d'un test ou d'une fixture (ni celui d'une fonction ordinaire, ni un
    paramètre de `parametrize`). Une mention, pas seulement un appel : `map(levees_de, …)`
    lit aussi."""
    noms, fixtures, parametres = set(), set(), set()
    for n in ast.walk(noeud):
        if isinstance(n, ast.Name):
            noms.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.name.startswith("test") or "fixture" in "".join(map(ast.dump, n.decorator_list)):
                fixtures |= {a.arg for a in (*n.args.args, *n.args.kwonlyargs)}
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "usefixtures":
            fixtures |= {a.value for a in n.args if isinstance(a, ast.Constant)}
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "parametrize" and n.args:
            for c in ast.walk(n.args[0]):
                if isinstance(c, ast.Constant) and isinstance(c.value, str):
                    parametres |= set(c.value.replace(",", " ").split())
    return noms, fixtures - parametres


def _analyser(nom: str, arbre: ast.Module) -> _Module:
    ancres = noms_ancres(arbre)
    importes, modules = _imports(arbre)
    definitions = _definitions(arbre)
    base = _noms_de_la_base(arbre)
    analyse = _Module(
        lecteurs={PORTE_DE_GIT[1]} if nom == PORTE_DE_GIT[0] else set(),
        preneurs={PORTE_DE_LA_BASE[1]} if nom == PORTE_DE_LA_BASE[0] else set(),
        mentions={},
    )
    for defini, noeuds in definitions.items():
        cites = analyse.mentions.setdefault(defini, set())
        if defini.lower().startswith("test") and "pytestmark" in definitions:
            cites.add((nom, "pytestmark"))  # ses `usefixtures` valent pour chaque test
        for noeud in noeuds:
            if _lit_directement(noeud, ancres):
                analyse.lecteurs.add(defini)
            noms, fixtures = _mots(noeud)
            if noms & base:
                analyse.preneurs.add(defini)
            for mot in noms | fixtures:
                if mot in definitions:
                    cites.add((nom, mot))
                elif mot in importes:
                    cites.add(importes[mot])
                elif mot in fixtures:
                    cites.add(("conftest", mot))  # une fixture partagée
            for n in ast.walk(noeud):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                    if n.value.id in modules:
                        cites.add((modules[n.value.id], n.attr))
    #  Un nom ré-exporté par une aide se suit jusqu'à son module.
    for local, origine in importes.items():
        analyse.mentions.setdefault(local, set()).add(origine)
    return analyse


@functools.lru_cache(maxsize=None)
def _module_des_tests(nom: str) -> _Module | None:
    chemin = TESTS / f"{nom}.py"
    if not chemin.is_file():
        return None
    return _analyser(nom, ast.parse(chemin.read_text(encoding="utf-8")))


def _atteignent(racine: _Module, quoi: str) -> set[str]:
    """Les noms de `racine` qui mènent à un nom de l'ensemble `quoi` (`lecteurs`,
    `preneurs`), de proche en proche entre modules — le parcours note ce qu'il a vu, un
    cycle d'imports n'y boucle pas."""

    def mene(depart: tuple[str, str]) -> bool:
        vus, a_voir = {depart}, [depart]
        while a_voir:
            module, nom = a_voir.pop()
            analyse = racine if module == ICI else _module_des_tests(module)
            if analyse is None:
                continue
            if nom in getattr(analyse, quoi):
                return True
            suite = analyse.mentions.get(nom, set()) - vus
            vus |= suite
            a_voir += suite
        return False

    return {nom for nom in racine.mentions if mene((ICI, nom))}


def _tests_qui_atteignent(arbre: ast.Module, quoi: str) -> set[str]:
    definis = _definitions(arbre)
    return {
        nom
        for nom in _atteignent(_analyser(ICI, arbre), quoi)
        if nom in definis and nom.lower().startswith("test")
    }


def fonctions_qui_balaient(arbre: ast.Module) -> set[str]:
    """Les tests du module qui lisent le dépôt — directement, ou par une fonction, une
    fixture, une constante du module ou d'une aide, de proche en proche."""
    return _tests_qui_atteignent(arbre, "lecteurs")


def fonctions_qui_prennent_la_base(arbre: ast.Module) -> set[str]:
    """Les tests du module qui demandent le serveur de base, suivis de la même façon."""
    return _tests_qui_atteignent(arbre, "preneurs")


def declare_avec_base(arbre: ast.Module) -> bool:
    """Le module déclare-t-il `pytestmark = pytest.mark.avec_base` ?"""
    for n in arbre.body:
        if isinstance(n, ast.Assign) and any(
            isinstance(c, ast.Name) and c.id == "pytestmark" for c in n.targets
        ):
            if "avec_base" in ast.unparse(n.value):
                return True
    return False


def declares_avec_base(arbre: ast.Module) -> set[str]:
    """Les tests qui portent eux-mêmes `@pytest.mark.avec_base`."""
    return {
        n.name
        for n in arbre.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and any("mark.avec_base" in ast.unparse(d) for d in n.decorator_list)
    }


def balayages_de(arbre: ast.Module) -> tuple[bool, set[str]]:
    """PURE. `(entier, tests)` : tout le module est-il un balayage, et sinon lesquels de
    ses tests le sont."""
    lecteurs = fonctions_qui_balaient(arbre)
    if not lecteurs:
        return False, set()
    ecartes = fonctions_qui_prennent_la_base(arbre) | declares_avec_base(arbre)
    return not ecartes and not declare_avec_base(arbre), lecteurs - ecartes


@functools.lru_cache(maxsize=None)
def _balayages_du_fichier(chemin: str) -> tuple[bool, set[str]]:
    return balayages_de(ast.parse(pathlib.Path(chemin).read_text(encoding="utf-8")))


def est_un_balayage(chemin: str, test: str | None = None) -> bool:
    """Le fichier entier (`test` absent), ou ce test du fichier, est-il un balayage ?"""
    entier, tests = _balayages_du_fichier(chemin)
    return entier or test in tests


def marquer(items, marque) -> None:
    """Pose `marque` sur les balayages collectés ; un test se nomme par sa fonction, ou par
    la classe du module qui le porte."""
    for item in items:
        nom = item.cls.__name__ if getattr(item, "cls", None) else getattr(item, "originalname", "")
        if str(item.path).endswith(".py") and est_un_balayage(str(item.path), nom):
            item.add_marker(marque)


def remise_a_neuf_requise(schema, chemin: str) -> bool:
    """PURE. Un module de balayages ne touche aucune base (`balayages.sh` les joue sans) :
    la remettre à neuf avant lui ne servait à rien, 185 fois par passage (#3461). Le
    module suivant qui s'en sert la remet à neuf lui-même. Lue par `conftest.py`."""
    return schema is not None and not est_un_balayage(chemin)
