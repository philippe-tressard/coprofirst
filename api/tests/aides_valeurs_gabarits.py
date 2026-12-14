"""Les valeurs placées dans un gabarit de refus : une donnée, ou un texte du code (#3523).

Point 3 de #3307. « Ce transfert ne peut plus être défait : {motif}. » se traduit, mais
`{motif}` restait français : seule une valeur que le message déclare `traduits` se traduit
(`messages_api.valeur_traduite`). Ce module relit chaque valeur d'un gabarit levé dans
`app/` (`raise HTTPException(…, f"…{x}…")`), avec le lecteur des règles
(`aides_sources_refus._Lecteur`, les affectations et les `append` de la fonction), et la
range :

- **lue comme texte** — la lecture remonte à une phrase du code : un texte français, qui
  doit être déclaré traduit (`VALEURS_TRADUITES`) ou gardé (`VALEURS_GARDEES`) ;
- **refus attrapé** — `refus.detail` d'une `HTTPException` attrapée : un refus du
  catalogue (tenu par `test_messages_api`), traduit si le message le déclare `traduits` ;
- **paramètre d'une porte** — `libelle` dans `ou_404` : ses arguments sont lus ailleurs
  (`aides_messages_api.PORTES`) ;
- **donnée** — par son nom dans le gabarit (`NOMS_DE_DONNEES`), et seulement si la lecture
  n'y voit aucun texte du code.

Tout le reste fait échouer le contrôle : une valeur ni lue, ni déclarée, n'est pas
présumée donnée (`standards/04` §2). ⚠️ La règle par le nom est un minorant : un
`type_acces.libelle` neuf passerait pour le libellé d'un objet saisi — les levées connues
sont déclarées une à une. Les gabarits que rend une RÈGLE (`return f"…{x}…"`) ne sont pas
lus ici : `SOURCES_DES_MOTIFS` lit leurs phrases, pas leurs valeurs.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Callable

from app.utils.types_acces import TYPES_ACCES
from tests.aides_ast import affectations, ajouts
from tests.aides_messages_api import PORTES, _expression_du_detail, gabarit_et_valeurs
from tests.aides_sources import modules_app
from tests.aides_sources_refus import Source, _Lecteur, _module, _propres, textes_des_sources

Textes = tuple[list[tuple[str, str]], list[str]]


def _libelles_des_types_d_acces() -> Textes:
    """« Vigik », « Télécommande » : le `libelle` d'un `TypeAcces`, lu par attribut."""
    return [("phrase", t.libelle) for t in TYPES_ACCES.values()], []


def _libelles_des_roles() -> Textes:
    from app.utils.roles_libelles import LIBELLES_ROLE

    return [("phrase", v) for v in LIBELLES_ROLE.values()], []


#: Les valeurs d'un gabarit qui sont un texte du code, TRADUITES : `module:gabarit:nom` →
#: ce qui les produit (les règles relues, ou une fonction qui rend `(textes, illisibles)`).
#: Le message déclare la valeur `traduits`, et chaque texte relu se traduit
#: (`messages_api.valeur_traduite`). Une entrée qui ne sert plus fait échouer le test.
VALEURS_TRADUITES: dict[str, tuple[Source, ...] | Callable[[], Textes]] = {
    "utils/versement_transfert.py:Ce transfert ne peut plus être défait : {motif}.:motif": (
        Source("motif_bloquant"),
    ),
    "utils/fichiers.py:Fichier refusé : {motif}.:motif": (Source("signature_incoherente"),),
    "routers/patrimoine_branche.py:Sous « {libelle} » : {trop_bas}:trop_bas": (
        Source("refus_niveau"),
    ),
    "utils/mots_de_passe.py:Le mot de passe doit contenir : {errors}.:errors": (),
    #  `type_acces.libelle` ; la levée homonyme d'`exiger_cible_visible` relaie le paramètre
    #  d'une porte, lu par la règle des portes.
    "auth/appartenance.py:{libelle} introuvable:libelle": _libelles_des_types_d_acces,
    "routers/acces/resident.py:{libelle} déjà enregistré sur votre compte:libelle": (
        _libelles_des_types_d_acces
    ),
    "utils/acces_choix.py:Accès impossible pour un(e) {libelle} : {intrus}:libelle": (
        _libelles_des_types_d_acces
    ),
    "utils/resolution_acces.py:Cet import n'a pas de référence ({libelle}):libelle": (
        _libelles_des_types_d_acces
    ),
    "utils/resolution_acces.py:{libelle} {code} déjà enregistré:libelle": (
        _libelles_des_types_d_acces
    ),
    "routers/admin/utilisateurs.py:Il ne resterait plus aucun compte {libelle_role} : accordez "
    "d'abord ce rôle à un autre compte.:libelle_role": _libelles_des_roles,
}

