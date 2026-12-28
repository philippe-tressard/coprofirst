"""Ce que l'API lève comme refus, lu dans le code : la matière du garde-fou du catalogue (#3297).

Chaque `HTTPException(…)` de `app/` porte un `detail`. Ce module le classe :

- `phrase` : une chaîne littérale, ou une constante de module qu'on relit en important
  le module — la phrase française exacte que le catalogue doit connaître ;
- `gabarit` : une f-string, ramenée à son gabarit (`Le lot {numero} n'est pas le vôtre`),
  chaque valeur nommée d'après l'expression qui la porte (`lot.numero` → `numero`) ;
- `dynamique` : tout le reste (une variable locale, `str(exc)`, une concaténation) — le
  texte ne se lit qu'à l'exécution ; il se déclare, sous un plafond qui ne fait que baisser.

Un objet `{"code", "message"}` est une `phrase` par son `message`.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import re
from dataclasses import dataclass

from tests.aides_ast import affectations
from tests.aides_sources import modules_app

_NOM = re.compile(r"[^a-z0-9_]+")

#: Un gabarit doit garder un mot à lui : `{motif}{motif_2}.` reconnaîtrait toute phrase.
_MOT = re.compile(r"[A-Za-zÀ-ÿ]{3,}")

#: Les fonctions qui reçoivent un texte et le lèvent dans un refus : `(module, fonction,
#: paramètre)` → nature. `phrase` : le message entier ; `nom` : une valeur placée dans un
#: gabarit (`{libelle} introuvable`), traduite par la table des textes. Une porte peut en
#: porter deux (`exiger_objet_autorise` : le nom de l'objet, et son refus, #3532).
PORTES: dict[tuple[str, str, str], str] = {
    ("app.utils.recuperer", "premier_ou_404", "detail"): "phrase",
    ("app.utils.recuperer", "connu_ou_404", "detail"): "phrase",
    ("app.utils.recuperer", "present_ou_404", "detail"): "phrase",
    ("app.auth.deps", "exiger_moderateur", "motif"): "phrase",
    ("app.utils.lignes_proposees", "rattacher_les_lignes", "refus"): "phrase",
    ("app.utils.recuperer", "ou_404", "libelle"): "nom",
    ("app.utils.recuperer", "fichier_ou_404", "libelle"): "nom",
    ("app.auth.appartenance", "exiger_cible_visible", "libelle"): "nom",
    ("app.auth.appartenance", "exiger_objet_autorise", "libelle"): "nom",
    ("app.auth.appartenance", "exiger_objet_autorise", "refus"): "phrase",
    ("app.auth.deps", "exiger_non_externe", "geste"): "nom",
    ("app.routers.compteurs", "_servir_fichier_prive", "libelle"): "nom",
    #  La fabrique des routes de réponses : « Annonce », « Idée », relayés à
    #  `exiger_cible_visible` (#3532).
    ("app.routers.reponses_communaute", "enregistrer_routes_reponses", "libelle"): "nom",
}


def _rangs_des_portes() -> dict[str, list[tuple[str, str, int, str | None]]]:
    """Par nom de fonction : `(nature, paramètre, rang, défaut textuel)` de chaque paramètre."""
    rangs: dict[str, list[tuple[str, str, int, str | None]]] = {}
    for (module, fonction, parametre), nature in PORTES.items():
        rangs.setdefault(fonction, []).append(
            (nature, parametre, *_parametre(module, fonction, parametre))
        )
    return rangs


def _argument(appel: ast.Call, parametre: str, rang: int) -> ast.expr | None:
    """L'argument passé à `parametre` : par son nom, sinon par son rang."""
    expr = next((m.value for m in appel.keywords if m.arg == parametre), None)
    if expr is None and len(appel.args) > rang:
        expr = appel.args[rang]
    return expr


@dataclass(frozen=True)
class Detail:
    rel: str  #: le module, relatif à `app/`
    ligne: int
    nature: str  #: `phrase`, `gabarit` ou `dynamique`
    texte: str  #: la phrase, le gabarit, ou l'expression (`dynamique`)

    @property
    def cle(self) -> str:
        """L'identité stable d'un détail dynamique : le module et l'expression, sans ligne."""
        return f"{self.rel}:{self.texte}"


def _nom_de(expr: ast.expr) -> str:
    """Le nom d'une valeur d'f-string : ce qu'elle désigne, pas comment elle se calcule."""
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        return expr.attr
    if isinstance(expr, ast.Subscript):
        tranche = expr.slice
        if isinstance(tranche, ast.Constant) and isinstance(tranche.value, str):
            return tranche.value
        return _nom_de(expr.value)
    if isinstance(expr, ast.Call):
        fonction = expr.func
        if isinstance(fonction, ast.Attribute):
            if fonction.attr == "join" and expr.args:
                return _nom_de(expr.args[0])
            if fonction.attr in {"strip", "upper", "lower", "capitalize", "title"}:
                return _nom_de(fonction.value)
            return fonction.attr
        if isinstance(fonction, ast.Name):
            if fonction.id in {"len", "str", "sorted"} and expr.args:
                return _nom_de(expr.args[0])
            return fonction.id
    return "valeur"


