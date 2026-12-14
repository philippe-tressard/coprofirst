"""Les refus dont le texte est le MESSAGE d'une exception du code : `HTTPException(400,
str(exc))` sous un `except ErreurLLM as exc` (#3307).

`aides_sources_refus` relit les règles qui RENDENT un motif (leurs `return`). Ici, le
producteur du texte est chaque `raise Classe(...)` de `app/`, sous-classes comprises :
leurs messages sont relus pour que le catalogue les tienne tous, et une levée déclarée
dans `SOURCES_DES_EXCEPTIONS` sort de `DYNAMIQUES` (`test_messages_api.py`).

Deux complétudes, sans lesquelles la déclaration couvrirait sans un mot :
- un argument de `raise` que la lecture ne sait pas relire se déclare dans
  `ARGUMENTS_RELUS`, avec la règle qui le produit ;
- chaque `except` qui sert la levée déclarée n'attrape que la classe déclarée (ou ses
  sous-classes) — un `except (ErreurLLM, AutreErreur)` ajouté plus tard échouerait.
"""

from __future__ import annotations

import ast
import importlib
from dataclasses import dataclass
from typing import Callable

from tests.aides_ast import affectations
from tests.aides_messages_api import gabarit
from tests.aides_sources import modules_app
from tests.aides_sources_refus import (
    Source,
    _arbre,
    _Lecteur,
    _module,
    _propres,
    textes_des_sources,
)


@dataclass(frozen=True)
class Levees:
    """Les messages d'une classe d'exception, et ce que la lecture n'a pas su relire."""

    nombre: int
    textes: list[tuple[str, str]]
    illisibles: list[str]
    #: Les gabarits qui placent le message d'une AUTRE exception (`{exc}`) : un fragment
    #: français, que la traduction de la phrase laisse tel quel.
    fragments: list[str]
    #: Les entrées d'`ARGUMENTS_RELUS` que ces levées ont servies : une entrée qu'aucune
    #: classe ne sert est périmée (`test_refus_des_exceptions.py`).
    relus: frozenset[str] = frozenset()


#: Les gabarits dont une valeur est le message d'une autre exception, gardé en français dans
#: la phrase anglaise, avec la raison. Une entrée qui ne sert plus fait échouer le test.
FRAGMENTS_FRANCAIS: dict[str, str] = {
    "Grille de {libelle} indisponible : {exc}": (
        "le motif de `tarif_sources.SourceIndisponible` (adresse, statut) : écran de "
        "l'administrateur ; sa traduction attend une exception structurée"
    ),
}


#: Les levées dont le `detail` est le message d'une exception : la clé de `DYNAMIQUES`
#: (module qui lève, expression) → la classe, par son chemin d'import.
SOURCES_DES_EXCEPTIONS: dict[str, str] = {
    cle: "app.utils.llm_fournisseurs.ErreurLLM"
    for cle in (
        "routers/assistant.py:str(exc)",
        "routers/config_llm.py:str(exc)",
        "routers/prestataires.py:str(exc)",
        "routers/suivi_affaires.py:str(exc)",
        "routers/suivi_affaires_fusions.py:str(exc)",
        "utils/question_reglement/production.py:str(exc)",
    )
} | {
    #  Des phrases entières, levées pour l'écran et servies telles quelles (#3514).
    "routers/lots_etat_descriptif.py:str(exc)": (
        "app.utils.etat_descriptif_application.EtatDescriptifRefuse"
    ),
    "routers/courriels_affaires.py:str(exc)": "app.utils.courriel_a_classer.NonClassable",
    #  Le motif de `whatsapp.refus_adresse_bridge`, relu par sa variable locale.
    "routers/config.py:str(e)": "app.utils.whatsapp.AdresseBridgeRefusee",
    #  Un geste de l'opérateur que les règles du registre refusent : l'écran des
    #  installations, lu dans la langue de l'opérateur (#3532).
    "routers/admin/installations.py:str(exc)": "app.registre.decisions.DecisionRefusee",
}

#: Le cas zéro, par classe : sous ce plancher, la lecture a cessé de voir ses levées. Une
#: classe déclarée sans plancher fait échouer le test (`test_refus_des_exceptions.py`).
PLANCHERS_DES_LEVEES: dict[str, int] = {
    "app.utils.llm_fournisseurs.ErreurLLM": 25,
    "app.utils.etat_descriptif_application.EtatDescriptifRefuse": 2,
    "app.utils.courriel_a_classer.NonClassable": 3,
    "app.utils.whatsapp.AdresseBridgeRefusee": 1,
    "app.registre.decisions.DecisionRefusee": 12,
}


def _diagnostics() -> tuple[list[tuple[str, str]], list[str]]:
    """Les phrases de `Fournisseur.diagnostiquer` : la table `DIAGNOSTICS` de chaque
    fournisseur. La méthode ne rend que l'explication de la table, ou rien — sinon, ce
    qu'elle rend d'autre est illisible."""
    from app.utils.llm_fournisseurs import Fournisseur

    arbre = _arbre(Fournisseur.diagnostiquer)
    rendus = {ast.unparse(n.value) for n in _propres(arbre) if isinstance(n, ast.Return)}
    illisibles = sorted(rendus - {"None", "explication"})
    classes, a_voir = [], [Fournisseur]
    while a_voir:
        c = a_voir.pop()
        classes.append(c)
        a_voir += c.__subclasses__()
    #  Une surcharge rendrait ses propres phrases, que la table ne dit pas.
    illisibles += [
        f"{c.__name__}.diagnostiquer surchargée" for c in classes[1:] if "diagnostiquer" in vars(c)
    ]
    textes = {e for c in classes for _, e in c.DIAGNOSTICS}
    return [("phrase", e) for e in sorted(textes)], illisibles


