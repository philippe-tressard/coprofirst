"""D'où une session a été ouverte : le site, ou une app — écrit à l'ouverture, jamais ensuite.

Un geste qui donne des droits redemande le mot de passe à une session du site
(`preuve_identite.exiger_preuve_du_site`). Les apps publiées ne savent pas l'envoyer : leur
session passe, et le courriel d'avis dit le geste (`utils/avis_role`).

- **Le navigateur se reconnaît à son en-tête `Origin`**, qu'il joint à tout `POST` et qu'une page ne
  peut pas retirer ; les clients HTTP des deux apps n'en envoient pas.
- **La valeur se lit de la connexion, jamais d'un renouvellement** : la rotation recopie celle du
  jeton présenté (`routers/auth.refresh`), comme elle recopie sa session.
- **`None` est une origine INCONNUE** (session d'avant la migration, ouverture qui ne la dit pas) :
  elle se juge comme le site.
"""

from __future__ import annotations

from fastapi import Request
from sqlmodel import Session, col, select

from app.models.jetons import RefreshToken

SITE = "site"
APP = "app"


def origine_de_la_connexion(request: Request) -> str:
    """À l'ouverture d'une session seulement."""
    return SITE if "origin" in request.headers else APP


def origine_de(session: Session, session_id: str) -> str | None:
    """L'origine de cette session — son premier jeton la porte comme le dernier."""
    return session.exec(
        select(RefreshToken.origine)
        .where(RefreshToken.session_id == session_id)
        .order_by(col(RefreshToken.id).desc())
        .limit(1)
    ).first()