def gabarit(fstring: ast.JoinedStr, module=None) -> str:
    """`f"Le lot {lot.numero} n'est pas le vôtre"` → `Le lot {numero} n'est pas le vôtre`.

    Un nom qui revient prend un suffixe (`{libelle}`, `{libelle_2}`) : chaque valeur garde
    sa place dans la traduction. Une CONSTANTE de module (`{PARENT_INCONNU}`) est une
    phrase du code, pas une valeur : elle s'écrit en clair dans le gabarit.
    """
    texte, _ = gabarit_et_valeurs(fstring, module)
    return texte


def gabarit_et_valeurs(
    fstring: ast.JoinedStr, module=None
) -> tuple[str, list[tuple[str, ast.expr]]]:
    """`gabarit`, et chaque valeur placée : son nom dans le gabarit, et son expression —
    ce que relit le contrôle des valeurs d'un gabarit (`aides_valeurs_gabarits`, #3523)."""
    morceaux: list[str] = []
    valeurs: list[tuple[str, ast.expr]] = []
    vus: dict[str, int] = {}
    for partie in fstring.values:
        if isinstance(partie, ast.Constant):
            morceaux.append(str(partie.value))
            continue
        assert isinstance(partie, ast.FormattedValue)
        constante = _constante(module, partie.value)
        if constante is not None and partie.format_spec is None and partie.conversion == -1:
            morceaux.append(constante)
            continue
        nom = _NOM.sub("_", _nom_de(partie.value).lower()).strip("_") or "valeur"
        vus[nom] = vus.get(nom, 0) + 1
        nom = nom if vus[nom] == 1 else f"{nom}_{vus[nom]}"
        morceaux.append("{" + nom + "}")
        valeurs.append((nom, partie.value))
    return "".join(morceaux), valeurs


def _constante(module, expr: ast.expr) -> str | None:
    """La valeur d'une constante de module en MAJUSCULES, si c'en est une."""
    if module is None or not isinstance(expr, ast.Name) or not expr.id.isupper():
        return None
    valeur = getattr(module, expr.id, None)
    return valeur if isinstance(valeur, str) else None


def _module_importe(rel: str):
    return importlib.import_module("app." + rel.removesuffix(".py").replace("/", "."))


def _expression_du_detail(appel: ast.Call) -> ast.expr | None:
    for mot in appel.keywords:
        if mot.arg == "detail":
            return mot.value
    return appel.args[1] if len(appel.args) > 1 else None


def _classer(rel: str, expr: ast.expr) -> tuple[str, str]:
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return "phrase", expr.value
    if isinstance(expr, ast.JoinedStr):
        texte = gabarit(expr, _module_importe(rel))
        if "{" not in texte:
            return "phrase", texte
        litteral = re.sub(r"\{[a-z0-9_]+\}", "", texte)
        return ("gabarit", texte) if _MOT.search(litteral) else ("dynamique", ast.unparse(expr))
    if isinstance(expr, ast.Dict):
        for cle, valeur in zip(expr.keys, expr.values):
            if isinstance(cle, ast.Constant) and cle.value == "message":
                return _classer(rel, valeur)
    #  Une CONSTANTE de module seulement : une variable locale peut porter le nom d'une
    #  globale, et le contrôle se croirait couvert par la mauvaise phrase.
    constante = _constante(_module_importe(rel), expr)
    if constante is not None:
        return "phrase", constante
    return "dynamique", ast.unparse(expr)


def details_leves() -> list[Detail]:
    """Chaque `detail` d'une `HTTPException` levée dans `app/`, classé."""
    trouves: list[Detail] = []
    for module in modules_app():
        for noeud in ast.walk(module.arbre):
            if not isinstance(noeud, ast.Call):
                continue
            nom = getattr(noeud.func, "id", getattr(noeud.func, "attr", None))
            if nom != "HTTPException":
                continue
            expr = _expression_du_detail(noeud)
            if expr is None:
                continue
            nature, texte = _classer(module.rel, expr)
            trouves.append(Detail(module.rel, noeud.lineno, nature, texte))
    return trouves


#: Les décorateurs d'un validateur Pydantic : son `ValueError` part en 422 (#3307).
VALIDATEURS = frozenset({"field_validator", "model_validator", "validator"})


