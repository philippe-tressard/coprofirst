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

Et le lien de secours de l'administrateur qui doit présenter sa passkey (lot 1b,
`auth/passkey_admin`) : `POST /auth/passkeys/secours` l'envoie sur la preuve du mot de
passe, `POST /auth/passkeys/secours/servir` retire ses passkeys.
"""

from typing import Any

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime
from sqlmodel import Session

from app.auth import passkey_admin, passkeys
from app.auth.appartenance import appareil_du_compte
from app.auth.deps import get_current_user
from app.auth.identites_externes import exiger_un_autre_moyen
from app.auth.essais_connexion import compter_un_echec, exiger_des_essais
from app.auth.jwt import eprouver_mot_de_passe
from app.auth.adresse_compte import compte_par_adresse
from app.auth.passkeys_avis import envoyer_le_lien_de_secours, prevenir_de_l_ajout
from app.auth.preuve_identite import exiger_preuve
from app.auth.origine_session import origine_de_la_connexion
from app.auth.session_ouverte import exiger_compte_ouvert, ouvrir_session
from app.database import get_session
from app.models.core import Utilisateur
from app.models.passkeys import Passkey
from app.schemas import UserRead
from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.journal_securite import journaliser_securite
from app.utils.lecture_utilisateur import construire_user_read
from app.utils.limiter import (
    LIMITE_DEFI_PASSKEY,
    LIMITE_LECTURE_AUTHENTIFIEE,
    LIMITE_PREFERENCE,
    LIMITE_SECRET_EPROUVE,
    limiter,
)
from app.utils.mots_de_passe import IDENTIFIANTS_INCORRECTS
from app.utils.recuperer import present_ou_404

router = APIRouter(prefix="/auth/passkeys", tags=["auth"])


class PasskeyLue(BaseModel):
    """Ce que la personne voit de sa passkey — jamais sa clé ni son identifiant."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    cree_le: NaiveDatetime
    utilisee_le: NaiveDatetime | None = None


class DemandeDeDefi(CorpsRecu):
    mot_de_passe: str


class PasskeyAEnregistrer(CorpsRecu):
    #: « iPhone », « Ordinateur du bureau » — pour reconnaître laquelle retirer.
    nom: str = Field(min_length=1, max_length=passkeys.NOM_MAX)
    #: La réponse de l'appareil, telle que le navigateur la rend (`PublicKeyCredential`).
    reponse: dict[str, Any]


class PasskeyPresentee(CorpsRecu):
    reponse: dict[str, Any]


class DemandeDeSecours(CorpsRecu):
    email: TexteCourt
    mot_de_passe: str


class LienDeSecours(CorpsRecu):
    jeton: str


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
    exiger_preuve(user, body.mot_de_passe)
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
    refresh_token: str | None = Cookie(default=None),
):
    """Garde la passkey que l'appareil vient de créer pour le défi tiré, et prévient
    la personne par courriel — si ce n'est pas elle, elle le saura."""
    attendue = passkey_admin.passkey_a_enregistrer(session, user)
    try:
        passkey = passkeys.enregistrer(session, user, body.reponse, body.nom)
    except HTTPException:
        #  Le défi présenté est consommé même quand la réponse est refusée.
        session.commit()
        raise
    lue = PasskeyLue.model_validate(passkey)
    if attendue:
        passkey_admin.fermer_les_sessions_sans_passkey(session, user, refresh_token)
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
    #  L'administrateur inscrit après le lot 1b garde au moins une passkey (#3775).
    passkey_admin.exiger_une_passkey_restante(session, user)
    #  Et un compte sans mot de passe, un moyen d'entrer (#3775, lot 2).
    exiger_un_autre_moyen(session, user, passkey)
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
    ouvrir_session(session, user, response, origine=origine_de_la_connexion(request))
    return construire_user_read(user, session, request)


@router.post("/secours", status_code=204, response_class=Response)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def demander_le_lien_de_secours(
    request: Request,
    body: DemandeDeSecours,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
):
    """L'appareil perdu : sur la preuve du mot de passe, un lien part à l'adresse du compte
    pour retirer ses passkeys. Le refus d'un mot de passe faux est celui de la connexion ;
    un compte qui n'exige pas de passkey ne reçoit rien, sans que la réponse le dise."""
    exiger_des_essais(request, body.email)
    user = compte_par_adresse(session, body.email)
    prouve = eprouver_mot_de_passe(body.mot_de_passe, user.hashed_password if user else None)
    if user is None or not prouve:
        compter_un_echec(request, body.email)
        journaliser_securite(
            "connexion_refusee", cible_id=user.id if user else None, detail="lien de secours"
        )
        raise HTTPException(401, IDENTIFIANTS_INCORRECTS)
    if passkey_admin.passkey_exigee(user) and passkey_admin.a_une_passkey(session, user):
        envoyer_le_lien_de_secours(
            session, user, passkey_admin.jeton_de_secours(session, user), background_tasks
        )
        journaliser_securite("lien_de_secours_envoye", acteur_id=user.id, cible_id=user.id)
    return Response(status_code=204)


@router.post("/secours/servir", status_code=204, response_class=Response)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def servir_le_lien_de_secours(
    request: Request, body: LienDeSecours, session: Session = Depends(get_session)
):
    """Retire les passkeys du compte que le lien désigne et ferme toutes ses sessions : la
    connexion suivante, par mot de passe, mène à l'enregistrement d'une passkey neuve.
    Appelée par un geste de la page, jamais à l'ouverture du lien : une messagerie qui
    analyse les liens reçus l'ouvre avant la personne (#1549)."""
    passkey_admin.servir_secours(session, body.jeton)
    session.commit()
    return Response(status_code=204)
