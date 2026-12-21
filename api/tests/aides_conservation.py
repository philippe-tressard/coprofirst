"""L'instant et la purge que jouent les tests des durées de conservation (#3803)."""

from __future__ import annotations

from datetime import date, datetime

from app.utils import conservation_donnees as conservation

MAINTENANT = datetime(2026, 12, 21, 12, 0)
AUJOURD_HUI = date(2026, 12, 21)


def purger_et_relire(session) -> dict[str, int]:
    """La purge à `MAINTENANT`, validée, la session relue : rend les comptes."""
    comptes = conservation.purger(session, MAINTENANT, AUJOURD_HUI)
    session.commit()
    session.expire_all()
    return comptes
