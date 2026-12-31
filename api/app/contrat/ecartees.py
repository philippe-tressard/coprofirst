"""Les routes dépréciées du plancher qu'une version d'app ne compile PAS (#3271).

## Pourquoi

Le contrat figé d'une version est la référence de son plancher, à l'octet : il porte aussi
les routes dépréciées que l'app n'appelle pas. Jugée sur lui, une version qui les a laissées
hors de son client généré les retiendrait encore, et aucune ne partirait jamais.

## La règle

L'app dit dans son dépôt, à son étiquette, les CHEMINS qu'elle écarte (`ECARTEES`), toutes
méthodes comprises :
- l'Android : `contrat/plancher.env`, `ECARTEES="/x /y/{id}"` — son build les ôte du client ;
- l'iOS : `scripts/generateurs/_plancher.py`, un tuple littéral de chemins.

La déclaration se recopie sur l'entrée de la version (`VersionPubliee.ecartees`) et se
contrôle comme les greffes : tout écart avec le dépôt de l'app est refusé, dans les deux
sens (`ecarts_au_depot`). `circulation.contrat_promis` les ôte du contrat promis ; le figé,
lui, ne change pas.

Refusé (`mal_declarees`), jugé sur le contrat figé du plancher, celui que l'app a lu :
- un chemin absent du plancher — il ne protège ni ne libère rien ;
- un chemin dont une opération n'y est pas dépréciée : une app s'en sert peut-être, et le
  générateur ne l'en avertissait pas ;
- un chemin dont la version déclare par ailleurs se servir (réponse relue, jeton d'appareil, corps ou
  méthode greffés, réponse enrichie).

Un chemin s'écarte à l'identique, jamais par préfixe : `/ecrans` ne dit rien de
`/ecrans/appairage`, que l'app TV garde. 🔒 `tests/test_contrat_ecartees.py`.
"""

from __future__ import annotations

from app.contrat.depots_des_apps import _affectation
from app.contrat.greffe import Greffe
from app.contrat.reponses_greffees import chemin_de

CLE = "ECARTEES"


def sans_ecartees(par_operation: dict, chemins: tuple[str, ...]) -> dict:
    """PURE. Un contrat, ou toute table par opération, sans ce que la version ne compile pas."""
    return {op: x for op, x in par_operation.items() if chemin_de(op) not in chemins}


def mal_declarees(
    nom: str, chemins: tuple[str, ...], plancher: dict[str, dict], greffes: tuple[Greffe, ...]
) -> list[str]:
    """PURE. Les chemins qu'une version ne peut pas écarter, et pourquoi. Vide = conforme."""
    employees = (
        {chemin_de(cible.partition(" → ")[0]) for g in greffes for cible in g.reponses}
        | {chemin_de(op) for g in greffes for op in g.jetons}
        | {chemin for g in greffes for chemin in g.corps}
        | {cite.rpartition(":")[0] for g in greffes for cite in (*g.methodes, *g.enrichies)}
    )
    refus = []
    for chemin in chemins:
        operations = {op: x for op, x in plancher.items() if chemin_de(op) == chemin}
        if not operations:
            refus.append(f"{nom} : route écartée {chemin}, absente du plancher")
        refus += [
            f"{nom} : route écartée {op}, non dépréciée au plancher"
            for op, x in sorted(operations.items())
            if not x["deprecie"]
        ]
        if chemin in employees:
            refus.append(f"{nom} : route écartée {chemin}, dont une greffe dit que l'app se sert")
    return refus


def lire_ios(plancher_py: str) -> tuple[str, ...]:
    """PURE. `ECARTEES` de l'iOS, lu par l'arbre syntaxique ; absent vaut vide. Une autre forme
    lève `ValueError` : le contrôle en fait un INCONNU, jamais « rien d'écarté »."""
    lues = _affectation(plancher_py, CLE)
    if lues is None:
        return ()
    if not isinstance(lues, tuple) or not all(isinstance(c, str) for c in lues):
        raise ValueError(f"{CLE} (_plancher.py) : autre chose qu'un tuple littéral de chemins")
    return lues


def ecarts_au_depot(
    nom: str, revision: str, declarees: tuple[str, ...], lues: tuple[str, ...]
) -> list[str]:
    """PURE. Ce qui sépare les routes écartées déclarées de celles du dépôt de l'app."""
    return [
        f"{nom} : route {c} écartée au dépôt ({revision}), non déclarée"
        for c in sorted(set(lues) - set(declarees))
    ] + [
        f"{nom} : route {c} déclarée écartée, que le dépôt ({revision}) n'écarte pas"
        for c in sorted(set(declarees) - set(lues))
    ]
