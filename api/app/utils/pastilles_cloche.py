"""Ce que la cloche dit d'un dossier : ses pastilles, et l'alerte à lire (#4053).

Une notification ne référence pas le dossier dont elle parle, elle porte son lien
(`utils/liens.lien_ticket`). Ce module en relit le dossier et le sert avec les droits DU
MOMENT : un dossier que la personne ne lit plus — réservé depuis, supprimé — ne donne
ni pastille, ni alerte. La règle de lecture est `ticket_visible`, celle de l'écran ; celle
des pastilles, `badges_fil.etiquettes_dossier`, celle du Fil.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.auth.deps import mes_notifications
from app.models.core import Notification, Ticket, Utilisateur
from app.utils.badges_fil import EtiquetteFil, etiquettes_dossier
from app.utils.liens import ticket_du_lien
from app.utils.push.porte import TYPE_POUSSE
from app.utils.visibility import ticket_visible

#: Au-delà, une alerte n'est plus un avertissement : le téléphone resté éteint garde sa
#: bannière générique, et l'écran des notifications montre le reste.
RECENTE = timedelta(hours=24)


def pastilles(
    session: Session, user: Utilisateur, notifications: Sequence[Notification], langue: str
) -> dict[int, list[EtiquetteFil]]:
    """Les pastilles de chaque notification qui mène à un dossier LISIBLE par `user`, par
    identifiant. Les dossiers se lisent en une requête (#1838) ; les autres n'y sont pas."""
    vises = {n.id: t for n in notifications if (t := ticket_du_lien(n.lien)) is not None}
    if not vises:
        return {}
    lisibles = {
        t.id: etiquettes_dossier(t, langue)
        for t in session.exec(select(Ticket).where(Ticket.id.in_(set(vises.values())))).all()  # type: ignore[union-attr]
        if ticket_visible(t, user)
    }
    return {n: lisibles[t] for n, t in vises.items() if t in lisibles}


def derniere_alerte(
    session: Session, user: Utilisateur, maintenant: datetime
) -> Notification | None:
    """La dernière alerte ⚡ du compte (`porte.TYPE_POUSSE`), si elle est récente."""
    return session.exec(
        select(Notification)
        .where(
            mes_notifications(user),
            Notification.type == TYPE_POUSSE,
            Notification.cree_le >= maintenant - RECENTE,
        )
        .order_by(Notification.cree_le.desc(), Notification.id.desc())  # type: ignore[union-attr]
    ).first()


__all__ = ["RECENTE", "derniere_alerte", "pastilles"]
