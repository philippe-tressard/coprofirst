"""La synthèse ✨ d'un contrat est-elle proposable, et à qui ? — la règle, écrite une fois.

Sortie de `utils/synthese_contrat`, qui touchait les 500 lignes. La liste des contrats
(`prestataires_lecture.lire_contrats`) et le geste (`POST …/contrats/{id}/synthese`)
passent tous deux par `syntheses_disponibles` : la liste recomposait la règle chez elle.

🔴 Elle se juge PAR LECTEUR : « avoir un document » veut dire avoir un document que ce
compte lit (`synthese_contrat.documents_lisibles`, la porte `document_visible`) — ceux
que la synthèse fera lire au modèle en son nom.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import Utilisateur
from app.models.prestataires import ContratEntretien
from app.utils.llm import config_llm
from app.utils.llm_usages import USAGE_SYNTHESE_CONTRAT
from app.utils.synthese_contrat import documents_lisibles


def syntheses_disponibles(
    session: Session, contrats: list[ContratEntretien], lecteur: Utilisateur
) -> set[int]:
    """Les contrats sur lesquels le geste a un sens pour `lecteur`.

    🔴 C'est le SERVEUR qui le dit, pas l'écran. Une règle de disponibilité
    écrite dans une page serait une règle de plus à tenir à jour, et la
    configuration de l'assistant n'a rien à faire dans la session d'un membre du
    conseil syndical (`standards/03` §1 — l'autorisation est centralisée).

    ⚠️ Un contrat sans document reste éligible **si** l'envoi du document est
    désactivé : la synthèse est alors partielle, et c'est un choix assumé de
    l'administration. Ce qui n'a pas de sens, c'est de proposer une synthèse
    complète sans la matière qui la remplit.
    """
    cfg = config_llm(session, USAGE_SYNTHESE_CONTRAT)
    #  `pret` vérifie les DEUX étages d'activation, la clé et le modèle de
    #  l'usage — la même règle que `verifier()`, pas une seconde écriture.
    if not cfg.pret:
        return set()
    ids = [c.id for c in contrats]
    if not cfg.envoi_document:
        return set(ids)
    return {d.contrat_id for d in documents_lisibles(session, ids, lecteur)}


def synthese_disponible(session: Session, contrat: ContratEntretien, lecteur: Utilisateur) -> bool:
    """Le geste a-t-il un sens sur CE contrat, pour `lecteur` ? — la même règle."""
    return contrat.id in syntheses_disponibles(session, [contrat], lecteur)
