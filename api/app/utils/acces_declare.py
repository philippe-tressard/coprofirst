"""Un badge déclaré par son porteur, que le fichier du syndic ne confirme pas : le conseil le sait.

La déclaration vaut toujours tout de suite : le résident a l'objet en main, et personne n'a à la
valider. Mais le parc fait foi ensuite, à l'import comme à la déclaration d'un autre
(`resolution_acces.codes_places`) : le conseil est prévenu pour la vérifier, et la corrige dans
« Badges & TC ». Un badge que le fichier donne à un lot du déclarant n'annonce rien.

Une annonce non lue suffit : dix badges déclarés à la suite par la même personne n'en font qu'une.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.core import Utilisateur
from app.models.notifications import Notification
from app.utils.cloche import redactions, sonner
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.noms import nom_affiche

TITRE = "Badge déclaré par un résident : à vérifier"


def prevenir_le_conseil(session: Session, declarant: Utilisateur) -> None:
    """Sonne chaque membre du conseil, sauf le déclarant et qui n'a pas lu la précédente. Sans
    `commit`."""
    nom = nom_affiche(declarant.prenom, declarant.nom)
    corps = f"{nom} a déclaré un badge que le fichier du syndic ne confirme pas."
    deja = set(
        session.exec(
            select(Notification.destinataire_id).where(
                Notification.titre.in_(redactions(TITRE)),  # type: ignore[attr-defined]
                Notification.corps.in_(redactions(corps)),  # type: ignore[attr-defined]
                Notification.lue == False,  # noqa: E712
            )
        ).all()
    )
    for membre in membres_cs_ou_admin(session):
        if membre.id != declarant.id and membre.id not in deja:
            sonner(
                session,
                destinataire_id=membre.id,
                type="vigik",
                titre=TITRE,
                corps=corps,
                lien="/espace-cs/badges",
            )


__all__ = ["TITRE", "prevenir_le_conseil"]
