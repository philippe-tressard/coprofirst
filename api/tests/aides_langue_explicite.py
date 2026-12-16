"""Les appels qui laissent une fonction « à langue » retomber sur le français (#3389).

Une fonction de `app/` qui prend `langue` avec un défaut (`langue: str = LANGUE_PAR_DEFAUT`)
rend le français à qui l'oublie, sans un mot : c'est ainsi que l'état d'une affaire et son
échéance sont restés servis en français à un lecteur anglais, alors que la traduction
existait (`libelle_etat(statut)` au lieu de `libelle_etat(statut, langue)`).

Ce module relève ces appels sur l'AST — le nom appelé est RÉSOLU par les imports du module
(`aides_sources._portee_des_noms`), pour qu'une fonction homonyme d'un autre module ne
compte pas, et suivi jusqu'à sa définition quand un paquet le réexporte
(`aides_sources.origine`, #3537). `test_langue_explicite.py` les refuse au-delà de ce qui est déclaré.
"""

from __future__ import annotations

import ast
import importlib
import re
from collections import Counter

from tests.aides_sources import (
    PLANCHER_APP,
    Module,
    _est_une_route,
    _fonction,
    _index,
    _portee_des_noms,
    modules_app,
    origine,
)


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


def appels_a_langue(modules=None) -> list[tuple[str, str, bool]]:
    """Chaque appel d'une fonction « à langue » : (fichier, fonction, langue passée ?).

    `modules` : des modules forgés, pour les témoins ; par défaut, tout `app/`."""
    modules = modules_app(minimum=PLANCHER_APP) if modules is None else tuple(modules)
    a_langue = fonctions_a_langue(modules)
    index = {m.rel: m for m in modules}
    portees = {m.rel: _portee_des_noms(m, index) for m in modules}
    appels: list[tuple[str, str, bool]] = []
    for module in modules:
        portee = portees[module.rel]
        for noeud in ast.walk(module.arbre):
            if not isinstance(noeud, ast.Call):
                continue
            cible = _cible(noeud, portee)
            #  Un nom réexporté par un paquet se compte comme l'appel direct (#3537).
            if cible is not None and cible not in a_langue:
                cible = origine(index, *cible, portees)
            if cible in a_langue:
                appels.append((module.rel, cible[1], _langue_passee(noeud, a_langue[cible])))
    return appels


def appels_sans_langue(modules=None) -> Counter[str]:
    """`fichier:fonction` → nombre d'appels qui laissent la langue à son défaut."""
    appels = appels_a_langue(modules)
    return Counter(f"{rel}:{nom}" for rel, nom, passee in appels if not passee)


def _sous_classes(classe: type) -> set[str]:
    trouvees: set[str] = set()
    for sous in classe.__subclasses__():
        trouvees |= {sous.__name__} | _sous_classes(sous)
    return trouvees


#: Les schémas qui servent le lieu d'un contenu (`AvecPerimetreLibelle`, #3534) : ils vivent
#: dans les modules de leurs routeurs, que `app.schemas` n'importe pas. Le contrôle exige de
#: les voir — sans quoi il jugerait sans eux, et passerait.
SCHEMAS_DU_LIEU = {
    "AnnonceRead",
    "IdeeRead",
    "AnnonceHallRead",
    "AccesAdminOut",
    "AccesPorteur",
    "SondageRead",
    "AffaireOuverteRead",
    "DocumentRead",
}

#: Le texte qui désigne un module à charger : il déclare (ou dérive) un porteur de libellés.
_PORTEURS = ("LibellesDansLaLangue", "AvecPerimetreLibelle")


def schemas_a_libelles() -> set[str]:
    """Les noms des schémas à libellés calculés (`LibellesDansLaLangue`, de proche en proche).

    `__subclasses__` ne voit qu'une classe CHARGÉE : chaque module de `app/` qui nomme un
    porteur est importé d'abord (#3534 — huit schémas échappaient au contrôle, leurs modules
    n'étant importés par personne avant lui)."""
    for nom in ("app.schemas", "app.routers.points_conseil_schemas"):
        importlib.import_module(nom)
    for module in modules_app(minimum=PLANCHER_APP):
        if any(porteur in module.source for porteur in _PORTEURS):
            importlib.import_module("app." + module.rel.removesuffix(".py").replace("/", "."))
    from app.schemas_libelles_langue import LibellesDansLaLangue

    noms = _sous_classes(LibellesDansLaLangue)
    attendus = {"TicketRead", "TicketEvolutionRead", "CrRead"} | SCHEMAS_DU_LIEU
    assert attendus <= noms, "schémas à libellés non vus : " + ", ".join(sorted(attendus - noms))
    return noms


