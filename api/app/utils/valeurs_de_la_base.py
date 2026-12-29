"""Relire les valeurs de la base elle-même, toutes tables et toutes colonnes de texte.

Qui veut savoir si un fichier est encore désigné ne peut pas s'en tenir aux colonnes prévues
pour cela (`photos.citations`) : une adresse vit aussi dans un texte riche, un réglage, un
modèle de courriel. Les tables se relisent dans la BASE, et non dans les modèles : une table
sans modèle ferait passer pour « non cité ».

Écrit pour `rangement_racine` (#4142), partagé avec `fichiers_non_rattaches`.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    Text,
    Time,
    cast,
    select,
)
from sqlmodel import Session, SQLModel

#: Les types qui ne portent aucune adresse ; tout autre, inconnu compris, se relit.
SANS_TEXTE = (Integer, Numeric, Boolean, Date, DateTime, Time, LargeBinary)


class TableNonLue(RuntimeError):
    """Une table des modèles que la relecture n'a pas trouvée : rien ne se conclut."""


def valeurs(session: Session, condition: Callable) -> Iterator[tuple[str, str, str]]:
    """`(table, colonne, valeur)` pour chaque valeur que `condition(colonne, texte)` retient.

    La base trie elle-même — seules les valeurs candidates remontent, par paquets : un grand
    journal ne tient pas dans la mémoire d'un Raspberry."""
    lues = MetaData()
    lues.reflect(bind=session.connection())
    if absentes := set(SQLModel.metadata.tables) - set(lues.tables):
        raise TableNonLue(", ".join(sorted(absentes)))
    for table in lues.tables.values():
        for colonne in table.columns:
            if isinstance(colonne.type, SANS_TEXTE):
                continue
            requete = (
                select(colonne)
                .where(condition(colonne, cast(colonne, Text)))
                .execution_options(yield_per=200)
            )
            for valeur in session.execute(requete).scalars():
                if isinstance(valeur, (dict, list)):
                    valeur = json.dumps(valeur, ensure_ascii=False)
                yield table.name, colonne.name, str(valeur)


__all__ = ["SANS_TEXTE", "TableNonLue", "valeurs"]
