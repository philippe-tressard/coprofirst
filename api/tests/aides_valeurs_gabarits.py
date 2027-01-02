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
from tests.aides_sources_refus import (
    SOURCES_DES_MOTIFS,
    Source,
    _Lecteur,
    _module,
    _objet,
    _propres,
    textes_des_sources,
)

Textes = tuple[list[tuple[str, str]], list[str]]


def _libelles_des_types_d_acces() -> Textes:
    """« Vigik », « Télécommande » : le `libelle` d'un `TypeAcces`, lu par attribut."""
    return [("phrase", t.libelle) for t in TYPES_ACCES.values()], []


def _libelles_des_roles() -> Textes:
    from app.utils.roles_libelles import LIBELLES_ROLE

    return [("phrase", v) for v in LIBELLES_ROLE.values()], []


def _raisons_de_la_demo() -> Textes:
    """La raison de chaque famille de gestes fermés en démo (`demo.GESTES_FERMES`)."""
    from app.utils.demo import GESTES_FERMES

    return [("phrase", f.raison) for f in GESTES_FERMES], []


def _messages_de_reponse_illisible() -> Textes:
    """Chaque message d'une `ReponseIllisible`, relu à ses levées (`levees_de`, #3532)."""
    from tests.aides_sources_exceptions import levees_de

    levees = levees_de("app.utils.description_format.ReponseIllisible")
    return levees.textes, levees.illisibles + [f"fragment : {f}" for f in levees.fragments]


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
    "utils/gestes_roles.py:Il ne resterait plus aucun compte {libelle_role} : accordez "
    "d'abord ce rôle à un autre compte.:libelle_role": _libelles_des_roles,
    "utils/question_reglement/production.py:Réponse de l'assistant illisible : {exc}:exc": (
        _messages_de_reponse_illisible
    ),
    #  Le refus d'une ligne (`_paire`), rendu par la règle : relu en place (#3532).
    "utils/courriel_delegation.py:Signataires délégués — {paire}.:paire": (),
    #  « type inconnu » quand le poste n'annonce rien d'utile ; un type MIME passe tel quel.
    "utils/fichiers.py:Format non supporté : {content_type}. Attendu : {extensions}.:content_type": (),
    #  `TELEVERSEMENTS.raison`, par attribut ; l'intergiciel `GardeDemo` rend les autres
    #  familles par le même `corps_du_refus` (#3532).
    "utils/demo.py:Indisponible en démonstration. {raison}:raison": _raisons_de_la_demo,
}

#: Une valeur TRADUITE relue en place (entrée sans fonction de `VALEURS_TRADUITES`) : ce que
#: la lecture n'y suit pas, déclaré une à une avec sa raison — une branche neuve non suivie
#: fait échouer le test (#3532).
ILLISIBLES_EN_PLACE: dict[str, dict[str, str]] = {
    "utils/courriel_delegation.py:Signataires délégués — {paire}.:paire": {
        "(domaine, signataire)": "la ligne admise, que `isinstance(paire, str)` écarte du refus",
    },
    "utils/fichiers.py:Format non supporté : {content_type}. Attendu : {extensions}.:content_type": {
        "f'.{ext}'": "l'extension du fichier envoyé (`extension_assainie`), une donnée",
    },
}


#: Les valeurs gardées telles qu'écrites, avec la raison : un texte étranger (le message
#: d'une bibliothèque, d'un serveur distant), ou un texte français dont la traduction
#: attend son lot. Une entrée qui ne sert plus fait échouer le test.
VALEURS_GARDEES: dict[str, str] = {
    "registre/gardes.py:Bail non admis : {raison}.:raison": (
        "le registre répond à une installation, un programme sans langue (comme `gardes`)"
    ),
    "routers/admin/communications.py:Le champ « {champ} » contient du Jinja invalide : "
    "{cause}. Le modèle n'est pas enregistré — il ne pourrait plus être envoyé, et l'échec "
    "ne se verrait que dans l'historique.:cause": "le message de Jinja, texte étranger",
    "routers/config_messagerie.py:Répertoire « {dossier} » introuvable sur ce compte.:dossier": (
        "le nom d'un dossier IMAP réglé, « INBOX » par défaut : un nom, pas du français"
    ),
    "routers/annonces_hall.py:Génération du PDF impossible : {exc}:exc": "message de WeasyPrint",
    "routers/manuel.py:Manuel indisponible : {exc}:exc": "message de WeasyPrint ou du disque",
    "routers/config_messagerie.py:Connexion au serveur impossible : {e}:e": "message du serveur IMAP",
    "routers/config_messagerie.py:Identifiants refusés par le serveur : {e}:e": "message du serveur IMAP",
    "routers/config.py:Impossible de joindre le bridge : {e}:e": "message de httpx",
    "routers/config_messagerie.py:Échec de l'envoi depuis {adresses}{deja} : {e}:e": "message SMTP",
    "routers/config_messagerie.py:Échec de l'envoi depuis {adresses}{deja} : {e}:deja": (
        "« (2 déjà envoyé depuis … ) » : la phrase finit par le message SMTP, étranger ; "
        "écran de l'administrateur, à traduire avec lui"
    ),
    "routers/config.py:Échec de l'envoi : {erreur}:erreur": "erreur SMTP gardée au journal",
    "utils/fusion_conciliation.py:Conciliation impossible pour {numero} : {pourquoi}:pourquoi": (
        "`entree['pourquoi']` : la même phrase est servie dans `OptionConciliation.pourquoi` "
        "(l'écran de la fusion) ; elle se traduit avec ce champ, pas dans le seul refus "
        "(#3523, #3532)"
    ),
    "utils/services.py:Non autorisé par la référence : {raison}.:raison": (
        "`Constat.raison` : la même phrase est servie brute à l'écran d'inscription "
        "(`GET /admin/inscription`, `asdict(verdict)`) et « bail échu le {date} » y porte une "
        "date écrite en français (`datetime_longue`) — elle se traduit avec cet écran, pas "
        "dans le seul refus (#3532)"
    ),
    "utils/whatsapp.py:Le bridge se joint par son nom sur le réseau de l'installation : "
    "{noms}.:noms": "deux noms d'hôte, joints par « ou » : la jointure seule est française",
    **{
        f"utils/llm_limites.py:{gabarit}:{nom}": (
            "un nombre écrit à la française (`montant_fr`, espace des milliers) : sa forme "
            "anglaise attend des nombres mis en forme selon la langue (hors lot, #3532)"
            if nom.startswith("nombre")
            else "le libellé d'un usage de l'assistant (`USAGES[…].libelle`) : absent de "
            "`textes`, chaque écran de l'assistant le sert en français (hors lot, #3532)"
        )
        for gabarit, noms in (
            (
                "Limite du mois atteinte pour « {libelle} » ({nombre} appels sur {nombre_2}). "
                "À relever dans Administration › Assistant IA, ou attendre le mois prochain.",
                ("nombre", "nombre_2", "libelle"),
            ),
            (
                "Vous avez fait {nombre} appels « {libelle} » dans l'heure, la limite par "
                "personne : réessayez dans {minutes} min.",
                ("nombre", "libelle"),
            ),
        )
        for nom in noms
    },
}

