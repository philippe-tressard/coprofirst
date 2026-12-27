"""Google et Apple : entrer, lier son compte, voir et retirer ses liens (#3775, lot 2).

Sixième routeur sous `/auth`, monté par `auth_montage`. Les règles vivent dans
`auth/identites_externes.py`, le protocole dans `auth/oidc.py` ; ici, les routes, leurs
limites et leurs schémas.

Deux gestes, deux temps chacun — l'écran demande où aller (`…/depart`), la personne
s'identifie chez le fournisseur, l'écran rapporte le code :

- **entrer** (public) : `POST /auth/identites/connexion/depart`, puis
  `POST /auth/identites/connexion`, qui ouvre la session — ou une inscription, quand
  l'identité n'est liée à aucun compte ;
- **lier** (session ouverte, mot de passe redemandé) :
  `POST /auth/identites/liaison/depart`, puis `POST /auth/identites/liaison`.

Entre les deux, le fournisseur rend la personne à l'adresse de l'INSTALLATION
(`routers/identites_retour`), qui la renvoie sur le site de sa copropriété.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Request, Response
from pydantic import BaseModel, Field, NaiveDatetime
from sqlmodel import Session

from app.auth import identites_externes as regles
from app.auth import oidc
from app.auth.appartenance import appareil_du_compte
from app.auth.deps import get_current_user
from app.auth.identites_avis import prevenir_du_lien
from app.auth.passkey_admin import exiger_passkey_a_la_connexion
from app.auth.preuve_identite import exiger_preuve
from app.auth.session_ouverte import exiger_compte_ouvert, ouvrir_session
from app.database import get_session
from app.models.core import Utilisateur
from app.models.identites import IdentiteExterne
from app.schemas import UserRead
from app.schemas_communs import CorpsRecu
from app.utils.lecture_utilisateur import construire_user_read
from app.utils.limiter import (
    LIMITE_DEFI_PASSKEY,
    LIMITE_LECTURE_AUTHENTIFIEE,
    LIMITE_LECTURE_PUBLIQUE,
    LIMITE_PREFERENCE,
    LIMITE_SECRET_EPROUVE,
    limiter,
)
from app.utils.recuperer import present_ou_404

router = APIRouter(prefix="/auth/identites", tags=["auth"])


class FournisseurServi(BaseModel):
    #: `google` ou `apple`.
    code: str
    nom: str


class DemandeDeDepart(CorpsRecu):
    fournisseur: str = Field(max_length=20)


class DemandeDeLiaison(DemandeDeDepart):
    mot_de_passe: str


class DepartServi(BaseModel):
    #: L'adresse du fournisseur, où l'écran navigue.
    adresse: str
    #: Le secret de l'onglet : à garder jusqu'au retour, et à rapporter avec le code.
    navigateur: str


class RetourIdentite(CorpsRecu):
    """Ce que le fournisseur a rendu, et le secret de l'onglet qui avait commencé."""

    etat: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=1, max_length=4096)
    navigateur: str = Field(min_length=1, max_length=100)


class EntreeExterne(BaseModel):
    """La session est ouverte (`utilisateur`), ou aucun compte n'est lié (`inscription`)."""

    fournisseur: str
    utilisateur: UserRead | None = None
    #: Le jeton que le formulaire d'inscription présente à la place d'un mot de passe.
    inscription: str | None = None
    #: L'adresse annoncée par le fournisseur, à proposer dans ce formulaire.
    email: str = ""


class IdentiteLue(BaseModel):
    """Un lien du compte — jamais le sujet."""

    id: int
    fournisseur: str
    nom: str
    cree_le: NaiveDatetime
    utilisee_le: NaiveDatetime | None = None


#: Le nom affiché d'un lien, même quand l'installation ne sert plus son fournisseur.
NOMS = {oidc.GOOGLE: "Google", oidc.APPLE: "Apple"}


def _lue(lien: IdentiteExterne) -> IdentiteLue:
    return IdentiteLue(
        id=lien.id,
        fournisseur=lien.fournisseur,
        nom=NOMS.get(lien.fournisseur, lien.fournisseur),
        cree_le=lien.cree_le,
        utilisee_le=lien.utilisee_le,
    )


