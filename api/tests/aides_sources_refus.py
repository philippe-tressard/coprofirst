"""Les phrases qu'une RÈGLE rend comme motif de refus, lues dans son code (#3307).

Un refus levé par une variable (`raise HTTPException(422, refus)`) n'a pas de texte au
point de levée : `aides_messages_api` le classe `dynamique`. Mais la variable vient
souvent d'une règle qui rend une phrase écrite (`refus_niveau`, `motif_de_refus`…), et le
gestionnaire de l'API la traduit dès qu'elle est au catalogue. Ce module relit, dans le
code de la règle, ce qu'elle peut rendre :

- un texte littéral, une f-string (ramenée à son gabarit), une constante de module en
  MAJUSCULES, ou chaque valeur d'un dictionnaire constant (`REFUSEES[cle]`) ;
- les deux branches d'un `a if c else b` et d'un `a or b` ;
- l'élément d'un tuple rendu (`return STATUT, refus` lu au rang 1), et une variable locale
  par ses affectations ;
- l'appel d'une autre fonction du même module, suivi (`_calculer(…)[1]`) ;
- une liste littérale, et la jointure d'une liste (`", ".join(errors)`), élément par élément.

Une forme qu'il ne sait pas lire est rendue comme `illisible` : le contrôle échoue au lieu de
croire la règle couverte (`standards/04` §2).
"""

from __future__ import annotations

import ast
import importlib
import inspect
import re
import textwrap
from dataclasses import dataclass

from tests.aides_ast import affectations
from tests.aides_messages_api import _MOT, gabarit


@dataclass(frozen=True)
class Source:
    """Une règle qui rend le motif : son nom vu depuis le module qui lève, et le rang du
    motif quand elle rend un tuple (`refus_avant_envoi` → `(statut, motif)`)."""

    nom: str
    rang: int | None = None


#: Les `detail` dynamiques dont le texte vient d'une règle qu'on relit : la clé de
#: `DYNAMIQUES` (module qui lève, expression) → les règles qui la produisent. Une entrée
#: ici sort de `DYNAMIQUES` — c'est ce qui en baisse le plafond.
SOURCES_DES_MOTIFS: dict[str, tuple[Source, ...]] = {
    "auth/appartenance.py:refus": (Source("app.utils.retour_lot.refus_de_rendre"),),
    "auth/cle_maintenance.py:trop_faible": (Source("defaut_du_secret"),),
    "utils/acces_passation.py:motif": (Source("motif_non_transferable"),),
    "routers/config.py:refus": (
        Source("reglages.refus_d_ecriture"),
        #  `_VALIDATEURS[cle](valeur)` : chaque valeur du dictionnaire.
        Source("whatsapp.refus_adresse_bridge"),
        Source("courriel_delegation.refus_des_delegations"),
        Source("refus_d_activation"),
    ),
    "routers/lots_etat_descriptif.py:refus[1]": (
        Source("app.utils.llm_limites.refus_avant_envoi", 1),
    ),
    "routers/reglement_transcriptions.py:refus[1]": (
        Source("app.utils.llm_limites.refus_avant_envoi", 1),
    ),
    "routers/masquages.py:motif": (Source("motif_de_refus"),),
    "utils/communaute.py:motif": (Source("motif_de_refus"),),
    "routers/patrimoine.py:trop_bas": (
        Source("refus_niveau"),
        Source("nouveaux_trop_profonds"),
    ),
    "routers/patrimoine_branche.py:refus": (
        Source("refus_duplication"),
        Source("refus_copie"),
    ),
    "routers/patrimoine_branche.py:refus_deplacement(noeud, tous, body.sens, racine)": (
        Source("refus_deplacement"),
    ),
    "routers/uploads.py:message_format_refuse(file.content_type, file.filename, attendus)": (
        Source("message_format_refuse"),
    ),
    "utils/fichiers.py:message_format_refuse(annonce, nom_origine, regles.extensions)": (
        Source("message_format_refuse"),
    ),
    "utils/versement_transfert.py:refus_affaire_close(cible.numero)": (
        Source("refus_affaire_close"),
    ),
}


def _module(rel: str):
    return importlib.import_module("app." + rel.removesuffix(".py").replace("/", "."))


