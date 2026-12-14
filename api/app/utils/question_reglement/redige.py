"""Une réponse rédigée ne montre un nom protégé qu'à l'administrateur (14/12/2026).

Ce que l'assistant RÉDIGE d'après les textes réservés (la réponse, ses sections, ses
réserves, ce qu'il dit de chaque extrait) se sert comme ce qu'il en recopie : entier à qui
franchit la réserve, les noms protégés masqués pour les autres
(`visibility.noms_proteges`). Un seul geste, ici, pour les trois lieux qui servent ce
texte : la lecture de l'avis (`routers/reglement`), son extrait au fil
(`routers/flux/reglement`) et sa publication dans la FAQ, que tout le monde lit.

## La réserve qui décide

Celle de CHAQUE catégorie dont l'avis s'est servi, et il suffit d'une que le lecteur ne
franchit pas pour masquer — la plus restrictive l'emporte. Le règlement en est toujours :
aucune question ne part sans lui (`production._matiere_de_la_question`). Les décisions
d'AG s'y ajoutent quand l'avis en tire sa section ou un extrait.
"""

from __future__ import annotations

import json
from typing import Optional

from sqlmodel import Session

from app.models.core import Utilisateur
from app.models.reglement import QuestionReglement
from app.utils.messages_api import texte
from app.utils.question_reglement.extraits import SOURCE_AG
from app.utils.question_reglement.format import SECTIONS
from app.utils.question_reglement.noms_declares import lire_noms_proteges
from app.utils.question_reglement.texte import CODE_CATEGORIE, CODE_CATEGORIE_AG
from app.utils.visibility import JETON_NOM_MASQUE, MasqueNoms, reserve_lue_par

#: Ce que l'assistant rédige dans l'avis (`reponse_sans_renvois` se déduit de `reponse`).
CHAMPS_REDIGES = ("reponse", *SECTIONS, "reserves")
#: …et ce qu'il dit de chaque extrait.
CHAMPS_REDIGES_EXTRAIT = ("reference", "apport")


def masque_des_noms(session: Session, langue: str) -> MasqueNoms:
    """Le masque d'une lecture : la liste déclarée, le jeton dans la langue du lecteur."""
    return MasqueNoms(lire_noms_proteges(session), texte(JETON_NOM_MASQUE, langue))


def categories_lues(question: QuestionReglement) -> tuple[str, ...]:
    """PURE. Les catégories de texte dont l'avis s'est servi (voir l'en-tête)."""
    extraits = json.loads(question.extraits_json or "[]")
    if question.selon_ag or any(e.get("source") == SOURCE_AG for e in extraits):
        return (CODE_CATEGORIE, CODE_CATEGORIE_AG)
    return (CODE_CATEGORIE,)


def redige_lu_par(
    lecteur: Optional[Utilisateur],
    question: QuestionReglement,
    valeurs: dict[str, Optional[str]],
    masque: MasqueNoms,
) -> dict[str, Optional[str]]:
    """Ce que ce lecteur lit de `valeurs`, rédigées pour cet avis. `lecteur` à `None` :
    un lieu que tout le monde lit (la FAQ) — toujours masqué."""
    return reserve_lue_par(lecteur, categories_lues(question), valeurs, masque)


__all__ = [
    "CHAMPS_REDIGES",
    "CHAMPS_REDIGES_EXTRAIT",
    "categories_lues",
    "masque_des_noms",
    "redige_lu_par",
]
