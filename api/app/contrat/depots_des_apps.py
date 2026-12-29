"""Ce que le dépôt d'une app déclare à son étiquette, et l'écart avec notre déclaration (#3722).

Une version recopie ici son plancher et ses greffes (`versions_publiees`) ; une copie fausse
ne protégerait rien. `scripts/check_versions_en_circulation.py` lit les fichiers, ce module
les comprend et compare, sans réseau :
- l'Android : `contrat/plancher.env`, une clé par ligne ;
- l'iOS : `scripts/generateurs/_plancher.py` et `contrat.py`, par l'arbre syntaxique.
Les routes que l'app ne compile pas se confrontent dans `ecartees`.
🔒 `tests/test_contrat_greffes.py`, `tests/test_contrat_corps_greffes.py`,
`tests/test_contrat_entrees_greffees.py`.
"""

from __future__ import annotations

import ast
import re
import shlex

from app.contrat.greffe import Greffe

#: Les clés d'un `plancher.env` que la déclaration recopie ; les autres (RAISON…) ne se
#: lisent pas : une citation mal fermée y rendrait tout le contrôle INCONNU.
CLES_PLANCHER_ENV = (
    "PLANCHER",
    "AU_DESSUS",
    "GREFFES",
    "CHAMPS",
    "CORPS",
    "PARAMETRES",
    "VALEURS",
    "FACULTATIFS",
)

#: Celles qu'on lit : la greffe, et les routes que l'app ne compile pas (`ecartees`, #3271).
CLES_LUES = (*CLES_PLANCHER_ENV, "ECARTEES")

#: Celles qui ne greffent rien à l'API : des pièces de build, et leurs raisons. Toute AUTRE clé
#: est un écart (`cles_inconnues`) : `CORPS`, `PARAMETRES` et `VALEURS` sont arrivées chacune
#: sans que rien ici ne la réclame (#4281, #4310).
CLES_SANS_GREFFE = (
    "RAISON",
    "GLOSSAIRE",
    "RAISON_GLOSSAIRE",
    "TABLES",
    "RAISON_TABLES",
    "CONSTANTES",
    "RAISON_CONSTANTES",
    "INSTALLATIONS",
    "LOGO",
)


def lire_plancher_env(texte: str) -> dict[str, str]:
    """PURE. Les affectations de `CLES_LUES` d'un `plancher.env` (shell), sans les
    commentaires."""
    valeurs = {}
    for ligne in texte.splitlines():
        m = re.match(rf"^({'|'.join(CLES_LUES)})=(.*)$", ligne)
        if m:
            valeurs[m.group(1)] = " ".join(shlex.split(m.group(2), comments=True))
    return valeurs


def cles_inconnues(nom: str, etiquette: str, texte: str) -> list[str]:
    """PURE. Les clés d'un `plancher.env` que ce module ne connaît pas — leur nom seul se lit."""
    connues = {*CLES_LUES, *CLES_SANS_GREFFE}
    cles = re.findall(r"^\s*(?:export\s+)?(\w+)\+?=", texte, re.MULTILINE)
    return [
        f"{nom} : clé {cle} inconnue à l'étiquette {etiquette} (contrat/plancher.env) — une greffe "
        "que rien ne protège, ou à ranger dans `depots_des_apps.CLES_SANS_GREFFE`"
        for cle in dict.fromkeys(cles)
        if cle not in connues
    ]


def ecarts_au_depot(
    nom: str, etiquette: str, plancher: str, greffes: tuple[Greffe, ...], valeurs: dict[str, str]
) -> list[str]:
    """PURE. Ce qui sépare la déclaration d'une version Android de son `plancher.env` lu à
    l'étiquette (`lire_plancher_env`) : le plancher, et la greffe — absente des deux, ou
    la même."""
    if len(greffes) > 1:
        return [f"{nom} : plusieurs greffes déclarées, `plancher.env` n'en porte qu'une"]
    if any(g.reponses or g.jetons for g in greffes):
        return [f"{nom} : `plancher.env` ne porte ni réponses ni jetons — greffe à revoir"]
    declare = dict.fromkeys(CLES_PLANCHER_ENV, "") | {"PLANCHER": plancher}
    for g in greffes:
        declare.update(
            AU_DESSUS=g.au_dessus,
            GREFFES=" ".join(g.chemins),
            CHAMPS=" ".join(g.champs),
            CORPS=" ".join(g.corps),
            PARAMETRES=" ".join(g.parametres),
            VALEURS=" ".join(g.valeurs),
            FACULTATIFS=" ".join(g.facultatifs),
        )
    return [
        f"{nom} : {cle} déclaré « {attendu} », « {valeurs.get(cle, '')} » à l'étiquette "
        f"{etiquette} (contrat/plancher.env)"
        for cle, attendu in declare.items()
        if valeurs.get(cle, "") != attendu
    ]


