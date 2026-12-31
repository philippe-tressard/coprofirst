"""Un paramètre et une valeur d'énumération qu'une app ENVOIE au-dessus de son plancher (#4310).

Deux natures de greffe (`greffe.Greffe`), pour une route du plancher ou greffée :
- un PARAMÈTRE (`parametres`, `/route?parametre`, la clé `PARAMETRES` de l'Android) : un
  paramètre de requête facultatif, neuf sur une route du plancher. Retiré, le serveur
  l'ignorerait sans un mot : `effacement_immediat` disparu, l'app annoncerait l'effacement
  d'un compte et déposerait une demande ;
- une VALEUR (`valeurs`, `Schéma.valeur`, la clé `VALEURS`) : ce qu'une énumération du
  plancher gagne. Retirée, le serveur refuserait la saisie. Elle se fige à chaque ENDROIT où
  une opération de l'app la prend (`corps.nouveau_statut`, `query:statut`) : le nom du schéma
  ne part pas sur le réseau, et un champ peut changer d'énumération sans que l'ancienne bouge.

La référence ne porte ni entrée facultative ni valeur d'énumération (`inventaire.LIMITES`) : ce
qu'on fige se lit dans l'`openapi.json` de la release, et se juge sur celui que le serveur sert
(`perdus`). La CI, sans la release, tient le reste : chaque greffe déclarée est figée, rien
d'autre ne l'est, et le paramètre n'est pas requis.

Ce qui n'est pas vu ici : « déjà au plancher », que le figé du plancher ne dit pas (le build de
l'app le refuse) ; une règle du serveur qui refuse une valeur que son schéma admet encore ; le
type d'un paramètre. Un endroit que la release ouvre à l'énumération sans que l'app l'emploie
se fige aussi : trop protéger, jamais trop peu.
🔒 `tests/test_contrat_entrees_greffees.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.contrat import inventaire as inv

#: Les refus que `greffe` et `reponses_greffees` prononcent aussi.
HORS_PLANCHER = " : la route n'est pas au plancher — une route neuve se greffe"
OPERATION_HORS_PLANCHER = " : l'opération n'est pas au plancher"
DEJA_AU_PLANCHER = " : déjà au plancher — retirer la greffe"
FACULTATIVE = " — une greffe est facultative"


@dataclass
class _Admis:
    """Ce qu'une entrée accepte : les énumérations nommées, leurs valeurs, ou tout texte."""

    schemas: set[str] = field(default_factory=set)
    valeurs: set = field(default_factory=set)
    libre: bool = False

    def retenir(self, corps: dict, noms: frozenset[str]) -> None:
        types = corps.get("type")
        if "enum" in corps or "const" in corps:
            self.schemas |= noms
            self.valeurs |= set(corps.get("enum", [corps.get("const")]))
        elif types is None:
            self.libre = "properties" not in corps or self.libre
        elif "string" in (types if isinstance(types, list) else [types]):
            self.libre = True


def _formes(sch: dict, defs: dict, noms: frozenset[str] = frozenset()):
    """Chaque forme qu'une entrée admet, avec les noms de schéma qui y mènent
    (`inventaire._variantes` les perd, et la greffe nomme l'énumération)."""
    corps, nom = inv._resoudre(sch, defs)
    if nom in noms:
        return
    noms = noms | {nom} if nom else noms
    branches = [b for cle in ("anyOf", "oneOf", "allOf") for b in corps.get(cle, [])]
    if not branches:
        yield corps, noms
    for branche in branches:
        yield from _formes(branche, defs, noms)


def _descendre(sch: dict, defs: dict, lieu: str, pile: frozenset, sortie: dict) -> None:
    """Chaque endroit sous `lieu` — un cycle de références s'arrête à sa première reprise."""
    for corps, noms in _formes(sch, defs):
        if noms & pile:
            continue
        sortie.setdefault(lieu, _Admis()).retenir(corps, noms)
        for champ, enfant in corps.get("properties", {}).items():
            _descendre(enfant, defs, f"{lieu}.{champ}", pile | noms, sortie)
        for cle, suffixe in (("items", "[]"), ("additionalProperties", ".{}")):
            if isinstance(corps.get(cle), dict):
                _descendre(corps[cle], defs, lieu + suffixe, pile | noms, sortie)


def _entrees(openapi: dict, operation: str) -> dict[str, _Admis]:
    """Toutes les entrées d'une opération, facultatives comprises : `query:nom`, `corps.nom`…"""
    methode, _, chemin = operation.partition(" ")
    defs = openapi.get("components", {}).get("schemas", {})
    op = openapi.get("paths", {}).get(chemin, {}).get(methode.lower(), {})
    sortie: dict[str, _Admis] = {}
    for p in op.get("parameters", []):
        _descendre(p.get("schema", {}), defs, f"{p['in']}:{p['name']}", frozenset(), sortie)
    for media in op.get("requestBody", {}).get("content", {}).values():
        _descendre(media.get("schema", {}), defs, "corps", frozenset(), sortie)
    return sortie