@router.get("/fournisseurs", response_model=list[FournisseurServi])
@limiter.limit(LIMITE_LECTURE_PUBLIQUE)
def lister_les_fournisseurs(request: Request):
    """Les fournisseurs que cette installation sert — une liste vide : aucun bouton."""
    return [FournisseurServi(code=f.code, nom=f.nom) for f in oidc.fournisseurs().values()]


@router.get("", response_model=list[IdentiteLue])
@limiter.limit(LIMITE_LECTURE_AUTHENTIFIEE)
def lister_mes_identites(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Les comptes Google et Apple liés au mien."""
    return [_lue(lien) for lien in regles.liens_du_compte(session, user)]


@router.post("/connexion/depart", response_model=DepartServi)
@limiter.limit(LIMITE_DEFI_PASSKEY)
def partir_pour_entrer(
    request: Request, body: DemandeDeDepart, session: Session = Depends(get_session)
):
    """Où aller s'identifier — public, et ne dit rien de personne."""
    return vars(regles.demarrer(session, body.fournisseur, regles.CONNEXION))


@router.post("/connexion", response_model=EntreeExterne)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def entrer_par_un_fournisseur(
    request: Request,
    body: RetourIdentite,
    response: Response,
    session: Session = Depends(get_session),
):
    """Ouvre la session du compte lié — la même que `POST /auth/login` —, ou une inscription
    quand aucun ne l'est. Un compte qui porte la même ADRESSE n'est jamais ouvert."""
    fournisseur, identite = regles.terminer(
        session, body.etat, body.code, body.navigateur, regles.CONNEXION
    )
    user = regles.compte_de_l_identite(session, fournisseur, identite)
    if user is None:
        jeton = regles.ouvrir_l_inscription(session, fournisseur, identite, body.navigateur)
        return EntreeExterne(fournisseur=fournisseur.code, inscription=jeton, email=identite.email)
    exiger_compte_ouvert(user)
    #  L'administrateur tenu à sa passkey le reste : Google ou Apple n'en dispense pas.
    exiger_passkey_a_la_connexion(session, user)
    #  `ouvrir_session` committe : la date d'usage du lien part avec.
    ouvrir_session(session, user, response)
    return EntreeExterne(
        fournisseur=fournisseur.code, utilisateur=construire_user_read(user, session, request)
    )


@router.post("/liaison/depart", response_model=DepartServi)
@limiter.limit(LIMITE_SECRET_EPROUVE)
def partir_pour_lier(
    request: Request,
    body: DemandeDeLiaison,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Où aller pour lier son compte, contre le mot de passe : comme une passkey, un lien
    est un moyen durable d'entrer, et une session laissée ouverte n'y suffit pas."""
    exiger_preuve(user, body.mot_de_passe)
    return vars(regles.demarrer(session, body.fournisseur, regles.LIAISON, user.id))


@router.post("/liaison", response_model=IdentiteLue, status_code=201)
@limiter.limit(LIMITE_DEFI_PASSKEY)
def lier_mon_compte(
    request: Request,
    body: RetourIdentite,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Lie l'identité prouvée à mon compte, et me prévient par courriel."""
    fournisseur, identite = regles.terminer(
        session, body.etat, body.code, body.navigateur, regles.LIAISON, user.id
    )
    lien = regles.lier(session, user, fournisseur.code, identite.sujet)
    lue = _lue(lien)
    prevenir_du_lien(session, user, fournisseur.nom, background_tasks)
    session.commit()
    return lue


@router.delete("/{identite_id}", status_code=204, response_class=Response)
@limiter.limit(LIMITE_PREFERENCE)
def retirer_une_identite(
    request: Request,
    identite_id: int,
    refresh_token: str | None = Cookie(default=None),
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Retire un de mes liens, et ferme mes autres sessions. 409 : c'est mon seul moyen
    d'entrer."""
    lien = present_ou_404(
        appareil_du_compte(session, IdentiteExterne, identite_id, user), "Lien introuvable."
    )
    regles.retirer(session, user, lien, refresh_token)
    session.commit()
    return Response(status_code=204)
