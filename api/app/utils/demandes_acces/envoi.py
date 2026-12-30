"""Écrire au syndic : est-ce possible, et sinon pourquoi (#4370).

L'écran le dit AVANT le geste (`impossible`), la route le refuse (`exiger_possible`) : la même
question. Un courriel qui ne part pas laisse la demande ouverte : elle ne se dit terminée que si le
syndic a de quoi facturer.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session

from app.utils.destinataires import syndic_principal
from app.utils.preferences_mail import Designe

SANS_ADRESSE = "Le gestionnaire principal du syndic n'a pas d'adresse"
ENVOI_COUPE = "L'envoi des courriels est coupé dans l'administration"
NON_PARTI = "Le courriel n'est pas parti : rien n'est enregistré, réessayez."


def impossible(session: Session) -> Optional[str]:
    """Pourquoi un courriel au syndic ne partirait pas, en français ; `None` s'il part."""
    from app.utils.email import envoi_actif

    syndic = syndic_principal(session)
    if syndic is None or not (syndic.email or "").strip():
        return SANS_ADRESSE
    return None if envoi_actif(session) else ENVOI_COUPE


def exiger_possible(session: Session) -> str:
    """L'adresse du gestionnaire à qui écrire. 409 si rien ne partirait.

    🔴 L'adresse seule : `send_email` lui appliquerait sinon la préférence de son compte, et le
    courriel ne partirait jamais (#2006). Le conseil l'a désigné, comme par la case « syndic ».
    """
    motif = impossible(session)
    if motif == SANS_ADRESSE:
        raise HTTPException(409, SANS_ADRESSE)
    if motif == ENVOI_COUPE:
        raise HTTPException(409, ENVOI_COUPE)
    return syndic_principal(session).email


def destinataires(session: Session) -> list[tuple[Optional[int], str]]:
    """À qui l'aperçu dit que le courriel part ; vide sans adresse."""
    syndic = syndic_principal(session)
    return (
        [Designe(syndic.user_id, syndic.email)] if syndic and (syndic.email or "").strip() else []
    )


def exiger_parti(parti: bool) -> None:
    if not parti:
        raise HTTPException(502, NON_PARTI)


__all__ = ["destinataires", "exiger_parti", "exiger_possible", "impossible"]