def _est_un_rendu(noeud: ast.Call, noms: set[str]) -> bool:
    """`Schema.model_validate(…)`, `lire_objet(Schema, …)` ou `Schema(…)`."""
    f = noeud.func
    return (
        (
            isinstance(f, ast.Attribute)
            and f.attr == "model_validate"
            and isinstance(f.value, ast.Name)
            and f.value.id in noms
        )
        or (
            isinstance(f, ast.Name)
            and f.id == "lire_objet"
            and bool(noeud.args)
            and isinstance(noeud.args[0], ast.Name)
            and noeud.args[0].id in noms
        )
        or (isinstance(f, ast.Name) and f.id in noms)
    )


def schemas_rendus_sans_langue() -> list[str]:
    """Chaque `Schema.model_validate(…)`, `lire_objet(Schema, …)` ou `Schema(…)` d'un schéma à
    libellés calculés (`LibellesDansLaLangue`) qui n'est pas suivi de `.dans_la_langue(…)` :
    ses libellés retomberaient sur le français sans un mot."""
    noms = schemas_a_libelles()
    fautifs: list[str] = []
    for module in modules_app(minimum=PLANCHER_APP):
        suivis = {
            id(n.value)
            for n in ast.walk(module.arbre)
            if isinstance(n, ast.Attribute) and n.attr == "dans_la_langue"
        }
        for noeud in ast.walk(module.arbre):
            if (
                isinstance(noeud, ast.Call)
                and id(noeud) not in suivis
                and _est_un_rendu(noeud, noms)
            ):
                fautifs.append(f"{module.rel}:{noeud.lineno}")
    return fautifs


def _noms_du_modele(route: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    """Les noms que cite le `response_model=` de la route (`list[X]` compris)."""
    return {
        n.id
        for d in route.decorator_list
        if isinstance(d, ast.Call)
        for mot in d.keywords
        if mot.arg == "response_model"
        for n in ast.walk(mot.value)
        if isinstance(n, ast.Name)
    }


def _methode(module: Module | None, classe: str, nom: str):
    for noeud in module.arbre.body if module else ():
        if isinstance(noeud, ast.ClassDef) and noeud.name == classe:
            for membre in noeud.body:
                if (
                    isinstance(membre, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and membre.name == nom
                ):
                    return membre
    return None


def _pose_la_langue(index, rel: str, fonction, profondeur: int = 5) -> bool:
    """La fonction, ou une fonction de `app/` qu'elle appelle, appelle-t-elle
    `.dans_la_langue(…)` ? Les méthodes d'une classe nommée (`AccesPorteur.depuis`) sont
    suivies, comme les fonctions."""
    vus, a_voir = set(), [(rel, fonction, 0)]
    while a_voir:
        rel, fonction, niveau = a_voir.pop()
        if fonction is None or id(fonction) in vus or niveau > profondeur:
            continue
        vus.add(id(fonction))
        module = index.get(rel)
        portee = _portee_des_noms(module, index)
        for appel in (n for n in ast.walk(fonction) if isinstance(n, ast.Call)):
            f = appel.func
            if isinstance(f, ast.Attribute) and f.attr == "dans_la_langue":
                return True
            if isinstance(f, ast.Name) and f.id in portee:
                cible_rel, cible_nom = portee[f.id]
                a_voir.append((cible_rel, _fonction(index, cible_rel, cible_nom)[1], niveau + 1))
            elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                cible_rel, cible_nom = portee.get(f.value.id, ("", ""))
                if not cible_rel:
                    continue
                if cible_nom == "":  # `module.fonction(…)`
                    suivante = _fonction(index, cible_rel, f.attr)[1]
                else:  # `Classe.methode(…)`
                    suivante = _methode(index.get(cible_rel), cible_nom, f.attr)
                a_voir.append((cible_rel, suivante, niveau + 1))
    return False


def routes_rendues_sans_langue(modules=None, noms: set[str] | None = None) -> set[str]:
    """`fichier:route` de chaque route dont le `response_model` est un schéma à libellés
    calculés, et qui n'atteint aucun `.dans_la_langue(…)` : elle rend un objet de la base
    ou un dictionnaire, que FastAPI convertit SANS langue — le français pour tous (#3534).
    `schemas_rendus_sans_langue` ne le voit pas : aucun rendu n'y est écrit.

    `modules` et `noms` : un index et des schémas forgés, pour les témoins."""
    noms = schemas_a_libelles() if noms is None else noms
    index = _index(modules)
    return {
        f"{module.rel}:{noeud.name}"
        for module in index.values()
        for noeud in module.arbre.body
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef))
        and _est_une_route(noeud)
        and _noms_du_modele(noeud) & noms
        and not _pose_la_langue(index, module.rel, noeud)
    }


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
