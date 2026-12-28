"""Ouvrir une session : les deux jetons, leur trace en base et les deux cookies.

## Pourquoi une seule fonction (#1903)

La pose des jetons et des cookies était écrite dans `login`, puis recopiée en
partie dans `refresh` (`routers/auth.py`) ; l'entrée en un clic de la démo publique
(#1903, retirée par #1932) en a été la troisième — c'est-à-dire la troisième
occasion d'oublier un drapeau de cookie, ou de stocker le jeton de
rafraîchissement en clair (#1389).

Ce qui reste chez les appelants est ce qui les distingue : `login` éprouve un mot
de passe, `refresh` fait tourner le jeton qu'on lui présente.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, Response
from sqlmodel import Session

from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_rafraichissement import nouvelle_session
from app.auth.jwt import creer_jeton_acces, create_refresh_token
from app.config import get_settings
from app.models.core import RefreshToken, Utilisateur
from app.utils import horloge
from app.utils.purge_comptes.regles import marquer_activite
from app.utils.telemetrie_compte import noter_visite

settings = get_settings()

#: Les drapeaux des deux cookies de session — la seule écriture.
COOKIE_OPTS = dict(httponly=True, secure=settings.cookie_secure, samesite="strict", path="/")


COMPTE_EN_ATTENTE = "Compte en attente de validation."
ADRESSE_A_VERIFIER = "Veuillez vérifier votre adresse e-mail. Consultez votre boîte de réception."


def exiger_compte_ouvert(user: Utilisateur) -> None:
    """Ce compte peut-il ouvrir une session ? 403 s'il attend sa validation par le
    conseil, ou la vérification de son adresse.

    Appelée APRÈS la preuve d'identité — mot de passe (`routers/auth.login`) ou passkey
    (`routers/auth_passkeys`, #3775) —, jamais avant : elle dit l'état du compte, ce
    qu'on ne révèle qu'à son titulaire. Écrite dans `login` seul avant la seconde
    façon d'entrer ; une troisième (Google, Apple) l'appellera de même.
    """
    if not user.actif:
        raise HTTPException(status_code=403, detail=COMPTE_EN_ATTENTE)
    if not user.email_verifie:
        raise HTTPException(status_code=403, detail=ADRESSE_A_VERIFIER)


def ouvrir_session(
    session: Session,
    user: Utilisateur,
    response: Response,
    maintenant: Optional[datetime] = None,
    session_id: Optional[str] = None,
    *,
    origine: Optional[str],
    renouvellement: bool = False,
) -> None:
    """Émet les jetons de `user`, garde l'EMPREINTE du rafraîchissement, pose les cookies.

    `session_id` : la session que reprend une rotation (`remplacer` la rend) ;
    absente, c'est une connexion, et une session neuve est tirée. Les deux jetons
    la portent : la déconnexion la ferme en entier (`fermer_session`).

    `origine` : d'où elle s'ouvre (`auth/origine_session`) ; une rotation repasse celle du jeton
    présenté, `None` compris. Obligatoire : une voie d'entrée qui l'oublie ne démarre pas.

    `renouvellement` : la session se prolonge, ce n'est pas une connexion (#4287).

    Marque aussi l'activité du compte : une session ouverte ou renouvelée dit que
    le résident est là, et remet à zéro un avertissement de purge (#1580).
    Committe la session.
    """
    maintenant = maintenant or horloge.maintenant()
    session_id = session_id or nouvelle_session()
    noter_visite(
        user, maintenant, renouvellement=renouvellement
    )  # avant : elle lit la venue précédente (#4255)
    marquer_activite(user, maintenant)
    session.add(user)

    refresh = create_refresh_token({"sub": str(user.id)})
    session.add(
        RefreshToken(
            user_id=user.id,
            token=empreinte(refresh),
            expires_at=maintenant + timedelta(days=settings.refresh_token_expire_days),
            session_id=session_id,
            origine=origine,
        )
    )
    session.commit()

    response.set_cookie(
        "access_token",
        creer_jeton_acces(user.id, user.hashed_password, user.generation_sessions, session_id),
        max_age=settings.access_token_expire_minutes * 60,
        **COOKIE_OPTS,
    )
    response.set_cookie(
        "refresh_token",
        refresh,
        max_age=settings.refresh_token_expire_days * 86400,
        **COOKIE_OPTS,
    )
