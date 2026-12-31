"""Chercher dans l'historique des envois d'e-mails (#4428).

Admin › Modèles e-mail en montrait les dix derniers sur quatre-vingt-dix jours conservés :
« cette personne a-t-elle reçu son courriel ? » restait sans réponse. Aucun droit ne se
décide ici : la route est réservée à l'administration, qui lit déjà ces adresses.
"""

from __future__ import annotations

from typing import Literal

from sqlmodel import Session, col, select

from app.models.exploitation import HistoriqueEmail
from app.utils.recherche_affaires import contient_tous_les_mots, termes

StatutEnvoi = Literal["succes", "erreur", "ignore"]

#: Au plus tant de résultats : au-delà, on précise sa recherche.
ENVOIS_TROUVES_MAX = 100


def chercher_envois(session: Session, *, q: str, statut: StatutEnvoi | None) -> list:
    """Les envois dont le destinataire, le sujet ou le modèle portent tous les mots de `q`."""
    requete = select(HistoriqueEmail).order_by(
        col(HistoriqueEmail.cree_le).desc(), col(HistoriqueEmail.id).desc()
    )
    if statut:
        requete = requete.where(HistoriqueEmail.statut == statut)
    mots = termes(q)
    if not mots:
        return session.exec(requete.limit(ENVOIS_TROUVES_MAX)).all()
    return [
        e
        for e in session.exec(requete).all()
        if contient_tous_les_mots([e.destinataire, e.sujet, e.code], mots)
    ][:ENVOIS_TROUVES_MAX]