#: Les noms qui, dans un gabarit, désignent une DONNÉE — ce que l'on a saisi, compté ou
#: numéroté —, quand la lecture n'y voit aucun texte du code.
NOMS_DE_DONNEES: dict[str, str] = {
    "jour": "une date en chiffres (`date_courte`)",
    "numero": "un numéro d'affaire, de lot ou de bâtiment",
    "numeros": "des numéros de lot",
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
    "cle": "le code d'un réglage, ou une clé de la réponse de l'assistant",
    "minutes": "un nombre",
    "plus_profond": "un nombre",
    "quantite": "un nombre",
    "mini": "un nombre",
    "maxi": "un nombre",
    "sens": "le sens reçu (un code)",
    "extensions": "les extensions admises",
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
    #: Ce que la lecture en place n'a pas suivi (`ILLISIBLES_EN_PLACE`, #3532).
    illisibles: tuple[str, ...] = ()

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
        for (mod, nom, parametre) in PORTES
        if mod == module and nom == getattr(fonction, "name", None)
    }


def _valeur(rel, ligne, gabarit, nom, expr, module, locales, attrapes=(), portes=()) -> Valeur:
    lecteur = _Lecteur()
    lecteur.expression(expr, module, locales, None)
    return Valeur(
        rel,
        ligne,
        gabarit,
        nom,
        ast.unparse(expr),
        tuple(lecteur.textes),
        isinstance(expr, ast.Attribute)
        and expr.attr == "detail"
        and isinstance(expr.value, ast.Name)
        and expr.value.id in attrapes,
        isinstance(expr, ast.Name) and expr.id in portes,
        isinstance(expr, ast.Name) and isinstance(getattr(module, expr.id, None), (int, float)),
        tuple(lecteur.illisibles),
    )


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
                trouvees += [
                    _valeur(m.rel, appel.lineno, gabarit, nom, e, module, locales, attrapes, portes)
                    for nom, e in valeurs
                ]
    return trouvees


def valeurs_des_regles() -> list[Valeur]:
    """Chaque valeur d'un gabarit que RENDENT les règles de `SOURCES_DES_MOTIFS` (#3532).

    « Signataires délégués — {paire}. » n'est pas levé là où il s'écrit : la règle le rend,
    la route le lève. Le lecteur des règles garde les gabarits rendus ; chacun est relu ici
    comme un gabarit levé. Une règle citée par deux levées n'est relue qu'une fois."""
    trouvees: dict[tuple[str, int, str], Valeur] = {}
    for cle, sources in SOURCES_DES_MOTIFS.items():
        rel = cle.split(":", 1)[0]
        lecteur = _Lecteur()
        for source in sources:
            lecteur.fonction(_objet(_module(rel), source.nom), source.rang)
        for expr, module, locales, decalage in lecteur.gabarits:
            regle = module.__name__.removeprefix("app.").replace(".", "/") + ".py"
            gabarit, valeurs = gabarit_et_valeurs(expr, module)
            for nom, e in valeurs:
                ligne = decalage + expr.lineno
                trouvees[(regle, ligne, nom)] = _valeur(
                    regle, ligne, gabarit, nom, e, module, locales
                )
    return list(trouvees.values())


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
    "ILLISIBLES_EN_PLACE",
    "Valeur",
    "faute",
    "nom_de_donnee",
    "textes_traduits",
    "valeurs_des_gabarits",
    "valeurs_des_regles",
]
