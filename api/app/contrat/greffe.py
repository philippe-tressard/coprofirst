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
- une MÉTHODE (`methodes`, `/route:methode`, #4357) qu'une route du plancher gagne : cette
  opération seule, entière. `METHODES` de l'Android, `METHODES_AJOUTEES` de l'iOS ;
- un CHAMP (`Schéma.champ`, l'Android) : les chemins de réponse qu'il ajoute —
  descendants compris — aux opérations du plancher, au type de la référence. Le schéma se
  lit dans l'`openapi.json` de la release, la référence ne nommant pas les schémas : il ne
  sert qu'à FIGER (`--figer-greffes`), tant que la release existe ;
- une RÉPONSE (`reponses`, `GET /x → $.chemin`, l'iOS) : un chemin qu'une app relit hors
  de son client généré (`Relecture.auDessusDuPlancher`), sur une opération du plancher ;
- une réponse ENRICHIE (`enrichies`, `/route:methode`, `REPONSES` de l'Android, #4397) : une
  opération du plancher rend au-dessus un schéma neuf, celui du plancher plus des champs, même
  requis — l'app ne l'appelle que derrière sa porte. Tout ce que la référence y rend de plus, ou de
  plus strict, se fige dans `reponses` ;
- un JETON (`jetons`, `GET /x`) : une opération du plancher où l'app présente le jeton
  d'un appareil appairé (`jeton_appareil`, contrat 2.19.0), que son plancher ne déclarait
  pas encore.
- un ENVOI (`Schéma.champ` d'un corps de requête, l'Android, #4007) : le champ que l'app
  écrit, par opération (`envois`). L'inventaire ne tient pas les entrées facultatives
  (`inventaire.LIMITES`) : `envois_perdus` le cherche dans le corps que le serveur sert.
- un CORPS (`corps`, la clé `CORPS` de l'Android, #4281) : une route du plancher dont le corps
  prend au-dessus un schéma neuf, celui du plancher plus des champs facultatifs. Tous ses
  champs se figent dans `envois`, ceux du plancher compris. Que le reste du schéma n'ait pas
  changé, le build de l'app le juge : la référence ne nomme pas les schémas.
- un PARAMÈTRE de requête (`parametres`) et une VALEUR d'énumération (`valeurs`), que l'app
  envoie à une route du plancher (#4310) : la règle vit dans `entrees_greffees`.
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
références : routes, méthodes, réponses (enrichies comprises) et jetons se recalculent à
l'identique ; les chemins d'un champ doivent être au-dessus du plancher, au type de `au_dessus`, et nommer un champ
déclaré ; d'un corps, elle ne sait que les champs requis, et qu'un facultatif s'y ajoute. 🔒 `tests/test_contrat_greffes.py` ; la concordance avec le dépôt de l'app :
`scripts/check_versions_en_circulation.py` (CI).
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, replace

from app.contrat import entrees_greffees as eg
from app.contrat import inventaire as inv

#: Les clés d'un figé que l'app ENVOIE, chacune par opération (`envois_perdus`).
ENVOYES = ("envois", "parametres", "valeurs")

#: `/route:methode`, la méthode comme l'`openapi.json` l'écrit — une faute de frappe est refusée.
_METHODE = re.compile(r"(/\S*):(get|post|put|patch|delete|head|options|trace)")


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
    methodes: tuple[str, ...] = ()  #: `/route:methode`, qu'une route du PLANCHER gagne
    enrichies: tuple[str, ...] = ()  #: `/route:methode` du PLANCHER, à la réponse enrichie
    pages: tuple[str, ...] = ()  #: les pages du site qu'ouvre une porte sans route (l'iOS)
    corps: tuple[str, ...] = ()  #: les routes du PLANCHER dont le corps prend un schéma neuf
    parametres: tuple[str, ...] = ()  #: `/route?parametre`, facultatif, d'une route du PLANCHER
    valeurs: tuple[str, ...] = ()  #: `Schéma.valeur`, qu'une énumération du PLANCHER gagne

    @property
    def lues_a_la_release(self) -> tuple[str, ...]:
        """Ce que la référence ne dit pas : seul l'`openapi.json` de la release le fige."""
        return self.champs + self.corps + self.parametres + self.valeurs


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


def _operation(quoi: str, cite: str, plancher: dict) -> tuple[str, str]:
    """L'opération que nomme `/route:methode`, et ce qui l'interdit, vide si rien."""
    forme = _METHODE.fullmatch(cite)
    if not forme:
        return "", f"{quoi} {cite} : ne s'écrit pas /route:methode"
    chemin, methode = forme.groups()
    hors = chemin not in map(_chemin, plancher)
    return f"{methode.upper()} {chemin}", f"{quoi} {cite}{eg.HORS_PLANCHER}" if hors else ""


def _methodes(g: Greffe, plancher: dict, reference: dict) -> tuple[dict, list[str]]:
    """Les méthodes greffées, figées comme une route : la référence les dit entières."""
    operations, refus = {}, []
    for cite in g.methodes:
        op, interdit = _operation("méthode", cite, plancher)
        if interdit:
            refus.append(interdit)
        elif op in plancher:
            refus.append(f"méthode {cite} : déjà au plancher — retirer la greffe")
        elif op not in reference:
            refus.append(f"méthode {cite} : absente de {g.au_dessus}")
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


def _enrichies(g: Greffe, plancher: dict, reference: dict) -> tuple[dict, list[str]]:
    """Ce que chaque réponse enrichie rend au-dessus du plancher, au type de la référence."""
    reponses, refus = {}, []
    for cite in g.enrichies:
        quoi = f"réponse enrichie {cite}"
        op, interdit = _operation("réponse enrichie", cite, plancher)
        if interdit:
            refus.append(interdit)
        elif op not in plancher:
            refus.append(f"{quoi} : la méthode n'est pas au plancher — elle se greffe")
        elif op not in reference:
            refus.append(f"{quoi} : absente de {g.au_dessus}")
        elif perdus := inv.comparer({op: plancher[op]}, {op: reference[op]}).retraits:
            refus.append(f"{quoi} : {g.au_dessus} n'y garde pas le plancher ({', '.join(perdus)})")
        else:
            #  Un champ seulement déprécié n'enrichit rien.
            bas = {c: inv._sans_marque(t) for c, t in plancher[op]["reponse"].items()}
            haut = reference[op]["reponse"]
            plus = {c: t for c, t in haut.items() if bas.get(c) != inv._sans_marque(t)}
            if plus:
                reponses[op] = plus
            else:
                refus.append(f"{quoi} : déjà au plancher — retirer la greffe")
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


def _requis(operation: dict) -> set[str]:
    """Les champs qu'un corps exige, tels que la référence les dit."""
    return {e.removeprefix("corps.") for e in operation["entree"] if e.startswith("corps.")}


def _corps_refuses(g: Greffe, plancher: dict, reference: dict) -> list[str]:
    """PURE. Les routes de `corps` qu'une version ne peut pas greffer, par les références seules."""
    refus = []
    for chemin in g.corps:
        operations = [op for op in plancher if _chemin(op) == chemin]
        if not operations:
            refus.append(f"corps {chemin}{eg.HORS_PLANCHER}")
        for op in operations:
            if op not in reference:
                refus.append(f"corps {op} : absente de {g.au_dessus}")
                continue
            exiges = _requis(reference[op]) - _requis(plancher[op])
            refus += [
                f"corps {op} : {c} requis à {g.au_dessus}, pas au plancher" for c in sorted(exiges)
            ]
    return refus


def _envois_des_corps(g: Greffe, plancher: dict, openapi: dict) -> tuple[dict, list[str]]:
    """Tous les champs que chaque corps greffé prend à `au_dessus`."""
    envois, refus = {}, []
    for chemin in g.corps:
        lus = {
            op: sorted(set().union(*_corps(openapi, op).values()))
            for op in plancher
            if _chemin(op) == chemin
        }
        lus = {op: champs for op, champs in lus.items() if champs}
        if not lus:
            refus.append(f"corps {chemin} : aucun champ lu à {g.au_dessus}")
        envois.update(lus)
    return envois, refus


def _corps_mal_figes(g: Greffe, plancher: dict, envois: dict) -> list[str]:
    """PURE. Ce qui manque au figé d'un corps greffé : un champ requis, ou celui qui le greffe."""
    ecarts = []
    for chemin in g.corps:
        #  Une méthode greffée sur la même route n'est pas au plancher : `operations` la tient.
        figes = {
            op: set(champs)
            for op, champs in envois.items()
            if _chemin(op) == chemin and op in plancher
        }
        if not any(champs - _requis(plancher[op]) for op, champs in figes.items()):
            ecarts.append(f"corps {chemin} : aucun champ au-dessus du plancher n'est figé")
        ecarts += [
            f"corps {op} : {c} requis, absent du figé"
            for op, champs in sorted(figes.items())
            for c in sorted(_requis(plancher[op]) - champs)
        ]
    return ecarts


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
            refus.append(f"champ {nom} : requis à {g.au_dessus}{eg.FACULTATIVE}")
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
    `Greffe.lues_a_la_release`).

    Rend `({"au_dessus", "operations", "reponses", "jetons"}, refus)` — `operations` : les
    routes et les méthodes greffées, entières ; `reponses` : par opération, les chemins de réponse
    greffés ; `jetons` : les opérations où le jeton d'un appareil est greffé ; et, s'il y
    en a, `envois` : par opération, les champs du corps que l'app écrit, puis `parametres` et
    `valeurs` (`entrees_greffees.figer`)."""
    operations, refus = _routes(greffe, plancher, reference)
    methodes, rm = _methodes(greffe, plancher, reference)
    operations.update(methodes)
    reponses, r = _reponses(greffe, plancher, reference)
    enrichies, ren = _enrichies(greffe, plancher, reference)
    for op, chemins in enrichies.items():
        reponses.setdefault(op, {}).update(chemins)
    jetons, rj = _jetons(greffe, plancher, reference)
    refus += rm + r + ren + rj + _corps_refuses(greffe, plancher, reference)
    refus += eg.refus_sans_release(greffe, plancher, reference)
    envois: dict[str, list[str]] = {}
    entrees: dict[str, dict] = {}
    if greffe.lues_a_la_release and openapi is None:
        refus.append(
            f"champs {' '.join(greffe.lues_a_la_release)} : l'openapi.json de "
            f"{greffe.au_dessus} manque"
        )
    elif greffe.lues_a_la_release:
        entrees, rp = eg.figer(greffe, plancher, operations, openapi)
        refus += rp
        par_champ, envois, rc = _champs(greffe, plancher, reference, openapi, operations)
        entiers, re_ = _envois_des_corps(greffe, plancher, openapi)
        envois.update(entiers)
        refus += rc + re_
        for op, chemins in par_champ.items():
            reponses.setdefault(op, {}).update(chemins)
    fige = {"au_dessus": greffe.au_dessus, "operations": operations, "reponses": reponses}
    return {**fige, "jetons": jetons, **({"envois": envois} if envois else {}), **entrees}, refus


def _nomme(chemin: str, champ: str) -> bool:
    return re.search(rf"\.{re.escape(champ)}(\[\]|\.|$)", chemin) is not None


def verifier(
    greffe: Greffe, fige: dict, plancher: dict[str, dict], reference: dict[str, dict]
) -> list[str]:
    """PURE. Ce qui sépare la greffe figée de ce que la référence de `au_dessus` en donne —
    sans l'`openapi.json` de la release, que la purge retire. Vide = conforme."""
    sans_release = replace(greffe, champs=(), corps=(), parametres=(), valeurs=())
    attendu, refus = extraire(sans_release, plancher, reference, None)
    refus += _corps_refuses(greffe, plancher, reference)
    refus += eg.refus_sans_release(greffe, plancher, reference)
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
        if op not in {**plancher, **fige["operations"]}
        or (c not in noms and _chemin(op) not in greffe.corps)
    ] + _corps_mal_figes(greffe, plancher, fige.get("envois", {}))
    ecarts += eg.mal_figees(greffe, fige, {**plancher, **fige["operations"]})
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
    """PURE. Ce que l'app envoie et que le serveur ne prend plus. Un champ du corps ou un
    paramètre serait ignoré sans un mot, une valeur refusée. Vide = conforme."""
    return [
        f"{op} ← corps.{champ}"
        for greffe in greffes
        for op, champs in greffe.get("envois", {}).items()
        for champ in champs
        if champ not in set().union(*_corps(openapi, op).values())
    ] + [perdu for greffe in greffes for perdu in eg.perdus(greffe, openapi)]


def refiger(
    greffe: Greffe,
    existants: list[dict],
    plancher: dict[str, dict],
    reference: dict[str, dict],
    lire_openapi,
) -> tuple[dict, list[str]]:
    """Le figé d'une greffe pour `--figer-greffes` : l'existant de même `au_dessus` s'il est
    conforme (`verifier`), sinon extrait — l'`openapi.json` de la release n'est lu
    (`lire_openapi()`) que pour ce qu'elle seule dit (`Greffe.lues_a_la_release`) : une release
    purgée ne bloque pas le figement des autres greffes (#3748)."""
    for fige in existants:
        if fige.get("au_dessus") == greffe.au_dessus and not verifier(
            greffe, fige, plancher, reference
        ):
            return fige, []
    openapi = lire_openapi() if greffe.lues_a_la_release else None
    return extraire(greffe, plancher, reference, openapi)
