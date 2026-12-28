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
- un CHAMP (`Schéma.champ`, l'Android) : les chemins de réponse qu'il ajoute —
  descendants compris — aux opérations du plancher, au type de la référence. Le schéma se
  lit dans l'`openapi.json` de la release, la référence ne nommant pas les schémas : il ne
  sert qu'à FIGER (`--figer-greffes`), tant que la release existe ;
- une RÉPONSE (`reponses`, `GET /x → $.chemin`, l'iOS) : un chemin qu'une app relit hors
  de son client généré (`Relecture.auDessusDuPlancher`), sur une opération du plancher ;
- un JETON (`jetons`, `GET /x`) : une opération du plancher où l'app présente le jeton
  d'un appareil appairé (`jeton_appareil`, contrat 2.19.0), que son plancher ne déclarait
  pas encore.
- un ENVOI (`Schéma.champ` d'un corps de requête, l'Android, #4007) : le champ que l'app
  écrit, par opération (`envois`). L'inventaire ne tient pas les entrées facultatives
  (`inventaire.LIMITES`) : `envois_perdus` le cherche dans le corps que le serveur sert.
- une PAGE du site (`pages`, `/espace-cs`, l'iOS) : ce qu'ouvre une porte sans
  route. Elle ne fige rien — le contrat ne tient pas les pages — ; elle doit exister au front.
Les autres nouveautés de la release sur ces opérations n'en sont pas : l'app ne les a pas
compilées.

Une version peut porter PLUSIEURS greffes (l'iOS, une par porte), de la plus ancienne à la
plus récente : chacune se juge sur le plancher augmenté des précédentes (`promis`), que
`plancher` désigne alors. Un champ ajouté plus tard à une route déjà greffée se fige ainsi
comme sur une route du plancher.

Refusé à la déclaration (`extraire`) : ce qui est absent de `au_dessus`, ce qui est déjà
au plancher, un champ REQUIS (une installation plus ancienne ne le sert pas : l'app le
lit à son défaut) — sauf déclaré `facultatifs`, que l'app lit ainsi malgré la release
(`FACULTATIFS` de `plancher.env`) —, un champ qu'aucune réponse de l'app ne lit et
qu'aucun corps ne porte.

## Ce que la CI relit, et sans quoi

`purge-paquets.sh` retire les releases (et leur `openapi.json`) ; les étiquettes git, et
donc `reference.json` à chacune, restent. La CI (`verifier`) ne lit donc QUE les deux
références : routes, réponses et jetons se recalculent à l'identique ; les chemins d'un
champ doivent être au-dessus du plancher, au type de `au_dessus`, et nommer un champ
déclaré. 🔒 `tests/test_contrat_greffes.py` ; la concordance avec le dépôt de l'app :
`scripts/check_versions_en_circulation.py` (CI).
"""

from __future__ import annotations

import ast
import copy
import re
import shlex
from dataclasses import dataclass, replace

from app.contrat import inventaire as inv


@dataclass(frozen=True)
class Greffe:
    au_dessus: str  #: l'étiquette de la release du serveur d'où vient la greffe
    chemins: tuple[str, ...] = ()  #: les routes greffées (`/acces/admin/x`), toutes méthodes
    champs: tuple[str, ...] = ()  #: les champs facultatifs greffés, `Schéma.champ`
    #: les chemins relus hors du client, `GET /x → $.chemin` — figés au type de la référence,
    #: requis compris : plus strict que le décodage facultatif de l'app, sans risque pour elle
    reponses: tuple[str, ...] = ()
    jetons: tuple[str, ...] = ()  #: les opérations où l'app présente un jeton d'appareil
    #: les champs REQUIS à `au_dessus` que l'app lit facultatifs — figés au type de la
    #: référence : plus strict que l'app, sans risque pour elle
    facultatifs: tuple[str, ...] = ()
    pages: tuple[str, ...] = ()  #: les pages du site qu'ouvre une porte sans route (l'iOS)


def _chemin(operation: str) -> str:
    return operation.split(" ", 1)[1]


def _sans_champ(openapi: dict, schema: str, champ: str) -> dict:
    retire = copy.deepcopy(openapi)
    del retire["components"]["schemas"][schema]["properties"][champ]
    return retire


def _corps(openapi: dict, operation: str) -> dict[str | None, set[str]]:
    """Les champs du corps d'une opération, par schéma — au premier niveau."""
    methode, _, chemin = operation.partition(" ")
    defs = openapi.get("components", {}).get("schemas", {})
    contenu = openapi["paths"].get(chemin, {}).get(methode.lower(), {}).get("requestBody", {})
    champs: dict[str | None, set[str]] = {}
    for media in contenu.get("content", {}).values():
        sch = media.get("schema", {})
        for branche in [sch, *inv._variantes(sch, defs)[0]]:
            corps, nom = inv._resoudre(branche, defs)
            champs.setdefault(nom, set()).update(corps.get("properties", {}))
    return champs


def _routes(g: Greffe, plancher: dict, reference: dict) -> tuple[dict, list[str]]:
    operations, refus = {}, []
    for chemin in g.chemins:
        trouvees = [op for op in reference if _chemin(op) == chemin]
        if not trouvees:
            refus.append(f"route {chemin} : absente de {g.au_dessus}")
        for op in trouvees:
            if op in plancher:
                refus.append(f"route {op} : déjà au plancher — retirer la greffe")
            else:
                operations[op] = reference[op]
    return operations, refus


def _reponses(g: Greffe, plancher: dict, reference: dict) -> tuple[dict, list[str]]:
    reponses: dict[str, dict[str, str]] = {}
    refus = []
    for cible in g.reponses:
        op, _, c = cible.partition(" → ")
        type_ = reference.get(op, {}).get("reponse", {}).get(c)
        if op not in plancher:
            refus.append(f"réponse {cible} : l'opération n'est pas au plancher")
        elif c in plancher[op]["reponse"]:
            refus.append(f"réponse {cible} : déjà au plancher — retirer la greffe")
        elif type_ is None:
            refus.append(f"réponse {cible} : absente de {g.au_dessus}")
        else:
            reponses.setdefault(op, {})[c] = type_
    return reponses, refus


def _jetons(g: Greffe, plancher: dict, reference: dict) -> tuple[list[str], list[str]]:
    jetons, refus = [], []
    for op in g.jetons:
        if not reference.get(op, {}).get("jeton_appareil"):
            refus.append(f"jeton {op} : {g.au_dessus} n'y admet pas le jeton d'un appareil")
        elif op not in plancher:
            refus.append(f"jeton {op} : l'opération n'est pas au plancher")
        elif plancher[op].get("jeton_appareil"):
            refus.append(f"jeton {op} : déjà au plancher — retirer la greffe")
        else:
            jetons.append(op)
    return sorted(jetons), refus


def _champs(g: Greffe, plancher: dict, reference: dict, openapi: dict, routes: dict):
    reponses: dict[str, dict[str, str]] = {}
    envois: dict[str, list[str]] = {}
    refus = []
    schemas = openapi.get("components", {}).get("schemas", {})
    complet = inv.inventaire(openapi)
    corps = {op: _corps(openapi, op) for op in sorted(set(plancher) | set(routes))}
    for nom in g.facultatifs:
        schema, _, champ = nom.partition(".")
        if champ not in schemas.get(schema, {}).get("required", []):
            refus.append(f"facultatif {nom} : n'est pas requis à {g.au_dessus}")
    for nom in g.champs:
        schema, _, champ = nom.partition(".")
        if champ not in schemas.get(schema, {}).get("properties", {}):
            refus.append(f"champ {nom} : absent de {g.au_dessus}")
            continue
        if champ in schemas[schema].get("required", []) and nom not in g.facultatifs:
            refus.append(f"champ {nom} : requis à {g.au_dessus} — une greffe est facultative")
            continue
        sans = inv.inventaire(_sans_champ(openapi, schema, champ))
        lu = False
        for op in sorted(set(plancher) | set(routes)):
            if op not in complet:
                continue
            ajoutes = set(complet[op]["reponse"]) - set(sans.get(op, {}).get("reponse", {}))
            if op in routes:
                #  Lu par une route greffée : la route, figée entière, le protège déjà.
                lu = lu or bool(ajoutes)
                continue
            for c in sorted(ajoutes - set(plancher[op]["reponse"])):
                type_ = reference.get(op, {}).get("reponse", {}).get(c)
                if type_ is None:
                    refus.append(
                        f"champ {nom} : {op} → {c} absent de la référence de {g.au_dessus}"
                    )
                    continue
                reponses.setdefault(op, {})[c] = type_
                lu = True
        ecrivent = [op for op, champs in corps.items() if champ in champs.get(schema, ())]
        for op in ecrivent:
            envois.setdefault(op, []).append(champ)
        if not lu and not ecrivent:
            refus.append(f"champ {nom} : aucune réponse de l'app ne le lit, ou déjà au plancher")
    return reponses, envois, refus


def extraire(
    greffe: Greffe, plancher: dict[str, dict], reference: dict[str, dict], openapi: dict | None
) -> tuple[dict, list[str]]:
    """PURE. La greffe figée, et les refus : `plancher` est le contrat figé de la version,
    `reference` et `openapi` ceux de la release `au_dessus` (`openapi` n'est lu que pour
    les `champs`).

    Rend `({"au_dessus", "operations", "reponses", "jetons"}, refus)` — `operations` : les
    routes greffées, entières ; `reponses` : par opération, les chemins de réponse
    greffés ; `jetons` : les opérations où le jeton d'un appareil est greffé ; et, s'il y
    en a, `envois` : par opération, les champs du corps que l'app écrit."""
    operations, refus = _routes(greffe, plancher, reference)
    reponses, r = _reponses(greffe, plancher, reference)
    jetons, rj = _jetons(greffe, plancher, reference)
    refus += r + rj
    envois: dict[str, list[str]] = {}
    if greffe.champs and openapi is None:
        refus.append(
            f"champs {' '.join(greffe.champs)} : l'openapi.json de {greffe.au_dessus} manque"
        )
    elif greffe.champs:
        par_champ, envois, rc = _champs(greffe, plancher, reference, openapi, operations)
        refus += rc
        for op, chemins in par_champ.items():
            reponses.setdefault(op, {}).update(chemins)
    fige = {"au_dessus": greffe.au_dessus, "operations": operations, "reponses": reponses}
    return {**fige, "jetons": jetons, **({"envois": envois} if envois else {})}, refus


def _nomme(chemin: str, champ: str) -> bool:
    return re.search(rf"\.{re.escape(champ)}(\[\]|\.|$)", chemin) is not None


def verifier(
    greffe: Greffe, fige: dict, plancher: dict[str, dict], reference: dict[str, dict]
) -> list[str]:
    """PURE. Ce qui sépare la greffe figée de ce que la référence de `au_dessus` en donne —
    sans l'`openapi.json` de la release, que la purge retire. Vide = conforme."""
    attendu, refus = extraire(replace(greffe, champs=()), plancher, reference, None)
    if refus:
        return refus
    ecarts = [
        f"{cle} : figé différent de ce que {greffe.au_dessus} en donne"
        for cle in ("au_dessus", "operations", "jetons")
        if fige.get(cle) != attendu[cle]
    ]
    for op, chemins in attendu["reponses"].items():
        ecarts += [
            f"réponse {op} → {c} : absente du figé"
            for c, t in chemins.items()
            if fige["reponses"].get(op, {}).get(c) != t
        ]
    noms = [n.partition(".")[2] for n in greffe.champs]
    facultatifs = {n.partition(".")[2] for n in greffe.facultatifs}
    envoyes = {c for champs in fige.get("envois", {}).values() for c in champs}
    ecarts += [
        f"envoi {op} ← {c} : opération inconnue de l'app, ou champ non déclaré"
        for op, champs in fige.get("envois", {}).items()
        for c in champs
        if op not in {**plancher, **fige["operations"]} or c not in noms
    ]
    for op, chemins in fige["reponses"].items():
        for c, t in chemins.items():
            if attendu["reponses"].get(op, {}).get(c) == t:
                continue
            if op not in plancher or c in plancher[op]["reponse"]:
                ecarts.append(f"{op} → {c} : pas au-dessus du plancher")
            elif reference.get(op, {}).get("reponse", {}).get(c) != t:
                ecarts.append(f"{op} → {c} : type différent de la référence de {greffe.au_dessus}")
            elif not any(_nomme(c, n) for n in noms):
                ecarts.append(f"{op} → {c} : ne nomme aucun champ déclaré")
            elif any(c.endswith("." + n) for n in noms if n not in facultatifs) and not (
                t.endswith("?")
            ):
                ecarts.append(f"{op} → {c} : requis — une greffe est facultative")
    lus = [c for chemins in fige["reponses"].values() for c in chemins] + [
        c for op in fige["operations"].values() for c in op["reponse"]
    ]
    ecarts += [
        f"champ {nom} : figé nulle part"
        for nom, n in zip(greffe.champs, noms, strict=True)
        if n not in envoyes and not any(_nomme(c, n) for c in lus)
    ]
    return ecarts


def promis(plancher: dict[str, dict], greffes: list[dict]) -> dict[str, dict]:
    """PURE. Le contrat promis à une version : le figé du plancher, augmenté de ses greffes
    figées. Une opération du plancher garde ses entrées : seule sa réponse s'augmente, et
    l'admission du jeton d'un appareil s'y pose."""
    contrat = dict(plancher)
    for greffe in greffes:
        contrat.update(greffe["operations"])
        for op, chemins in greffe["reponses"].items():
            contrat[op] = {**contrat[op], "reponse": {**contrat[op]["reponse"], **chemins}}
        for op in greffe["jetons"]:
            contrat[op] = {**contrat[op], "jeton_appareil": True}
    return contrat


def envois_perdus(greffes: list[dict], openapi: dict) -> list[str]:
    """PURE. Les champs que l'app écrit et que le corps servi ne connaît plus : le serveur
    les ignorerait sans un mot, et la saisie serait perdue. Vide = conforme."""
    return [
        f"{op} ← corps.{champ}"
        for greffe in greffes
        for op, champs in greffe.get("envois", {}).items()
        for champ in champs
        if champ not in set().union(*_corps(openapi, op).values())
    ]


#: Les clés d'un `plancher.env` que la déclaration recopie ; les autres (RAISON…) ne se
#: lisent pas : une citation mal fermée y rendrait tout le contrôle INCONNU.
CLES_PLANCHER_ENV = ("PLANCHER", "AU_DESSUS", "GREFFES", "CHAMPS", "FACULTATIFS")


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
            FACULTATIFS=" ".join(g.facultatifs),
        )
    return [
        f"{nom} : {cle} déclaré « {attendu} », « {valeurs.get(cle, '')} » à l'étiquette "
        f"{etiquette} (contrat/plancher.env)"
        for cle, attendu in declare.items()
        if valeurs.get(cle, "") != attendu
    ]


def refiger(
    greffe: Greffe,
    existants: list[dict],
    plancher: dict[str, dict],
    reference: dict[str, dict],
    lire_openapi,
) -> tuple[dict, list[str]]:
    """Le figé d'une greffe pour `--figer-greffes` : l'existant de même `au_dessus` s'il est
    conforme (`verifier`), sinon extrait — l'`openapi.json` de la release n'est lu
    (`lire_openapi()`) que pour des `champs` à extraire : une release purgée ne bloque pas
    le figement des autres greffes (#3748)."""
    for fige in existants:
        if fige.get("au_dessus") == greffe.au_dessus and not verifier(
            greffe, fige, plancher, reference
        ):
            return fige, []
    return extraire(greffe, plancher, reference, lire_openapi() if greffe.champs else None)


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
        and not any(g.au_dessus == e and (g.jetons or g.reponses or g.pages) for g in greffes)
    ]
    return ecarts
