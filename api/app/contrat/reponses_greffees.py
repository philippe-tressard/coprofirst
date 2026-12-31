"""Les réponses qu'une app lit au-dessus de son plancher (#3722, #4397).

Deux natures de greffe (`greffe.Greffe`), sur une opération du plancher :
- un CHEMIN relu (`reponses`, l'iOS) : l'app le nomme un par un ;
- une réponse ENRICHIE (`enrichies`, la clé `REPONSES` de l'Android) : l'app relit la réponse
  entière, et tout ce qu'elle rend de plus que le plancher se fige.

Les deux se figent au type de la référence, que les étiquettes git gardent : la release peut
être purgée. 🔒 `tests/test_contrat_greffes.py`, `tests/test_contrat_reponses_enrichies.py`.
"""

from __future__ import annotations

import re

from app.contrat import entrees_greffees as eg
from app.contrat import inventaire as inv

#: `/route:methode`, la méthode comme l'`openapi.json` l'écrit — une faute de frappe est refusée.
_METHODE = re.compile(r"(/\S*):(get|post|put|patch|delete|head|options|trace)")


def chemin_de(operation: str) -> str:
    return operation.split(" ", 1)[1]


def operation_citee(quoi: str, cite: str, plancher: dict) -> tuple[str, str]:
    """L'opération que nomme `/route:methode`, et ce qui l'interdit, vide si rien."""
    forme = _METHODE.fullmatch(cite)
    if not forme:
        return "", f"{quoi} {cite} : ne s'écrit pas /route:methode"
    chemin, methode = forme.groups()
    hors = chemin not in map(chemin_de, plancher)
    return f"{methode.upper()} {chemin}", f"{quoi} {cite}{eg.HORS_PLANCHER}" if hors else ""


def relues(g, plancher: dict, reference: dict) -> tuple[dict, list[str]]:
    reponses: dict[str, dict[str, str]] = {}
    refus = []
    for cible in g.reponses:
        op, _, c = cible.partition(" → ")
        type_ = reference.get(op, {}).get("reponse", {}).get(c)
        if op not in plancher:
            refus.append(f"réponse {cible}{eg.OPERATION_HORS_PLANCHER}")
        elif c in plancher[op]["reponse"]:
            refus.append(f"réponse {cible}{eg.DEJA_AU_PLANCHER}")
        elif type_ is None:
            refus.append(f"réponse {cible} : absente de {g.au_dessus}")
        else:
            reponses.setdefault(op, {})[c] = type_
    return reponses, refus


def _ruptures(bas: dict, haut: dict) -> list[str]:
    """Ce que `haut` retire à `bas`, ou exige de plus : l'app envoie toujours l'ancienne demande."""
    ecarts = inv.comparer(bas, haut)
    return ecarts.retraits + ecarts.exigences


def enrichies(g, plancher: dict, reference: dict) -> tuple[dict, list[str]]:
    """Ce que chaque réponse enrichie rend au-dessus du plancher, au type de la référence."""
    reponses, refus = {}, []
    for cite in g.enrichies:
        quoi = f"réponse enrichie {cite}"
        op, interdit = operation_citee("réponse enrichie", cite, plancher)
        if interdit:
            refus.append(interdit)
        elif op not in plancher:
            refus.append(f"{quoi} : la méthode n'est pas au plancher — elle se greffe")
        elif op not in reference:
            refus.append(f"{quoi} : absente de {g.au_dessus}")
        elif perdus := _ruptures({op: plancher[op]}, {op: reference[op]}):
            refus.append(f"{quoi} : {g.au_dessus} n'y garde pas le plancher ({', '.join(perdus)})")
        else:
            #  Un champ seulement déprécié n'enrichit rien.
            bas = {c: inv._sans_marque(t) for c, t in plancher[op]["reponse"].items()}
            haut = reference[op]["reponse"]
            plus = {c: t for c, t in haut.items() if bas.get(c) != inv._sans_marque(t)}
            if plus:
                reponses[op] = plus
            else:
                refus.append(f"{quoi}{eg.DEJA_AU_PLANCHER}")
    return reponses, refus
