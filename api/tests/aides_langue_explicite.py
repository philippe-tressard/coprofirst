"""Les appels qui laissent une fonction « à langue » retomber sur le français (#3389).

Une fonction de `app/` qui prend `langue` avec un défaut (`langue: str = LANGUE_PAR_DEFAUT`)
rend le français à qui l'oublie, sans un mot : c'est ainsi que l'état d'une affaire et son
échéance sont restés servis en français à un lecteur anglais, alors que la traduction
existait (`libelle_etat(statut)` au lieu de `libelle_etat(statut, langue)`).

Ce module relève ces appels sur l'AST — le nom appelé est RÉSOLU par les imports du module
(`aides_sources._portee_des_noms`), pour qu'une fonction homonyme d'un autre module ne
compte pas. `test_langue_explicite.py` les refuse au-delà de ce qui est déclaré.
"""

from __future__ import annotations

import ast
import importlib
import re
from collections import Counter

from tests.aides_sources import PLANCHER_APP, Module, _portee_des_noms, modules_app


def _langue_par_defaut(fonction: ast.FunctionDef | ast.AsyncFunctionDef) -> int | None | bool:
    """La position de `langue` si elle a un défaut (`None` : mot-clé seul), sinon `False`."""
    args = fonction.args
    positionnels = [a.arg for a in args.posonlyargs + args.args]
    if "langue" in positionnels:
        rang = positionnels.index("langue")
        sans_defaut = len(positionnels) - len(args.defaults)
        return rang if rang >= sans_defaut else False
    nommes = [a.arg for a in args.kwonlyargs]
    if "langue" in nommes:
        return None if args.kw_defaults[nommes.index("langue")] is not None else False
    return False


def fonctions_a_langue(modules: tuple[Module, ...]) -> dict[tuple[str, str], int | None]:
    """(module, fonction) → position de `langue`, pour chaque fonction de premier niveau
    dont `langue` a un défaut."""
    trouvees: dict[tuple[str, str], int | None] = {}
    for module in modules:
        for noeud in module.arbre.body:
            if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)):
                position = _langue_par_defaut(noeud)
                if position is not False:
                    trouvees[(module.rel, noeud.name)] = position
    return trouvees


def _cible(appel: ast.Call, portee: dict[str, tuple[str, str]]) -> tuple[str, str] | None:
    fonction = appel.func
    if isinstance(fonction, ast.Name):
        return portee.get(fonction.id)
    if isinstance(fonction, ast.Attribute) and isinstance(fonction.value, ast.Name):
        module, nom = portee.get(fonction.value.id, ("", "x"))
        return (module, fonction.attr) if module and nom == "" else None
    return None


def _langue_passee(appel: ast.Call, position: int | None) -> bool:
    if any(mot.arg in ("langue", None) for mot in appel.keywords):  # `None` : `**valeurs`
        return True
    if any(isinstance(a, ast.Starred) for a in appel.args):
        return True
    return position is not None and len(appel.args) > position


def appels_a_langue() -> list[tuple[str, str, bool]]:
    """Chaque appel d'une fonction « à langue » : (fichier, fonction, langue passée ?)."""
    modules = modules_app(minimum=PLANCHER_APP)
    a_langue = fonctions_a_langue(modules)
    index = {m.rel: m for m in modules}
    appels: list[tuple[str, str, bool]] = []
    for module in modules:
        portee = _portee_des_noms(module, index)
        for noeud in ast.walk(module.arbre):
            if not isinstance(noeud, ast.Call):
                continue
            cible = _cible(noeud, portee)
            if cible in a_langue:
                appels.append((module.rel, cible[1], _langue_passee(noeud, a_langue[cible])))
    return appels


def appels_sans_langue() -> Counter[str]:
    """`fichier:fonction` → nombre d'appels qui laissent la langue à son défaut."""
    return Counter(f"{rel}:{nom}" for rel, nom, passee in appels_a_langue() if not passee)


def _sous_classes(classe: type) -> set[str]:
    trouvees: set[str] = set()
    for sous in classe.__subclasses__():
        trouvees |= {sous.__name__} | _sous_classes(sous)
    return trouvees


def schemas_rendus_sans_langue() -> list[str]:
    """Chaque `Schema.model_validate(…)` ou `lire_objet(Schema, …)` d'un schéma à libellés
    calculés (`LibellesDansLaLangue`) qui n'est pas suivi de `.dans_la_langue(…)` : ses
    libellés retomberaient sur le français sans un mot."""
    #  Charger les modules qui mêlent le porteur, pour que `__subclasses__` les voie.
    for nom in ("app.schemas", "app.routers.points_conseil_schemas"):
        importlib.import_module(nom)
    from app.schemas_libelles_langue import LibellesDansLaLangue

    noms = _sous_classes(LibellesDansLaLangue)
    assert {"TicketRead", "TicketEvolutionRead", "CrRead"} <= noms, noms
    fautifs: list[str] = []
    for module in modules_app(minimum=PLANCHER_APP):
        suivis = {
            id(n.value)
            for n in ast.walk(module.arbre)
            if isinstance(n, ast.Attribute) and n.attr == "dans_la_langue"
        }
        for noeud in ast.walk(module.arbre):
            if not isinstance(noeud, ast.Call) or id(noeud) in suivis:
                continue
            f = noeud.func
            rendu = (
                isinstance(f, ast.Attribute)
                and f.attr == "model_validate"
                and isinstance(f.value, ast.Name)
                and f.value.id in noms
            ) or (
                isinstance(f, ast.Name)
                and f.id == "lire_objet"
                and noeud.args
                and isinstance(noeud.args[0], ast.Name)
                and noeud.args[0].id in noms
            )
            if rendu:
                fautifs.append(f"{module.rel}:{noeud.lineno}")
    return fautifs


#: Une table de libellés FRANÇAIS lue en direct échappe au contrôle des fonctions « à
#: langue » : `STATUT_LABELS.get(code)` sert le français sans appeler personne (#3392).
_TABLE_DE_LIBELLES = re.compile(r"^(STATUT_LABELS|COLONNES_KANBAN|LIBELLES_[A-Z_]+)$")
_LECTURES = {"get", "items", "values"}


def _est_table(noeud: ast.AST) -> bool:
    return isinstance(noeud, ast.Name) and bool(_TABLE_DE_LIBELLES.match(noeud.id))


def lectures_directes_de_tables() -> Counter[str]:
    """`fichier:TABLE` → lectures d'un libellé d'une table française dans un routeur.

    Une LECTURE : `T[code]`, `T.get(…)`, `T.items()`, `T.values()`, ou un parcours qui
    dépaquette ses lignes (`for code, libelle in T`). Un test d'appartenance (`x in T`) ou
    un parcours des seules clés ne lit aucun libellé : il ne compte pas.
    """
    lectures: Counter[str] = Counter()
    for module in modules_app(minimum=PLANCHER_APP):
        if not module.rel.startswith("routers/"):
            continue
        for noeud in ast.walk(module.arbre):
            table = None
            if isinstance(noeud, ast.Subscript) and _est_table(noeud.value):
                table = noeud.value
            elif (
                isinstance(noeud, ast.Call)
                and isinstance(noeud.func, ast.Attribute)
                and noeud.func.attr in _LECTURES
                and _est_table(noeud.func.value)
            ):
                table = noeud.func.value
            elif (
                isinstance(noeud, (ast.comprehension, ast.For))
                and _est_table(noeud.iter)
                and isinstance(noeud.target, ast.Tuple)
            ):
                table = noeud.iter
            if table is not None:
                lectures[f"{module.rel}:{table.id}"] += 1
    return lectures