def _objet(module, nom: str):
    """La règle par son nom vu du module qui lève ; `app.…` pour un import fait dans la
    fonction (`from app.utils import llm_limites` au corps d'une route)."""
    if nom.startswith("app."):
        chemin, _, nom = nom.rpartition(".")
        return getattr(importlib.import_module(chemin), nom)
    objet = module
    for partie in nom.split("."):
        objet = getattr(objet, partie)
    return objet


def _arbre(fonction) -> ast.FunctionDef:
    source = textwrap.dedent(inspect.getsource(fonction))
    noeud = ast.parse(source).body[0]
    assert isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)), fonction
    return noeud


def _propres(fonction: ast.AST):
    """Les nœuds de la fonction, sans descendre dans une fonction ou une lambda
    imbriquée : leurs `return` ne sont pas ceux de la règle."""
    a_voir = list(ast.iter_child_nodes(fonction))
    while a_voir:
        noeud = a_voir.pop()
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        yield noeud
        a_voir.extend(ast.iter_child_nodes(noeud))


class _Lecteur:
    """Relit les textes qu'une fonction rend ; `illisibles` garde ce qu'il n'a pas su lire."""

    def __init__(self) -> None:
        self.textes: list[tuple[str, str]] = []
        self.illisibles: list[str] = []
        #: Les gabarits rendus, à relire valeur par valeur (`aides_valeurs_gabarits`, #3532) :
        #: `(f-string, module, locales, première ligne de la fonction moins un)`.
        self.gabarits: list[tuple[ast.JoinedStr, object, dict, int]] = []
        self._decalage = 0
        self._vues: set[tuple[str, int | None]] = set()

    def fonction(self, fonction, rang: int | None) -> None:
        cle = (f"{fonction.__module__}.{fonction.__qualname__}", rang)
        if cle in self._vues:
            return
        self._vues.add(cle)
        arbre = _arbre(fonction)
        module = inspect.getmodule(fonction)
        locales = affectations(_propres(arbre))
        decalage, self._decalage = self._decalage, inspect.getsourcelines(fonction)[1] - 1
        for noeud in _propres(arbre):
            if isinstance(noeud, ast.Return) and noeud.value is not None:
                self.expression(noeud.value, module, locales, rang)
        self._decalage = decalage

    def expression(self, expr: ast.expr, module, locales, rang: int | None) -> None:
        if rang is not None and isinstance(expr, ast.Tuple):
            if len(expr.elts) > rang:
                self.expression(expr.elts[rang], module, locales, None)
            return
        if isinstance(expr, ast.Constant):
            if isinstance(expr.value, str) and expr.value:
                self.textes.append(("phrase", expr.value))
            elif not (expr.value is None or expr.value == ""):
                self.illisibles.append(ast.unparse(expr))
            return
        if isinstance(expr, ast.JoinedStr):
            texte = gabarit(expr, module)
            if "{" not in texte:
                self.textes.append(("phrase", texte))
            elif _MOT.search(re.sub(r"\{[a-z0-9_]+\}", "", texte)):
                self.textes.append(("gabarit", texte))
                self.gabarits.append((expr, module, locales, self._decalage))
            else:
                self.illisibles.append(ast.unparse(expr))
            return
        if isinstance(expr, ast.IfExp):
            self.expression(expr.body, module, locales, rang)
            self.expression(expr.orelse, module, locales, rang)
            return
        if isinstance(expr, ast.BoolOp):
            for valeur in expr.values:
                self.expression(valeur, module, locales, rang)
            return
        if isinstance(expr, ast.Name):
            constante = getattr(module, expr.id, None)
            if expr.id.isupper() and isinstance(constante, str):
                self.textes.append(("phrase", constante))
            elif expr.id in locales:
                for valeur in locales[expr.id]:
                    self.expression(valeur, module, locales, rang)
            else:
                self.illisibles.append(ast.unparse(expr))
            return
        if isinstance(expr, ast.Subscript):
            base = expr.value
            table = getattr(module, base.id, None) if isinstance(base, ast.Name) else None
            if isinstance(table, dict) and all(isinstance(v, str) for v in table.values()):
                self.textes += [("phrase", v) for v in table.values()]
                return
            indice = expr.slice
            if isinstance(indice, ast.Constant) and isinstance(indice.value, int):
                self.expression(base, module, locales, indice.value)
                return
            self.illisibles.append(ast.unparse(expr))
            return
        if isinstance(expr, ast.List):
            #  Une liste de fragments (`errors = []` puis `errors.append(…)`, #3523).
            for element in expr.elts:
                self.expression(element, module, locales, None)
            return
        if (
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Attribute)
            and expr.func.attr == "join"
            and len(expr.args) == 1
        ):
            #  `", ".join(errors)` : chaque élément joint.
            self.expression(expr.args[0], module, locales, None)
            return
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name):
            appelee = getattr(module, expr.func.id, None)
            if inspect.isfunction(appelee):
                self.fonction(appelee, rang)
                return
        self.illisibles.append(ast.unparse(expr))


