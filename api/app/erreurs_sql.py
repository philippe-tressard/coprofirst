"""Une erreur SQL ne porte aucune VALEUR de la requête (24/12/2026).

🔴 Une requête refusée s'écrivait avec ce qu'elle portait : SQLAlchemy ajoute ses
paramètres à l'erreur, et le message de PostgreSQL cite de son côté la valeur (« Key
(email)=(…) already exists », « invalid input syntax for type integer: "…" »). Masquer les
paramètres (`hide_parameters`) n'aurait donc retiré que la moitié. Une ligne de journal ne
porte jamais de donnée personnelle (`security-audit` §11), et rien ne garantit que chaque
endroit qui écrit une exception — gestionnaires, tâches, migrations, `str(exc)` rangé en
base — pense à la nettoyer.

Le nettoyage se fait donc **à la source**, une fois : au moment où SQLAlchemy lève, sur
TOUS les moteurs du processus. L'erreur d'origine est réécrite aussi, parce qu'une trace
imprime toute la chaîne.

Ce qui reste, pour diagnostiquer : le type de l'erreur, son code SQLSTATE, la table, la
colonne et la contrainte, et la requête avec ses marqueurs. `exc.orig.diag` garde le
détail pour le CODE qui en a besoin ; il ne s'écrit nulle part.

**Le journal du SERVEUR PostgreSQL** écrivait la même valeur de son côté (la ligne ERROR et
son DETAIL). Aucun réglage du serveur ne retire une valeur sans retirer aussi ses propres
alertes : il se règle donc sur nos connexions seules (`_taire_au_serveur`). Tout ce que le
serveur dit hors d'elles — réplication, points de contrôle, nettoyage, page abîmée, `psql` —
reste à son journal. Ce que nos connexions n'y écrivent plus s'écrit au nôtre, sans valeur :
chaque refus, même si le code l'avale, et chaque avertissement.

⚠️ Il suffit que ce module soit importé, et il doit l'être par tout module qui crée un
moteur. 🔒 `tests/test_erreurs_sql.py` (le fait), `tests/test_journal_acces.py` (l'import).
"""

from __future__ import annotations

import logging
import re

from sqlalchemy import event
from sqlalchemy.engine import Engine, ExceptionContext
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import Pool

logger = logging.getLogger(__name__)

#: Les classes SQLSTATE dont le message ne cite que des NOMS (table, contrainte, rôle) ou
#: l'état du serveur, jamais une valeur : il se garde entier. `CITENT_LA_VALEUR` se coupe
#: avant la citation ; tout autre code ne rend que lui-même — défaut fermé.
CLASSES_SANS_VALEUR = frozenset(
    {"08", "23", "25", "26", "28", "3D", "3F", "40", "42", "53", "54", "55", "57", "58"}
)

#: Donnée illisible (classe 22), et contenu d'un paramètre refusé à l'analyse (42601 d'une
#: recherche plein texte, 42602) : la requête elle-même est écrite à côté.
CITENT_LA_VALEUR = ("22", "42601", "42602")

#: Une page ou un index abîmé : le message nomme le bloc et la relation, à garder entier.
CORRUPTIONS = ("XX001", "XX002")

#: Au-delà, une requête se coupe au journal : l'exception la porte entière.
REQUETE_MAX = 300

#: Les noms que PostgreSQL donne à part de son message.
_NOMS = (("table", "table_name"), ("colonne", "column_name"), ("contrainte", "constraint_name"))


def _avant_toute_citation(message: str) -> str:
    return re.split("[\"'«“]", message, maxsplit=1)[0].strip(" :;,(")


def sans_valeur(erreur: BaseException) -> str:
    """Ce que l'erreur d'origine peut dire sans citer une valeur."""
    code = getattr(erreur, "sqlstate", None)
    if code is None:
        #  Pas de code : la connexion a échoué (hôte, port : rien d'une requête), SQLAlchemy
        #  refuse la requête elle-même (il nomme un paramètre, sans sa valeur), ou la valeur
        #  a été refusée avant l'envoi.
        entier = isinstance(erreur, SQLAlchemyError) or type(erreur).__name__ == "OperationalError"
        return str(erreur) if entier else _avant_toute_citation(str(erreur))
    return _dire(code, getattr(erreur, "diag", None))


def _dire(code: str, diag) -> str:
    message = getattr(diag, "message_primary", None) or ""
    if code.startswith(CITENT_LA_VALEUR):
        message = _avant_toute_citation(message)
    elif code[:2] not in CLASSES_SANS_VALEUR and code not in CORRUPTIONS:
        message = ""
    if code.startswith("40") and getattr(diag, "message_detail", None):
        #  Qui attendait qui (numéros de processus et de transaction) : sans lui, un
        #  interblocage ne se diagnostique pas.
        message = f"{message} ({' '.join(diag.message_detail.split())})"
    noms = [f"{nom} {v}" for nom, champ in _NOMS if (v := getattr(diag, champ, None))]
    return " — ".join([message or "erreur du serveur", ", ".join([f"SQLSTATE {code}", *noms])])


@event.listens_for(Engine, "handle_error")
def _taire_les_valeurs(contexte: ExceptionContext) -> None:
    """Réécrit l'erreur d'origine et celle de SQLAlchemy, avant que la seconde ne parte."""
    erreur, levee = contexte.original_exception, contexte.sqlalchemy_exception
    if levee is None:
        return
    texte = sans_valeur(erreur)
    erreur.args = (texte,)
    levee.hide_parameters = True
    levee.args = (f"({type(erreur).__module__}.{type(erreur).__name__}) {texte}",)
    diag = getattr(erreur, "diag", None)
    #  Un refus FATAL (connexion refusée, serveur qui s'arrête) reste au journal du serveur.
    if getattr(diag, "severity_nonlocalized", None) == "ERROR":
        requete = " ".join((contexte.statement or "").split())[:REQUETE_MAX]
        logger.warning("PostgreSQL a refusé une requête : %s [%s]", texte, requete)


def _avertissement(diag) -> None:
    """Un avertissement du serveur (page douteuse, réglage ignoré) : au journal de l'API."""
    if diag.severity_nonlocalized == "WARNING":
        logger.warning("PostgreSQL avertit : %s", _dire(diag.sqlstate or "?", diag))


@event.listens_for(Pool, "connect")
def _taire_au_serveur(connexion, _enregistrement) -> None:
    """Nos requêtes refusées ne s'écrivent plus au journal du serveur, qui cite leurs valeurs.

    `log` garde les lignes LOG, FATAL et PANIC de la connexion, et retire ERROR et WARNING,
    repris ci-dessus. Le réglage est réservé au superutilisateur et au rôle qui en a reçu le
    droit (`lib-bases.base_creer`) : un autre garde le journal d'avant, sans échouer.
    """
    connexion.add_notice_handler(_avertissement)
    try:
        auparavant = connexion.autocommit
        connexion.autocommit = True  # hors transaction : un `rollback` déferait le réglage
        try:
            connexion.execute(
                "select set_config('log_min_messages', 'log', false) "
                "where has_parameter_privilege('log_min_messages', 'SET')"
            )
        finally:
            connexion.autocommit = auparavant
    except Exception as exc:  # noqa: BLE001 — un journal bavard vaut mieux qu'une base refusée
        #  Connexion rompue comprise : la première requête le dira, enveloppée par SQLAlchemy.
        logger.warning("Journal de PostgreSQL non réglé : %s", sans_valeur(exc))
