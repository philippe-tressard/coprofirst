"""Se connecter à l'app par le navigateur, avec sa passkey (#3905).

Trois routes publiques, comme `POST /auth/login` : la page du site demande un DÉFI, puis un
CODE contre la passkey ; l'app échange ce code contre sa session. Les règles vivent dans
`auth/remise_app.py` ; ce fichier ne porte que les routes, leurs limites et leurs schémas.
Les noms `code_challenge` et `code_verifier` sont ceux de la RFC 7636.
"""

from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.auth import passkeys, remise_app
from app.auth.pkce import FORME_CONDENSE, FORME_VERIFICATEUR
from app.database import get_session
from app.schemas import UserRead
from app.schemas_communs import CorpsRecu
from app.utils.lecture_utilisateur import construire_user_read
from app.utils.limiter import LIMITE_DEFI_PASSKEY, LIMITE_SECRET_EPROUVE, limiter

router = APIRouter(prefix="/auth/app", tags=["auth"])


class DemandeDeLApp(CorpsRecu):
    #: Le condensé S256 du secret que l'app garde.
    code_challenge: str = Field(pattern=FORME_CONDENSE)


class PasskeyPourLApp(CorpsRecu):
    #: La réponse de l'appareil, telle que le navigateur la rend (`PublicKeyCredential`).
    reponse: dict[str, Any]


class CodeRemis(BaseModel):
    code: str
    #: L'adresse de la copropriété : l'app refuse un code qui ne vient pas d'elle.
    emetteur: str
    #: L'adresse où la page rend la main à l'app.
    retour: str


class CodeAEchanger(CorpsRecu):
    code: str = Field(min_length=1, max_length=128)
    code_verifier: str = Field(pattern=FORME_VERIFICATEUR)


@router.post("/defi")
@limiter.limit(LIMITE_DEFI_PASSKEY)
def demander_un_defi_pour_l_app(
    request: Request, body: DemandeDeLApp, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Le défi à signer, lié à la demande de l'app — sans adresse : il ne dit rien de personne."""
    options = remise_app.options(session, body.code_challenge)
    session.commit()
    return options


@router.post("/code", response_model=CodeRemis)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def remettre_un_code_a_l_app(
    request: Request, body: PasskeyPourLApp, session: Session = Depends(get_session)
):
    """Le code que la page porte à l'app, contre une passkey. Ne pose aucun cookie."""
    code = remise_app.remettre(session, body.reponse)
    return CodeRemis(code=code, emetteur=passkeys.domaine()[1], retour=remise_app.RETOUR)


@router.post("/session", response_model=UserRead)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def ouvrir_la_session_de_l_app(
    request: Request,
    body: CodeAEchanger,
    response: Response,
    session: Session = Depends(get_session),
):
    """Ouvre la session de l'app contre le code — la même que `POST /auth/login`."""
    user = remise_app.echanger(session, body.code, body.code_verifier, response)
    return construire_user_read(user, session, request)