def textes_des_sources(rel: str, sources: tuple[Source, ...]) -> tuple[list, list]:
    """Les `(nature, texte)` que peuvent rendre les règles d'une levée, et l'illisible."""
    lecteur = _Lecteur()
    module = _module(rel)
    for source in sources:
        lecteur.fonction(_objet(module, source.nom), source.rang)
    return lecteur.textes, lecteur.illisibles


def _appels_rendus(expr: ast.expr) -> list[ast.Call]:
    """Les appels dont la VALEUR est rendue — pas ceux qui calculent un argument ou
    une condition (`session.exec(…)`, `v.strip()`)."""
    if isinstance(expr, ast.Call):
        return [expr]
    if isinstance(expr, ast.BoolOp):
        return [a for v in expr.values for a in _appels_rendus(v)]
    if isinstance(expr, ast.IfExp):
        return _appels_rendus(expr.body) + _appels_rendus(expr.orelse)
    return []


def _producteurs_d_un_appel(appel: ast.Call, module) -> list[str]:
    """Les noms des fonctions qu'un appel exécute : la sienne, ou, pour un appel lu
    dans un dictionnaire de module (`_VALIDATEURS[cle](v)`), chacune de ses valeurs —
    une lambda par les appels de son corps."""
    f = appel.func
    if isinstance(f, ast.Subscript) and isinstance(f.value, ast.Name):
        source = textwrap.dedent(inspect.getsource(module))
        for noeud in ast.parse(source).body:
            cibles = noeud.targets if isinstance(noeud, ast.Assign) else []
            if any(isinstance(c, ast.Name) and c.id == f.value.id for c in cibles):
                if not isinstance(noeud.value, ast.Dict):
                    return [ast.unparse(f)]
                noms = []
                for valeur in noeud.value.values:
                    if isinstance(valeur, ast.Lambda):
                        noms += [ast.unparse(c.func) for c in _appels_rendus(valeur.body)]
                    elif valeur is not None:
                        noms.append(ast.unparse(valeur))
                return noms
        return [ast.unparse(f)]
    return [ast.unparse(f)]


def producteurs_non_relus(cle: str, sources: tuple[Source, ...]) -> list[str]:
    """Ce qui produit le `detail` d'une levée déclarée sans être une `Source` relue.

    Pour chaque levée du module dont l'expression est celle de la clé, les appels qui
    affectent sa variable dans la fonction englobante (ou l'appel même, quand la clé en
    est un). Sans ce relevé, la clé `fichier:variable` couvrirait sans un mot un
    `refus = autre_regle()` ajouté plus tard au même fichier.
    """
    rel, expression = cle.split(":", 1)
    module = _module(rel)
    arbre = ast.parse(textwrap.dedent(inspect.getsource(module)))
    relues = {s.nom.rsplit(".", 1)[-1] for s in sources}
    ignores = {"str", "len", "sorted", "set", "list", "tuple", "dict", "bool"}
    manquants: list[str] = []
    for fonction in ast.walk(arbre):
        if not isinstance(fonction, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for noeud in _propres(fonction):
            if not (isinstance(noeud, ast.Raise) and isinstance(noeud.exc, ast.Call)):
                continue
            arguments = noeud.exc.args[1:2] or [
                k.value for k in noeud.exc.keywords if k.arg == "detail"
            ]
            if not arguments or ast.unparse(arguments[0]) != expression:
                continue
            detail = arguments[0]
            if isinstance(detail, ast.Subscript):
                detail = detail.value
            if isinstance(detail, ast.Call):
                valeurs = [detail]
            elif isinstance(detail, ast.Name):
                valeurs = affectations(_propres(fonction)).get(detail.id, [])
            else:
                valeurs = []
            for valeur in valeurs:
                for appel in _appels_rendus(valeur):
                    for nom in _producteurs_d_un_appel(appel, module):
                        if nom.rsplit(".", 1)[-1] not in relues | ignores:
                            manquants.append(nom)
    return sorted(set(manquants))
