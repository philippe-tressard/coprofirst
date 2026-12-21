"""Les passkeys d'un compte : les voir, en ajouter, en retirer, entrer avec (#3775).

Cinquième routeur sous `/auth`, monté à part dans `main.py` comme les autres : *prouver
qu'on est soi* par un moyen de plus. Les règles vivent dans `auth/passkeys.py` ; ce
fichier ne porte que les routes, leurs limites de débit et leurs schémas.

Deux cérémonies, deux temps chacune — le navigateur demande un DÉFI, l'appareil le
signe, le navigateur rapporte la réponse :

- **enregistrer** (session ouverte, mot de passe redemandé) : `POST /auth/passkeys/defi`
  puis `POST /auth/passkeys` ;
- **entrer** (public) : `POST /auth/passkeys/connexion/defi` puis
  `POST /auth/passkeys/connexion`, qui ouvre la même session que `POST /auth/login`.
"""

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime
from sqlmodel import Session

from app.auth import passkeys
from app.auth.appartenance import appareil_du_compte
from app.auth.deps import get_current_user
from app.auth.jwt import verify_password
from app.auth.passkeys_avis import prevenir_de_l_ajout
from app.auth.session_ouverte import exiger_compte_ouvert, ouvrir_session
from app.database import get_session
from app.models.core import Utilisateur
from app.models.passkeys import Passkey
from app.schemas import UserRead
from app.utils.journal_securite import journaliser_securite
from app.utils.lecture_utilisateur import construire_user_read
from app.utils.limiter import (
    LIMITE_DEFI_PASSKEY,
    LIMITE_LECTURE_AUTHENTIFIEE,
    LIMITE_PREFERENCE,
    LIMITE_SECRET_EPROUVE,
    limiter,
)
from app.utils.mots_de_passe import MOT_DE_PASSE_INCORRECT
from app.utils.recuperer import present_ou_404

router = APIRouter(prefix="/auth/passkeys", tags=["auth"])


class PasskeyLue(BaseModel):
    """Ce que la personne voit de sa passkey — jamais sa clé ni son identifiant."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    cree_le: NaiveDatetime
    utilisee_le: NaiveDatetime | None = None


class DemandeDeDefi(BaseModel):
    mot_de_passe: str


class PasskeyAEnregistrer(BaseModel):
    #: « iPhone », « Ordinateur du bureau » — pour reconnaître laquelle retirer.
    nom: str = Field(min_length=1, max_length=passkeys.NOM_MAX)
    #: La réponse de l'appareil, telle que le navigateur la rend (`PublicKeyCredential`).
    reponse: dict[str, Any]


class PasskeyPresentee(BaseModel):
    reponse: dict[str, Any]


@router.get("", response_model=list[PasskeyLue])
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def lister_passkeys(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Les passkeys du compte, pour les voir et les retirer."""
    return passkeys.passkeys_du_compte(session, user)


@router.post("/defi")
@limiter.limit(LIMITE_SECRET_EPROUVE)
def demander_un_defi_d_enregistrement(
    request: Request,
    body: DemandeDeDefi,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
) -> dict[str, Any]:
    """Le défi d'un enregistrement, contre le mot de passe du compte : une session
    laissée ouverte ne suffit pas à poser un moyen d'entrer durable."""
    if not verify_password(body.mot_de_passe, user.hashed_password or ""):
        journaliser_securite("connexion_refusee", cible_id=user.id, detail="mot de passe actuel")
        raise HTTPException(400, MOT_DE_PASSE_INCORRECT)
    options = passkeys.options_d_enregistrement(session, user)
    session.commit()
    return options


@router.post("", response_model=PasskeyLue, status_code=201)
@limiter.limit(LIMITE_DEFI_PASSKEY)
def enregistrer_une_passkey(
    request: Request,
    body: PasskeyAEnregistrer,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Garde la passkey que l'appareil vient de créer pour le défi tiré, et prévient
    la personne par courriel — si ce n'est pas elle, elle le saura."""
    try:
        passkey = passkeys.enregistrer(session, user, body.reponse, body.nom)
    except HTTPException:
        #  Le défi présenté est consommé même quand la réponse est refusée.
        session.commit()
        raise
    lue = PasskeyLue.model_validate(passkey)
    prevenir_de_l_ajout(session, user, lue.nom, background_tasks)
    session.commit()
    return lue


@router.delete("/{passkey_id}", status_code=204, response_class=Response)
@limiter.limit(LIMITE_PREFERENCE)
def retirer_une_passkey(
    request: Request,
    passkey_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
    refresh_token: str | None = Cookie(default=None),
):
    """Retire une passkey de la personne ; ses autres sessions ferment, celle-ci reste."""
    passkey = present_ou_404(
        appareil_du_compte(session, Passkey, passkey_id, user), "Passkey introuvable"
    )
    passkeys.retirer(session, user, passkey, refresh_token)
    session.commit()
    return Response(status_code=204)


@router.post("/connexion/defi")
@limiter.limit(LIMITE_DEFI_PASSKEY)
def demander_un_defi_de_connexion(
    request: Request, session: Session = Depends(get_session)
) -> dict[str, Any]:
    """Le défi d'une connexion — public, sans adresse : il ne dit rien de personne."""
    options = passkeys.options_de_connexion(session)
    session.commit()
    return options


@router.post("/connexion", response_model=UserRead)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def entrer_par_passkey(
    request: Request,
    body: PasskeyPresentee,
    response: Response,
    session: Session = Depends(get_session),
):
    """Ouvre une session sur la preuve d'une passkey — la même que `POST /auth/login`."""
    try:
        user = passkeys.compte_de_la_passkey(session, body.reponse)
    except HTTPException:
        #  Le défi présenté est consommé même quand la réponse est refusée.
        session.commit()
        raise
    #  Avant de juger le compte : un défi servi ne ressert pas, même refusé ensuite.
    session.commit()
    exiger_compte_ouvert(user)
    #  `ouvrir_session` committe : le compteur et la date d'usage de la passkey partent avec.
    ouvrir_session(session, user, response)
    return construire_user_read(user, session, request)