def _est_validateur(fonction: ast.AST) -> bool:
    for decorateur in getattr(fonction, "decorator_list", []):
        appel = decorateur.func if isinstance(decorateur, ast.Call) else decorateur
        if getattr(appel, "id", getattr(appel, "attr", None)) in VALIDATEURS:
            return True
    return False


def erreurs_de_validation() -> list[Detail]:
    """Chaque `ValueError` levé dans un validateur Pydantic de `app/`, classé (#3307).

    Une requête qui le déclenche reçoit un 422 dont le `msg` porte ce texte
    (`erreurs_globales.erreur_validation` le traduit s'il est au catalogue).
    """
    trouves: list[Detail] = []
    for module in modules_app():
        for fonction in ast.walk(module.arbre):
            if not isinstance(fonction, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not _est_validateur(fonction):
                continue
            for noeud in ast.walk(fonction):
                if not (isinstance(noeud, ast.Raise) and isinstance(noeud.exc, ast.Call)):
                    continue
                if getattr(noeud.exc.func, "id", None) != "ValueError" or not noeud.exc.args:
                    continue
                nature, texte = _classer(module.rel, noeud.exc.args[0])
                trouves.append(Detail(module.rel, noeud.lineno, nature, texte))
    return trouves


def _parametre(module: str, fonction: str, parametre: str) -> tuple[int, str | None]:
    """Le rang d'un paramètre d'une porte, et sa valeur par défaut si c'est un texte."""
    signature = inspect.signature(getattr(importlib.import_module(module), fonction))
    noms = list(signature.parameters)
    defaut = signature.parameters[parametre].default
    return noms.index(parametre), defaut if isinstance(defaut, str) else None


def arguments_des_portes() -> list[Detail]:
    """Les textes littéraux passés aux `PORTES` (et leurs valeurs par défaut), classés.

    Nature `phrase` ou `nom` ; un argument qui n'est pas un littéral est `dynamique`.
    """
    rangs = _rangs_des_portes()
    trouves = [
        Detail(module.replace(".", "/") + ".py", 0, nature, defaut)
        for (module, fonction, parametre), nature in PORTES.items()
        if (defaut := _parametre(module, fonction, parametre)[1])
    ]
    for module in modules_app():
        for noeud in ast.walk(module.arbre):
            if not isinstance(noeud, ast.Call):
                continue
            nom = getattr(noeud.func, "id", getattr(noeud.func, "attr", None))
            for nature, parametre, rang, _ in rangs.get(nom, ()):
                expr = _argument(noeud, parametre, rang)
                if expr is None:
                    continue
                classe, texte = _classer(module.rel, expr)
                #  Un nom composé (`f"Ticket {tid}"`) reste un nom : la table des textes le
                #  tient en gabarit, ses valeurs gardées (`messages_api.valeur_traduite`, #3532).
                if classe == "phrase" or classe == "gabarit" and nature == "nom":
                    classe = nature
                trouves.append(Detail(module.rel, noeud.lineno, classe, texte))
    return trouves


def relais_des_portes() -> set[tuple[str, int]]:
    """Les levées où une porte relaie SON paramètre : `(module, ligne)` (#3523).

    `premier_ou_404(…, detail)` lève `HTTPException(404, detail)` ; `exiger_objet_autorise
    (…, libelle)` passe `libelle` à `ou_404`. Le texte n'est pas calculé ailleurs : c'est
    l'argument de chaque appel de la porte, que `arguments_des_portes` lit déjà. Seul compte
    le paramètre relayé tel quel, dans le corps de la porte, vers une levée de même nature —
    `phrase` en `detail`, ou le même paramètre d'une autre porte.
    """
    rangs = _rangs_des_portes()
    relais: set[tuple[str, int]] = set()
    for (module, fonction, parametre), nature in PORTES.items():
        rel = module.removeprefix("app.").replace(".", "/") + ".py"
        arbre = next(m.arbre for m in modules_app() if m.rel == rel)
        corps = next(
            n
            for n in ast.walk(arbre)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == fonction
        )
        for appel in ast.walk(corps):
            if not isinstance(appel, ast.Call):
                continue
            nom = getattr(appel.func, "id", getattr(appel.func, "attr", None))
            if nom == "HTTPException" and nature == "phrase":
                relayes = [_expression_du_detail(appel)]
            else:
                relayes = [
                    _argument(appel, sien, rang)
                    for sa_nature, sien, rang, _ in rangs.get(nom, ())
                    if sa_nature == nature
                ]
            if any(isinstance(r, ast.Name) and r.id == parametre for r in relayes):
                relais.add((rel, appel.lineno))
    return relais


#: Les portes de la cloche (`utils/cloche`) et les arguments qu'elles rédigent dans la langue
#: du destinataire (#3298) ; `titre_notif` est le titre qu'un module passe à son aide d'envoi.
PORTES_DE_LA_CLOCHE: frozenset[str] = frozenset({"sonner", "sonner_systeme"})
CHAMPS_DE_LA_CLOCHE: frozenset[str] = frozenset({"titre", "corps", "titre_notif"})


def _nom_appele(appel: ast.Call) -> str | None:
    return getattr(appel.func, "id", getattr(appel.func, "attr", None))


def _branches(
    expr: ast.expr, valeurs: dict[str, list[ast.expr]], vus=frozenset()
) -> list[ast.expr]:
    """Les valeurs possibles d'une expression : `a or b`, `a if c else b`, et un nom local
    suivi jusqu'à ce qu'on lui a affecté dans la fonction."""
    if isinstance(expr, ast.BoolOp):
        return [v for valeur in expr.values for v in _branches(valeur, valeurs, vus)]
    if isinstance(expr, ast.IfExp):
        return _branches(expr.body, valeurs, vus) + _branches(expr.orelse, valeurs, vus)
    if isinstance(expr, ast.Name) and expr.id in valeurs and expr.id not in vus:
        return [
            v for valeur in valeurs[expr.id] for v in _branches(valeur, valeurs, vus | {expr.id})
        ]
    return [expr]


def _parametres(fonction) -> list[str]:
    """Les paramètres d'une fonction, positionnels puis nommés seulement (`*, titre_notif`)."""
    return [a.arg for a in fonction.args.args + fonction.args.kwonlyargs]


def _fonctions(arbre: ast.AST):
    return [n for n in ast.walk(arbre) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _relais() -> dict[str, dict[str, int]]:
    """Les fonctions qui passent un de leurs PARAMÈTRES à la cloche comme titre ou corps :
    `nom → {paramètre: rang}`. Leurs appelants écrivent le texte (`prevenir_gestionnaire`)."""
    relais: dict[str, dict[str, int]] = {}
    for module in modules_app():
        for fonction in _fonctions(module.arbre):
            parametres = _parametres(fonction)
            for appel in ast.walk(fonction):
                if not isinstance(appel, ast.Call) or _nom_appele(appel) not in PORTES_DE_LA_CLOCHE:
                    continue
                for mot in appel.keywords:
                    if mot.arg not in CHAMPS_DE_LA_CLOCHE:
                        continue
                    for branche in _branches(mot.value, {}):
                        if isinstance(branche, ast.Name) and branche.id in parametres:
                            relais.setdefault(fonction.name, {})[branche.id] = parametres.index(
                                branche.id
                            )
    return relais


def textes_de_la_cloche() -> list[Detail]:
    """Chaque titre et corps passé à la cloche dans `app/`, classé comme un `detail`.

    Lus : les arguments de `sonner`/`sonner_systeme` ; tout `titre_notif=` (le titre qu'un
    module prépare pour son aide d'envoi) ; les arguments des RELAIS, fonctions qui passent
    leur paramètre à la cloche. Un nom local se suit jusqu'à ce que la fonction lui affecte.
    Ce qui reste un nom (un paramètre, une constante d'un autre module) est `dynamique`.
    """
    relais = _relais()
    trouves: list[Detail] = []
    for module in modules_app():
        for fonction in _fonctions(module.arbre):
            valeurs = affectations(ast.walk(fonction))
            for appel in ast.walk(fonction):
                if not isinstance(appel, ast.Call):
                    continue
                nom = _nom_appele(appel)
                exprs: list[ast.expr] = []
                for mot in appel.keywords:
                    if mot.arg == "titre_notif" or (
                        mot.arg in CHAMPS_DE_LA_CLOCHE and nom in PORTES_DE_LA_CLOCHE
                    ):
                        exprs.append(mot.value)
                    elif nom in relais and mot.arg in relais[nom]:
                        exprs.append(mot.value)
                if nom in relais:
                    exprs += [appel.args[r] for r in relais[nom].values() if r < len(appel.args)]
                for expr in exprs:
                    if (
                        nom in relais
                        and isinstance(expr, ast.Name)
                        and expr.id in _parametres(fonction)
                    ):
                        continue  #  un relais qui relaie : ses appelants sont lus
                    for branche in _branches(expr, valeurs):
                        if (
                            nom in PORTES_DE_LA_CLOCHE
                            and isinstance(branche, ast.Name)
                            and branche.id in _parametres(fonction)
                            and fonction.name in relais
                        ):
                            continue  #  le paramètre d'un relais : lu chez ses appelants
                        nature, texte = _classer(module.rel, branche)
                        trouves.append(Detail(module.rel, appel.lineno, nature, texte))
    #  Un appel imbriqué dans deux fonctions (une fonction locale) est vu deux fois.
    return sorted(set(trouves), key=lambda d: (d.rel, d.ligne, d.texte))
