"""La participation d'une personne à la Communauté, détaillée pour sa fiche (#3780).

Chaque sondage voté, chaque idée proposée, chaque petite annonce publiée : son titre,
sa date et le lien qui l'ouvre, calculé ici par `utils/liens` — l'écran et le PDF le
lisent, ils ne le fabriquent pas.

🔴 Le SENS d'un vote ne se lit pas : la requête des sondages ne touche que
`VoteSondage.sondage_id` et la date du vote, jamais `option_id` (arbitré le 20/12/2026).
"""

from __future__ import annotations

from sqlalchemy import func
from sqlmodel import Session, select

from app.models.communaute import Idee, PetiteAnnonce, Sondage, VoteSondage
from app.routers.admin.fiches_schemas import ElementParticipation, Participation
from app.utils.liens import lien_element, lien_sondage


def participation(session: Session, user_id: int) -> Participation:
    """Les sondages votés, les idées et les annonces de la personne, du plus récent au plus
    ancien ; les nombres en découlent."""
    dernier_vote = func.max(VoteSondage.cree_le)
    sondages = [
        ElementParticipation(id=sid, titre=question, date=vote_le, lien=lien_sondage(sid))
        for sid, question, vote_le in session.exec(
            select(Sondage.id, Sondage.question, dernier_vote)
            .join(VoteSondage, VoteSondage.sondage_id == Sondage.id)
            .where(VoteSondage.user_id == user_id)
            .group_by(Sondage.id, Sondage.question)
            .order_by(dernier_vote.desc())
        ).all()
    ]
    idees = [
        ElementParticipation(
            id=i.id, titre=i.titre, date=i.cree_le, lien=lien_element("idee", i.id)
        )
        for i in session.exec(
            select(Idee).where(Idee.auteur_id == user_id).order_by(Idee.cree_le.desc())  # type: ignore[attr-defined]
        ).all()
    ]
    annonces = [
        ElementParticipation(
            id=a.id, titre=a.titre, date=a.cree_le, lien=lien_element("annonce", a.id)
        )
        for a in session.exec(
            select(PetiteAnnonce)
            .where(PetiteAnnonce.auteur_id == user_id)
            .order_by(PetiteAnnonce.cree_le.desc())  # type: ignore[attr-defined]
        ).all()
    ]
    return Participation(
        sondages_votes=len(sondages),
        idees=len(idees),
        annonces=len(annonces),
        sondages=sondages,
        liste_idees=idees,
        liste_annonces=annonces,
    )