#: Les arguments de `raise` qu'on ne lit pas en place : `fichier:expression` → ce qui
#: les relit, `(textes, illisibles)`. Une entrée qui ne sert plus fait échouer le test.
ARGUMENTS_RELUS: dict[str, Callable[[], tuple[list[tuple[str, str]], list[str]]]] = {
    #  `RefusLimite(message)` : le motif de `refus_avant_envoi`, déjà relu pour #3307.
    "utils/llm.py:message": lambda: textes_des_sources(
        "utils/llm.py", (Source("app.utils.llm_limites.refus_avant_envoi", 1),)
    ),
    #  Le refus d'un fournisseur, CLASSÉ par notre propre phrase (jamais son texte).
    "utils/llm.py:f.diagnostiquer(charge)": _diagnostics,
}


def _classe(chemin: str) -> type:
    module, _, nom = chemin.rpartition(".")
    return getattr(importlib.import_module(module), nom)


def _noms(classe: type) -> set[str]:
    """La classe et ses sous-classes, par leur nom : une levée s'écrit `ErreurLLM(…)` ou
    `RefusLimite(…)`, importée au module ou au corps de la fonction."""
    noms = {classe.__name__}
    for sous in classe.__subclasses__():
        noms |= _noms(sous)
    return noms


def levees_de(chemin_classe: str) -> Levees:
    """Les messages de chaque `raise Classe(...)` de `app/`, sous-classes comprises."""
    noms = _noms(_classe(chemin_classe))
    lecteur, nombre, illisibles, fragments = _Lecteur(), 0, [], []
    relus = set()
    for m in modules_app():
        for fonction in ast.walk(m.arbre):
            if not isinstance(fonction, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            locales = affectations(_propres(fonction))
            attrapees = {
                n.name for n in _propres(fonction) if isinstance(n, ast.ExceptHandler) and n.name
            }
            levees = {id(n.exc) for n in _propres(fonction) if isinstance(n, ast.Raise) and n.exc}
            for noeud in _propres(fonction):
                if (
                    isinstance(noeud, ast.Call)
                    and id(noeud) not in levees
                    and getattr(noeud.func, "id", getattr(noeud.func, "attr", "")) in noms
                ):
                    #  `erreur = ErreurLLM(…)` puis `raise erreur` : le message échapperait.
                    illisibles.append(f"{m.rel}:{noeud.lineno} construite hors d'un `raise`")
                if not (isinstance(noeud, ast.Raise) and isinstance(noeud.exc, ast.Call)):
                    continue
                appelee = noeud.exc.func
                nom = appelee.id if isinstance(appelee, ast.Name) else getattr(appelee, "attr", "")
                if nom not in noms:
                    continue
                nombre += 1
                if not noeud.exc.args:
                    illisibles.append(f"{m.rel}:{noeud.lineno} <sans message>")
                    continue
                message = noeud.exc.args[0]
                if isinstance(message, ast.JoinedStr) and any(
                    isinstance(v, ast.FormattedValue)
                    and isinstance(v.value, ast.Name)
                    and v.value.id in attrapees
                    for v in message.values
                ):
                    fragments.append(gabarit(message, _module(m.rel)))
                avant = len(lecteur.illisibles)
                lecteur.expression(message, _module(m.rel), locales, None)
                non_lus = lecteur.illisibles[avant:]
                del lecteur.illisibles[avant:]
                for expression in non_lus:
                    cle = f"{m.rel}:{expression}"
                    if cle not in ARGUMENTS_RELUS:
                        illisibles.append(f"{m.rel}:{noeud.lineno} {expression}")
                        continue
                    relus.add(cle)
                    textes, restes = ARGUMENTS_RELUS[cle]()
                    lecteur.textes += textes
                    illisibles += [f"{cle} → {r}" for r in restes]
    return Levees(
        nombre, lecteur.textes, illisibles + lecteur.illisibles, fragments, frozenset(relus)
    )


def gardes_hors_classe(cle: str, chemin_classe: str) -> list[str]:
    """Les `except` qui servent la levée `cle` en attrapant autre chose que la classe."""
    rel, expression = cle.split(":", 1)
    module = _module(rel)
    classe = _classe(chemin_classe)
    vues, ecarts = 0, []
    for m in modules_app():
        if m.rel != rel:
            continue
        for gardien in ast.walk(m.arbre):
            if not isinstance(gardien, ast.ExceptHandler) or gardien.type is None:
                continue
            leve = any(
                isinstance(n, ast.Raise)
                and isinstance(n.exc, ast.Call)
                and any(ast.unparse(a) == expression for a in n.exc.args[1:2])
                for n in ast.walk(gardien)
            )
            if not leve:
                continue
            vues += 1
            types = gardien.type.elts if isinstance(gardien.type, ast.Tuple) else [gardien.type]
            for t in types:
                nom = ast.unparse(t).rsplit(".", 1)[-1]
                attrape = getattr(module, nom, None)
                #  Importée au corps de la fonction, la classe n'est pas au module : son nom
                #  suffit, celui de la classe ou d'une sous-classe.
                if attrape is None and nom in _noms(classe):
                    continue
                if not (isinstance(attrape, type) and issubclass(attrape, classe)):
                    ecarts.append(f"{rel}:{gardien.lineno} attrape {ast.unparse(t)}")
    if not vues:
        ecarts.append(f"{rel} : aucun `except` ne lève `{expression}`")
    return ecarts
