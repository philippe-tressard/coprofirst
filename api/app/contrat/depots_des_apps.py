"""Ce que le dépôt d'une app déclare à son étiquette, et l'écart avec notre déclaration (#3722).

Une version recopie ici son plancher et ses greffes (`versions_publiees`) ; une copie fausse
ne protégerait rien. `scripts/check_versions_en_circulation.py` lit les fichiers, ce module
les comprend et compare, sans réseau :
- l'Android : `contrat/plancher.env`, une clé par ligne ;
- l'iOS : `scripts/generateurs/_plancher.py` et `contrat.py`, par l'arbre syntaxique.
Les routes que l'app ne compile pas se confrontent dans `ecartees`.
🔒 `tests/test_contrat_greffes.py`, `tests/test_contrat_corps_greffes.py`.
"""

from __future__ import annotations

import ast
import re
import shlex

from app.contrat.greffe import Greffe

#: Les clés d'un `plancher.env` que la déclaration recopie ; les autres (RAISON…) ne se
#: lisent pas : une citation mal fermée y rendrait tout le contrôle INCONNU.
CLES_PLANCHER_ENV = ("PLANCHER", "AU_DESSUS", "GREFFES", "CHAMPS", "CORPS", "FACULTATIFS")


#: Celles qu'on lit : la greffe, et les routes que l'app ne compile pas (`ecartees`, #3271).
CLES_LUES = (*CLES_PLANCHER_ENV, "ECARTEES")


def lire_plancher_env(texte: str) -> dict[str, str]:
    """PURE. Les affectations de `CLES_LUES` d'un `plancher.env` (shell), sans les
    commentaires."""
    valeurs = {}
    for ligne in texte.splitlines():
        m = re.match(rf"^({'|'.join(CLES_LUES)})=(.*)$", ligne)
        if m:
            valeurs[m.group(1)] = " ".join(shlex.split(m.group(2), comments=True))
    return valeurs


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
            FACULTATIFS=" ".join(g.facultatifs),
        )
    return [
        f"{nom} : {cle} déclaré « {attendu} », « {valeurs.get(cle, '')} » à l'étiquette "
        f"{etiquette} (contrat/plancher.env)"
        for cle, attendu in declare.items()
        if valeurs.get(cle, "") != attendu
    ]


#: Ce que le dépôt de l'iOS ne déclare pas de façon lisible : les champs relus par
#: `Relecture.auDessusDuPlancher` vivent dans le code Swift. Leur relevé, à l'étiquette,
#: se fait à la main, et la CI ne le tient PAS (#3748).
LIMITE_IOS = (
    "les réponses relues hors du client (`Relecture.auDessusDuPlancher`) se relèvent à la "
    "main dans le Swift de l'étiquette : la CI ne compare que le plancher et les routes"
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
            g.au_dessus == e and (g.jetons or g.reponses or g.pages or g.corps) for g in greffes
        )
    ]
    return ecarts