def _operations(cite: str, plancher: dict) -> tuple[list[str], str]:
    chemin, _, nom = cite.partition("?")
    return [op for op in plancher if op.split(" ", 1)[1] == chemin], nom


def refus_sans_release(greffe, plancher: dict, reference: dict) -> list[str]:
    """PURE. Ce que les seules références refusent d'une déclaration."""
    refus = []
    for cite in greffe.parametres:
        operations, nom = _operations(cite, plancher)
        if not nom or "?" in nom:
            refus.append(f"paramètre {cite} : ne s'écrit pas /route?parametre")
        elif not operations:
            refus.append(f"paramètre {cite}{HORS_PLANCHER}")
        elif any(f"query:{nom}" in reference.get(op, {}).get("entree", ()) for op in operations):
            refus.append(f"paramètre {cite} : requis à {greffe.au_dessus}{FACULTATIVE}")
    refus += [
        f"valeur {v} : ne s'écrit pas Schéma.valeur"
        for v in greffe.valeurs
        if not all(v.partition("."))
    ]
    return refus


def figer(greffe, plancher: dict, routes: dict, openapi: dict) -> tuple[dict, list[str]]:
    """PURE. `{"parametres": {op: [nom]}, "valeurs": {op: {endroit: [valeur]}}}` lus dans la
    release, chaque clé seulement si elle porte quelque chose ; et ce qui ne s'y trouve pas."""
    parametres: dict[str, list[str]] = {}
    valeurs: dict[str, dict[str, list[str]]] = {}
    refus = []
    entrees = {op: _entrees(openapi, op) for op in sorted({*plancher, *routes})}
    for cite in greffe.parametres:
        operations, nom = _operations(cite, plancher)
        prennent = [op for op in operations if f"query:{nom}" in entrees[op]]
        for op in prennent:
            parametres.setdefault(op, []).append(nom)
        if operations and nom and not prennent:
            refus.append(f"paramètre {cite} : absent de {greffe.au_dessus}")
    schemas = openapi.get("components", {}).get("schemas", {})
    for cite in greffe.valeurs:
        schema, _, valeur = cite.partition(".")
        if not valeur:
            continue
        if valeur not in schemas.get(schema, {}).get("enum", ()):
            refus.append(f"valeur {cite} : absente de {greffe.au_dessus}")
            continue
        prises = [
            (op, lieu) for op, e in entrees.items() for lieu in e if schema in e[lieu].schemas
        ]
        for op, lieu in prises:
            valeurs.setdefault(op, {}).setdefault(lieu, []).append(valeur)
        if not prises:
            refus.append(f"valeur {cite} : aucune entrée de l'app ne la prend")
    fige = {"parametres": parametres, "valeurs": valeurs}
    return {cle: x for cle, x in fige.items() if x}, refus


def mal_figees(greffe, fige: dict, connues: dict) -> list[str]:
    """PURE. Ce qui sépare le figé de la déclaration : figé sans être déclaré, sur une opération
    que l'app n'a pas (`connues`), ou déclaré et figé nulle part."""
    ecarts = []
    cites = {
        (op, f"{op.split(' ', 1)[-1]}?{nom}")
        for op, noms in fige.get("parametres", {}).items()
        for nom in noms
    }
    ecarts += [
        f"paramètre {op}?{cite.partition('?')[2]} : opération inconnue de l'app, ou non déclaré"
        for op, cite in sorted(cites)
        if op not in connues or cite not in greffe.parametres
    ]
    prises = [
        (op, lieu, valeur)
        for op, lieux in fige.get("valeurs", {}).items()
        for lieu, valeurs in lieux.items()
        for valeur in valeurs
    ]
    declarees = {v.partition(".")[2] for v in greffe.valeurs}
    ecarts += [
        f"valeur {op} ← {lieu} = {valeur} : opération inconnue de l'app, ou non déclarée"
        for op, lieu, valeur in prises
        if op not in connues or valeur not in declarees
    ]
    ecarts += [
        f"paramètre {c} : figé nulle part"
        for c in greffe.parametres
        if c not in {cite for _, cite in cites}
    ]
    figees = {valeur for _, _, valeur in prises}
    return ecarts + [
        f"valeur {v} : figée nulle part"
        for v in greffe.valeurs
        if v.partition(".")[2] not in figees
    ]


def perdus(fige: dict, openapi: dict) -> list[str]:
    """PURE. Ce que l'app envoie encore et que le serveur ne prend plus. Vide = conforme."""
    messages = [
        f"{op} ← query:{nom}"
        for op, noms in fige.get("parametres", {}).items()
        for nom in noms
        if f"query:{nom}" not in _entrees(openapi, op)
    ]
    for op, lieux in fige.get("valeurs", {}).items():
        servies = _entrees(openapi, op)
        for lieu, valeurs in lieux.items():
            admis = servies.get(lieu, _Admis())
            messages += [
                f"{op} ← {lieu} = {v}"
                for v in valeurs
                if not admis.libre and v not in admis.valeurs
            ]
    return messages