#: Ce que le dépôt de l'iOS ne déclare pas de façon lisible, parce que cela vit dans le code
#: Swift : les champs relus par `Relecture.auDessusDuPlancher`, et ceux que
#: `CorpsEnvoye.completer` ajoute au corps généré (le stand-by, coprofirst-ios#879). Le nom d'un
#: paramètre ou d'un champ n'y est pas non plus : `ROUTES_COMPLETEES` ne nomme que la route,
#: `SCHEMAS_COMPLETES` que le schéma (#875). Leur
#: relevé, à l'étiquette, se fait à la main, et la CI ne le tient PAS (#3748, #4310).
LIMITE_IOS = (
    "les réponses relues hors du client (`Relecture.auDessusDuPlancher`), les champs envoyés hors "
    "du client (`CorpsEnvoye.completer`), une valeur d'énumération envoyée au-dessus du plancher, "
    "et le nom d'un paramètre ou d'un champ complété se relèvent à la main à l'étiquette : la CI ne "
    "compare que le plancher, les routes greffées, et les routes et schémas complétés"
)


def _affectation(texte: str, nom: str):
    for noeud in ast.parse(texte).body:
        cibles = (
            noeud.targets if isinstance(noeud, ast.Assign) else [getattr(noeud, "target", None)]
        )
        if any(isinstance(c, ast.Name) and c.id == nom for c in cibles) and noeud.value:
            return ast.literal_eval(noeud.value)
    return None


def lire_depot_ios(plancher_py: str, contrat_py: str) -> tuple[str, dict]:
    """PURE. `(VERSION, AU_DESSUS_DU_PLANCHER)` de l'iOS, lus dans le source à l'étiquette
    (`scripts/generateurs/_plancher.py`, `contrat.py`), par l'arbre syntaxique — jamais
    importés. Un dictionnaire absent vaut vide."""
    return _affectation(plancher_py, "VERSION") or "", _affectation(
        contrat_py, "AU_DESSUS_DU_PLANCHER"
    ) or {}


def lire_routes_completees(contrat_py: str) -> set[tuple[str, str]]:
    """PURE. `{(étiquette, route)}` de `ROUTES_COMPLETEES` (porte → routes du plancher qu'elle
    complète, coprofirst-ios#875) : l'étiquette est celle de sa porte. Absent vaut vide."""
    portes = _affectation(contrat_py, "AU_DESSUS_DU_PLANCHER") or {}
    completees = _affectation(contrat_py, "ROUTES_COMPLETEES") or {}
    if perdues := sorted(set(completees) - set(portes)):
        raise ValueError(f"ROUTES_COMPLETEES sans porte : {', '.join(perdues)}")
    return {(portes[porte][0], route) for porte, routes in completees.items() for route in routes}


def routes_completees_oubliees(
    nom: str, greffes: tuple[Greffe, ...], completees: set[tuple[str, str]]
) -> list[str]:
    """PURE. Les routes complétées au dépôt de l'iOS qu'aucun paramètre ni corps ne déclare."""
    declarees = {
        (g.au_dessus, route)
        for g in greffes
        for route in (*g.corps, *(p.partition("?")[0] for p in g.parametres))
    }
    return [
        f"{nom} : route {route} ({etiquette}) complétée au dépôt (`ROUTES_COMPLETEES`), sans "
        "paramètre ni corps déclaré à cette étiquette"
        for etiquette, route in sorted(completees - declarees)
    ]


def schemas_completes_oublies(nom: str, greffes: tuple[Greffe, ...], contrat_py: str) -> list[str]:
    """PURE. Les schémas du plancher que le dépôt de l'iOS complète de champs facultatifs
    (`SCHEMAS_COMPLETES`, lus ou envoyés) et dont aucun champ n'est déclaré. Absent vaut vide."""
    declares = {champ.partition(".")[0] for g in greffes for champ in g.champs}
    return [
        f"{nom} : schéma {schema} complété au dépôt (`SCHEMAS_COMPLETES`), sans champ déclaré"
        for schema in sorted(set(_affectation(contrat_py, "SCHEMAS_COMPLETES") or {}) - declares)
    ]


def ecarts_au_depot_ios(
    nom: str, plancher: str, greffes: tuple[Greffe, ...], plancher_lu: str, portes: dict
) -> list[str]:
    """PURE. Ce qui sépare la déclaration d'une version iOS de son dépôt à l'étiquette : le
    plancher, et chaque route greffée par porte (`AU_DESSUS_DU_PLANCHER`, porte →
    (étiquette, raison, chemins)) ; une porte sans chemin (le jeton d'un appareil, une
    page du site) veut une greffe déclarée à son étiquette. Les réponses : `LIMITE_IOS`."""
    ecarts = []
    if plancher_lu != plancher:
        ecarts.append(f"{nom} : plancher déclaré « {plancher} », « {plancher_lu} » au dépôt")
    lues = {(e, c) for e, _, chemins in portes.values() for c in chemins}
    declarees = {(g.au_dessus, c) for g in greffes for c in g.chemins}
    ecarts += [
        f"{nom} : route {c} ({e}) greffée au dépôt, non déclarée"
        for e, c in sorted(lues - declarees)
    ]
    ecarts += [
        f"{nom} : route {c} ({e}) déclarée, absente du dépôt" for e, c in sorted(declarees - lues)
    ]
    ecarts += [
        f"{nom} : porte {porte} ({e}) sans route, sans greffe déclarée à son étiquette"
        for porte, (e, _, chemins) in sorted(portes.items())
        if not chemins
        and not any(
            g.au_dessus == e and (g.jetons or g.reponses or g.pages or g.lues_a_la_release)
            for g in greffes
        )
    ]
    return ecarts