#: Les valeurs gardées telles qu'écrites, avec la raison : un texte étranger (le message
#: d'une bibliothèque, d'un serveur distant), ou un texte français dont la traduction
#: attend son lot. Une entrée qui ne sert plus fait échouer le test.
VALEURS_GARDEES: dict[str, str] = {
    "registre/relais.py:Bail non admis : {raison}.:raison": (
        "le registre répond à une installation, un programme sans langue (comme `gardes`)"
    ),
    "routers/admin/communications.py:Le champ « {champ} » contient du Jinja invalide : "
    "{cause}. Le modèle n'est pas enregistré — il ne pourrait plus être envoyé, et l'échec "
    "ne se verrait que dans l'historique.:cause": "le message de Jinja, texte étranger",
    "routers/config.py:Dossier « {dossier} » introuvable sur ce compte.:dossier": (
        "le nom d'un dossier IMAP réglé, « INBOX » par défaut : un nom, pas du français"
    ),
    "routers/annonces_hall.py:Génération du PDF impossible : {exc}:exc": "message de WeasyPrint",
    "routers/manuel.py:Manuel indisponible : {exc}:exc": "message de WeasyPrint ou du disque",
    "routers/config.py:Connexion au serveur impossible : {e}:e": "message du serveur IMAP",
    "routers/config.py:Identifiants refusés par le serveur : {e}:e": "message du serveur IMAP",
    "routers/config.py:Impossible de joindre le bridge : {e}:e": "message de httpx",
    "routers/config.py:Échec de l'envoi depuis {adresses}{deja} : {e}:e": "message SMTP",
    "routers/config.py:Échec de l'envoi depuis {adresses}{deja} : {e}:deja": (
        "« (2 déjà envoyé depuis … ) » : la phrase finit par le message SMTP, étranger ; "
        "écran de l'administrateur, à traduire avec lui"
    ),
    "routers/config.py:Échec de l'envoi : {erreur}:erreur": "erreur SMTP gardée au journal",
    "utils/demo.py:Indisponible en démonstration. {raison}:raison": (
        "`Famille.raison`, lue par attribut ; le refus des autres familles part en "
        "`JSONResponse`, hors du gestionnaire des refus (#3523, hors lot)"
    ),
    "utils/fusion_conciliation.py:Conciliation impossible pour {numero} : {pourquoi}:pourquoi": (
        "`entree['pourquoi']`, servi aussi dans les options de la fusion (hors lot, #3523)"
    ),
    "utils/question_reglement/production.py:Réponse de l'assistant illisible : {exc}:exc": (
        "le message d'une `ReponseIllisible` : ses levées composent des listes (hors lot, #3523)"
    ),
}

#: Les noms qui, dans un gabarit, désignent une DONNÉE — ce que l'on a saisi, compté ou
#: numéroté —, quand la lecture n'y voit aucun texte du code.
NOMS_DE_DONNEES: dict[str, str] = {
    "numero": "un numéro d'affaire, de lot ou de bâtiment",
    "i": "un rang ou un identifiant",
    "id": "un identifiant",
    "code": "un code saisi (périmètre, équipement, accès)",
    "code_parent": "un code saisi",
    "pris": "un code saisi",
    "deja": "un code saisi",
    "inconnus": "des codes reçus",
    "intrus": "des codes reçus",
    "types_acces": "les codes admis",
    "intentions": "les codes admis",
    "value": "la valeur reçue",
    "option": "la valeur reçue",
    "usage": "le code d'un usage reçu",
    "statut_souhaite": "la valeur reçue",
    "manquants": "des noms de paramètres",
    "champ": "le nom d'un champ de l'API",
    "nom": "un nom saisi ou reçu (prestataire, rôle demandé)",
    "nom_affiche": "le nom d'une personne",
    "titre": "le titre d'un document",
    "libelle": "le libellé d'un objet saisi (équipement, périmètre, modèle de courriel)",
    "en_vigueur": "un numéro de version",
    "plafond_mo": "un nombre",
    "affaires": "un nombre",
    "contrats": "un nombre",
    "prestataires": "un nombre",
    "branche": "un nombre",
    "refuses": "des numéros d'affaire",
    "adresses": "une adresse électronique",
    "dossier": "le nom d'un dossier IMAP, réglé",
    "geste": "paramètre d'une porte",
}


