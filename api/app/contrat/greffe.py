"""Les greffes au-dessus du plancher d'une version d'app en circulation (#3722).

## Pourquoi

Une app se génère au PLANCHER, la plus ancienne version du serveur qu'une installation
connue sert ; son contrat figé est la référence de ce plancher, à l'octet
(`circulation.contrat_fige`). Mais elle peut GREFFER au-dessus : des routes et des
champs facultatifs d'une release plus récente (`au_dessus`), qu'elle n'appelle que
derrière une porte de version. Hors du contrat figé, rien ne les protégeait : une PR
pouvait les retirer, et l'écran cassait chez les testeurs de l'Android 0.8.336.

## La règle

La greffe se DÉCLARE sur l'entrée de la version (`VersionPubliee.greffes`), recopiée de
son dépôt à l'étiquette (`contrat/plancher.env` de l'Android : `AU_DESSUS`, `GREFFES`,
`CHAMPS`), et se FIGE à côté du contrat du plancher : `<app>-<version>.au-dessus.json`.
Le contrat PROMIS à la version est le figé du plancher augmenté de la greffe (`promis`),
et c'est lui que `inventaire.comparer` juge — sans changer de règle.

Ce qu'une greffe fige, pris à la release `au_dessus` :
- une ROUTE (`chemins`) : chacune de ses opérations, entière, telle que sa référence
  la décrit ;
- un CHAMP (`Schéma.champ`) : les chemins de réponse qu'il ajoute — descendants
  compris — aux opérations du plancher et aux routes greffées, au type de la
  référence. Le schéma se lit dans l'`openapi.json` de la release : la référence ne
  nomme pas les schémas. Les autres nouveautés de la release sur ces opérations n'en
  sont pas : l'app ne les a pas compilées.

Refusé à la déclaration (`extraire`) : une route ou un champ absent de `au_dessus`, une
route déjà au plancher, un champ REQUIS (une installation plus ancienne ne le sert pas :
l'app le lit à son défaut), un champ qu'aucune réponse de l'app ne lit, ou déjà au
plancher. 🔒 `tests/test_contrat_greffes.py` ; la concordance avec la release et avec le
dépôt de l'app : `scripts/check_versions_en_circulation.py` (CI).
"""

from __future__ import annotations

import copy
import re
import shlex
from dataclasses import dataclass

from app.contrat import inventaire as inv


@dataclass(frozen=True)
class Greffe:
    au_dessus: str  #: l'étiquette de la release du serveur d'où vient la greffe
    chemins: tuple[str, ...] = ()  #: les routes greffées (`/acces/admin/x`), toutes méthodes
    champs: tuple[str, ...] = ()  #: les champs facultatifs greffés, `Schéma.champ`


def _chemin(operation: str) -> str:
    return operation.split(" ", 1)[1]


def _sans_champ(openapi: dict, schema: str, champ: str) -> dict:
    retire = copy.deepcopy(openapi)
    del retire["components"]["schemas"][schema]["properties"][champ]
    return retire


def extraire(
    greffe: Greffe, plancher: dict[str, dict], reference: dict[str, dict], openapi: dict
) -> tuple[dict, list[str]]:
    """PURE. La greffe figée, et les refus : `plancher` est le contrat figé de la version,
    `reference` et `openapi` ceux de la release `au_dessus`.

    Rend `({"au_dessus", "operations", "reponses"}, refus)` — `operations` : les routes
    greffées, entières ; `reponses` : par opération, les chemins de réponse greffés."""
    refus: list[str] = []
    operations: dict[str, dict] = {}
    for chemin in greffe.chemins:
        trouvees = [op for op in reference if _chemin(op) == chemin]
        if not trouvees:
            refus.append(f"route {chemin} : absente de {greffe.au_dessus}")
        for op in trouvees:
            if op in plancher:
                refus.append(f"route {op} : déjà au plancher — retirer la greffe")
            else:
                operations[op] = reference[op]
    reponses: dict[str, dict[str, str]] = {}
    schemas = openapi.get("components", {}).get("schemas", {})
    complet = inv.inventaire(openapi) if greffe.champs else {}
    for nom in greffe.champs:
        schema, _, champ = nom.partition(".")
        if champ not in schemas.get(schema, {}).get("properties", {}):
            refus.append(f"champ {nom} : absent de {greffe.au_dessus}")
            continue
        if champ in schemas[schema].get("required", []):
            refus.append(f"champ {nom} : requis à {greffe.au_dessus} — une greffe est facultative")
            continue
        sans = inv.inventaire(_sans_champ(openapi, schema, champ))
        lu = False
        for op in sorted(set(plancher) | set(operations)):
            if op not in complet:
                continue
            ajoutes = set(complet[op]["reponse"]) - set(sans.get(op, {}).get("reponse", {}))
            if op in operations:
                #  Lu par une route greffée : la route, figée entière, le protège déjà.
                lu = lu or bool(ajoutes)
                continue
            for c in sorted(ajoutes - set(plancher[op]["reponse"])):
                type_ = reference.get(op, {}).get("reponse", {}).get(c)
                if type_ is None:
                    refus.append(
                        f"champ {nom} : {op} → {c} absent de la référence de {greffe.au_dessus}"
                    )
                    continue
                reponses.setdefault(op, {})[c] = type_
                lu = True
        if not lu:
            refus.append(f"champ {nom} : aucune réponse de l'app ne le lit, ou déjà au plancher")
    fige = {"au_dessus": greffe.au_dessus, "operations": operations, "reponses": reponses}
    return fige, refus


def promis(plancher: dict[str, dict], greffes: list[dict]) -> dict[str, dict]:
    """PURE. Le contrat promis à une version : le figé du plancher, augmenté de ses greffes
    figées. Une opération du plancher garde ses entrées : seule sa réponse s'augmente."""
    contrat = dict(plancher)
    for greffe in greffes:
        contrat.update(greffe["operations"])
        for op, chemins in greffe["reponses"].items():
            contrat[op] = {**contrat[op], "reponse": {**contrat[op]["reponse"], **chemins}}
    return contrat


#: Les clés d'un `plancher.env` que la déclaration recopie ; les autres (RAISON…) ne se
#: lisent pas : une citation mal fermée y rendrait tout le contrôle INCONNU.
CLES_PLANCHER_ENV = ("PLANCHER", "AU_DESSUS", "GREFFES", "CHAMPS")


def lire_plancher_env(texte: str) -> dict[str, str]:
    """PURE. Les affectations de `CLES_PLANCHER_ENV` d'un `plancher.env` (shell), sans les
    commentaires."""
    valeurs = {}
    for ligne in texte.splitlines():
        m = re.match(rf"^({'|'.join(CLES_PLANCHER_ENV)})=(.*)$", ligne)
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
    declare = dict.fromkeys(CLES_PLANCHER_ENV, "") | {"PLANCHER": plancher}
    for g in greffes:
        declare.update(
            AU_DESSUS=g.au_dessus, GREFFES=" ".join(g.chemins), CHAMPS=" ".join(g.champs)
        )
    return [
        f"{nom} : {cle} déclaré « {attendu} », « {valeurs.get(cle, '')} » à l'étiquette "
        f"{etiquette} (contrat/plancher.env)"
        for cle, attendu in declare.items()
        if valeurs.get(cle, "") != attendu
    ]
