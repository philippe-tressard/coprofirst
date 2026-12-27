"""D'où une session a été ouverte : le site, ou une app — écrit à l'ouverture, jamais ensuite.

Un geste qui donne des droits redemande le mot de passe à une session du site
(`preuve_identite.exiger_preuve_du_site`). Les apps publiées ne savent pas l'envoyer : leur
session passe, et le courriel d'avis dit le geste (`utils/avis_role`).

- **Une app ne se déduit que sur les voies d'entrée que les apps empruntent** (`VOIES_DES_APPS`), et
  à l'absence de l'en-tête `Origin` : un navigateur le joint à tout `POST` et une page ne peut pas
  le retirer ; les clients HTTP des deux apps n'en envoient pas. Partout ailleurs, c'est le site.
- **L'échange du code d'une app** (`auth/remise_app`) sait ce qu'il ouvre : il dit `APP`.
- **La valeur se lit de la connexion, jamais d'un renouvellement** : la rotation recopie celle du
  jeton présenté (`routers/auth.refresh`), comme elle recopie sa session.
- **`None` est une origine INCONNUE** (session d'avant la migration) : elle se juge comme le site.

🔒 `test_role_sous_preuve.py`.
"""

from __future__ import annotations

from fastapi import Request
from sqlmodel import Session, col, select

from app.models.jetons import RefreshToken
from app.route_servie import gabarit

SITE = "site"
APP = "app"

#: Les voies d'entrée communes au site et aux apps publiées.
VOIES_DES_APPS = frozenset({"/auth/login", "/auth/passkeys/connexion"})


def origine_de_la_connexion(request: Request) -> str:
    """À l'ouverture d'une session seulement."""
    #  Le seul en-tête de navigateur que l'API lit : il ne refuse personne, et son absence — le cas
    #  d'une app — n'ôte rien (`test_client_hors_navigateur.LECTURES_ADMISES`).
    vient_d_une_app = request.headers.get("origin") is None
    return APP if vient_d_une_app and gabarit(request.scope) in VOIES_DES_APPS else SITE


def origine_de(session: Session, session_id: str) -> str | None:
    """L'origine de cette session — son premier jeton la porte comme le dernier."""
    return session.exec(
        select(RefreshToken.origine)
        .where(RefreshToken.session_id == session_id)
        .order_by(col(RefreshToken.id).desc())
        .limit(1)
    ).first()