@dataclass(frozen=True)
class Valeur:
    """Une valeur placée dans un gabarit levé."""

    rel: str
    ligne: int
    gabarit: str
    nom: str
    expression: str
    textes: tuple[tuple[str, str], ...]
    refus_attrape: bool
    parametre_de_porte: bool
    #: Une constante NUMÉRIQUE du module (`MAX_PHOTOS`) : un nombre du code.
    nombre: bool = False

    @property
    def cle(self) -> str:
        return f"{self.rel}:{self.gabarit}:{self.nom}"


def _attrapes(fonction: ast.AST) -> set[str]:
    """Les noms liés par un `except HTTPException as x` de la fonction."""
    return {
        n.name
        for n in _propres(fonction)
        if isinstance(n, ast.ExceptHandler)
        and n.name
        and n.type is not None
        and ast.unparse(n.type).rsplit(".", 1)[-1] == "HTTPException"
    }


def _parametres_de_porte(rel: str, fonction: ast.AST) -> set[str]:
    module = "app." + rel.removesuffix(".py").replace("/", ".")
    return {
        parametre
        for (mod, nom), (parametre, _nature) in PORTES.items()
        if mod == module and nom == getattr(fonction, "name", None)
    }


def valeurs_des_gabarits() -> list[Valeur]:
    """Chaque valeur d'un gabarit levé dans une fonction de `app/`, relue."""
    trouvees: list[Valeur] = []
    for m in modules_app():
        module = _module(m.rel)
        for fonction in ast.walk(m.arbre):
            if not isinstance(fonction, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            noeuds = list(_propres(fonction))
            locales = affectations(noeuds)
            for nom, valeurs in ajouts(noeuds).items():
                locales.setdefault(nom, []).extend(valeurs)
            attrapes, portes = _attrapes(fonction), _parametres_de_porte(m.rel, fonction)
            for appel in noeuds:
                if not (
                    isinstance(appel, ast.Call)
                    and getattr(appel.func, "id", getattr(appel.func, "attr", None))
                    == "HTTPException"
                ):
                    continue
                detail = _expression_du_detail(appel)
                if not isinstance(detail, ast.JoinedStr):
                    continue
                gabarit, valeurs = gabarit_et_valeurs(detail, module)
                for nom, expr in valeurs:
                    lecteur = _Lecteur()
                    lecteur.expression(expr, module, locales, None)
                    trouvees.append(
                        Valeur(
                            m.rel,
                            appel.lineno,
                            gabarit,
                            nom,
                            ast.unparse(expr),
                            tuple(lecteur.textes),
                            isinstance(expr, ast.Attribute)
                            and expr.attr == "detail"
                            and isinstance(expr.value, ast.Name)
                            and expr.value.id in attrapes,
                            isinstance(expr, ast.Name) and expr.id in portes,
                            isinstance(expr, ast.Name)
                            and isinstance(getattr(module, expr.id, None), (int, float)),
                        )
                    )
    return trouvees


def textes_traduits(valeur: Valeur) -> Textes:
    """Les textes que produit une valeur déclarée dans `VALEURS_TRADUITES`."""
    source = VALEURS_TRADUITES[valeur.cle]
    if callable(source):
        return source()
    textes, illisibles = textes_des_sources(valeur.rel, source) if source else ([], [])
    #  La valeur elle-même, relue en place : une liste remplie par `append`, une variable.
    return list(valeur.textes) + textes, illisibles


def nom_de_donnee(nom: str) -> str:
    """`libelle_2` → `libelle` : le suffixe d'un nom qui revient dans le gabarit."""
    base, _, rang = nom.rpartition("_")
    return base if base and rang.isdigit() else nom


def faute(valeur: Valeur, traduits: tuple[str, ...]) -> str | None:
    """Ce qui manque à une valeur — `None` si elle est traduite, gardée ou une donnée.

    `traduits` : ce que son message déclare (`messages_api.Message.traduits`)."""
    if (
        valeur.parametre_de_porte
        or valeur.cle in VALEURS_TRADUITES
        or valeur.cle in VALEURS_GARDEES
    ):
        return None
    if valeur.textes:
        return "texte du code, ni traduit ni gardé"
    if valeur.refus_attrape:
        return None if valeur.nom in traduits else "refus attrapé, à déclarer `traduits`"
    if valeur.nombre or nom_de_donnee(valeur.nom) in NOMS_DE_DONNEES:
        return None
    return "ni lue, ni déclarée"


__all__ = [
    "NOMS_DE_DONNEES",
    "VALEURS_GARDEES",
    "VALEURS_TRADUITES",
    "Valeur",
    "faute",
    "nom_de_donnee",
    "textes_traduits",
    "valeurs_des_gabarits",
]
