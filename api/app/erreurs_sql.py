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

⚠️ Il suffit que ce module soit importé, et il doit l'être par tout module qui crée un
moteur. 🔒 `tests/test_erreurs_sql.py` (le fait), `tests/test_journal_acces.py` (l'import).
"""

from __future__ import annotations

import re

from sqlalchemy import event
from sqlalchemy.engine import Engine, ExceptionContext
from sqlalchemy.exc import SQLAlchemyError

#: Les classes SQLSTATE dont le message ne cite que des NOMS (table, contrainte, rôle) ou
#: l'état du serveur, jamais une valeur : il se garde entier. `CITENT_LA_VALEUR` se coupe
#: avant la citation ; tout autre code ne rend que lui-même — défaut fermé.
CLASSES_SANS_VALEUR = frozenset(
    {"08", "23", "25", "26", "28", "3D", "3F", "40", "42", "53", "54", "55", "57", "58"}
)

#: Donnée illisible (classe 22), et contenu d'un paramètre refusé à l'analyse (42601 d'une
#: recherche plein texte, 42602) : la requête elle-même est écrite à côté.
CITENT_LA_VALEUR = ("22", "42601", "42602")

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
    diag = getattr(erreur, "diag", None)
    message = getattr(diag, "message_primary", None) or ""
    if code.startswith(CITENT_LA_VALEUR):
        message = _avant_toute_citation(message)
    elif code[:2] not in CLASSES_SANS_VALEUR:
        message = ""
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
