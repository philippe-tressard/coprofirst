"""Entrer par Google ou Apple : tentatives, liens, inscription (#3775, lot 2).

`auth/oidc.py` prouve une identité ; ce module en décide l'effet. Trois usages, et une
tentative ne vaut que pour le sien :

- **connexion** : l'identité est liée à un compte → on l'ouvre comme par mot de passe ;
  elle ne l'est à aucun → une inscription s'ouvre, sans mot de passe à choisir ;
- **liaison** : depuis une session ouverte, mot de passe redemandé, la personne ajoute
  Google ou Apple à SON compte ;
- **inscription** : le formulaire ordinaire se termine avec l'identité prouvée à la place
  du mot de passe. Le compte attend sa validation et la vérification de son adresse,
  comme tout autre.

## Les règles

- 🔴 **Jamais un lien sur la seule adresse de courriel.** Une adresse annoncée par un
  fournisseur peut être un relais (Apple) ou n'avoir jamais été vérifiée : un compte qui
  porte la même n'est ni ouvert, ni lié. La personne se connecte d'abord, puis lie.
- **Un retour ne vaut que dans l'onglet qui l'a commencé** (`navigateur`) : sans cela, une
  adresse de retour envoyée à quelqu'un lierait le Google d'un autre à son compte, ou
  l'ouvrirait dans une session qui n'est pas la sienne.
- **Une tentative sert une fois**, juste ou fausse, et vit quelques minutes.
- **L'administrateur tenu à sa passkey le reste** : l'appelant pose
  `passkey_admin.exiger_passkey_a_la_connexion`, comme après le mot de passe.
- **Retirer un lien ferme les autres sessions** (`revoquer_sessions`), comme une passkey ;
  le dernier moyen d'entrer ne se retire pas.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, exists
from sqlmodel import Session, select

from app import contexte
from app.auth import oidc
from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_rafraichissement import revoquer_sessions
from app.models.core import Utilisateur
from app.models.identites import IdentiteExterne, TentativeExterne
from app.models.passkeys import Passkey
from app.utils import horloge
from app.utils.journal_securite import journaliser_securite

CONNEXION = "connexion"
LIAISON = "liaison"
INSCRIPTION = "inscription"

#: L'aller-retour chez le fournisseur, second facteur compris.
DUREE_TENTATIVE = timedelta(minutes=15)
#: Le temps de remplir le formulaire d'inscription.
DUREE_INSCRIPTION = timedelta(minutes=45)

REFUSEE = "La connexion n’a pas abouti. Recommencez depuis la page de connexion."
LIAISON_REFUSEE = "Le lien n’a pas abouti. Recommencez depuis votre profil."
INSCRIPTION_ECHUE = (
    "Le délai pour créer votre compte est passé. Recommencez depuis la page de connexion."
)
DEJA_LIEE_AILLEURS = "Ce compte Google ou Apple est déjà lié à un autre compte de ce site."
DEJA_UN_LIEN = "Votre compte est déjà lié à ce service : retirez d’abord le lien existant."
DERNIER_MOYEN = (
    "C’est votre seul moyen de vous connecter : posez d’abord un mot de passe par « Mot de "
    "passe oublié », sur la page de connexion."
)


@dataclass(frozen=True)
class Depart:
    """Où envoyer le navigateur, et le secret que son onglet garde jusqu'au retour."""

    adresse: str
    navigateur: str


def purger_tentatives(session: Session, maintenant: datetime) -> int:
    """Supprime les tentatives échues. Ne valide pas la transaction. Appelée à chaque
    tentative neuve, et chaque jour par `utils/maintenance` : sans elle, l'identifiant Google
    ou Apple d'une inscription abandonnée resterait jusqu'à la tentative suivante."""
    return (
        session.exec(
            delete(TentativeExterne).where(TentativeExterne.expire_le < maintenant)
        ).rowcount
        or 0
    )


def _tirer(session: Session, brut: str, navigateur: str, duree: timedelta, **champs) -> None:
    """Écrit une tentative et emporte les échues. Ne valide pas la transaction."""
    maintenant = horloge.maintenant()
    purger_tentatives(session, maintenant)
    session.add(
        TentativeExterne(
            demande=empreinte(brut),
            navigateur=empreinte(navigateur),
            expire_le=maintenant + duree,
            **champs,
        )
    )


def _servir(session: Session, brut: str, navigateur: str, usage: str, utilisateur_id=None):
    """La tentative que `brut` désigne, SUPPRIMÉE, ou `None` : inconnue, déjà servie, échue,
    d'un autre usage, d'un autre compte ou d'un autre onglet."""
    ligne = session.exec(
        #  Verrouillée : de deux présentations simultanées, une seule la trouve.
        select(TentativeExterne)
        .where(TentativeExterne.demande == empreinte(brut))
        .with_for_update()
    ).first()
    if ligne is None:
        return None
    session.delete(ligne)
    session.flush()
    juste = (
        ligne.usage == usage
        and ligne.utilisateur_id == utilisateur_id
        and secrets.compare_digest(ligne.navigateur, empreinte(navigateur))
        and ligne.expire_le >= horloge.maintenant()
    )
    return ligne if juste else None


def demarrer(
    session: Session, code_fournisseur: str, usage: str, utilisateur_id: int | None = None
) -> Depart:
    """Prépare un aller chez le fournisseur ; valide la transaction.

    L'état commence par l'identifiant de la copropriété : le retour arrive à l'adresse de
    l'INSTALLATION, qui y lit où renvoyer (`routers/identites_retour`). Il n'autorise rien :
    seule la base de cette copropriété connaît la suite.
    """
    fournisseur = oidc.fournisseur_servi(code_fournisseur)
    etat = f"{contexte.courante().identifiant}.{secrets.token_urlsafe(32)}"
    navigateur, nonce, verificateur = (secrets.token_urlsafe(32) for _ in range(3))
    #  La connexion à la base est rendue pendant qu'on attend le fournisseur (#3899).
    session.commit()
    adresse = oidc.adresse_de_depart(fournisseur, etat, nonce, verificateur)
    _tirer(
        session,
        etat,
        navigateur,
        DUREE_TENTATIVE,
        usage=usage,
        fournisseur=fournisseur.code,
        nonce=nonce,
        verificateur=verificateur,
        utilisateur_id=utilisateur_id,
    )
    session.commit()
    return Depart(adresse, navigateur)


def _refuser(detail: str, cible_id: int | None = None) -> HTTPException:
    """Le refus d'un retour : journalisé, et la même réponse quel qu'en soit le motif.

    D'une liaison (`cible_id`), 400 : la session est ouverte. Un 401 la ferait renouveler,
    et le client rejouerait un retour déjà servi.
    """
    journaliser_securite("connexion_refusee", cible_id=cible_id, detail=detail)
    return HTTPException(401, REFUSEE) if cible_id is None else HTTPException(400, LIAISON_REFUSEE)


def terminer(
    session: Session,
    etat: str,
    code: str,
    navigateur: str,
    usage: str,
    utilisateur_id: int | None = None,
) -> tuple[oidc.Fournisseur, oidc.Identite]:
    """Au retour : sert la tentative, puis fait prouver l'identité — sinon 401, ou 400 d'une liaison.

    🔴 La tentative est validée comme servie AVANT l'appel au fournisseur : elle ne resservira
    pas, et la connexion à la base est rendue pendant qu'on l'attend (#3899).
    """
    ligne = _servir(session, etat, navigateur, usage, utilisateur_id)
    attendu = (ligne.fournisseur, ligne.nonce, ligne.verificateur) if ligne else None
    session.commit()
    if attendu is None:
        raise _refuser("identité externe : tentative inconnue ou échue", utilisateur_id)
    code_fournisseur, nonce, verificateur = attendu
    fournisseur = oidc.fournisseur_servi(code_fournisseur)
    try:
        return fournisseur, oidc.identite_prouvee(fournisseur, code, nonce, verificateur)
    except oidc.IdentiteRefusee as erreur:
        raise _refuser(f"{fournisseur.code} : {erreur}", utilisateur_id) from erreur


def _lien(session: Session, fournisseur: str, sujet: str) -> IdentiteExterne | None:
    return session.exec(
        select(IdentiteExterne).where(
            IdentiteExterne.fournisseur == fournisseur, IdentiteExterne.sujet == sujet
        )
    ).first()


def compte_de_l_identite(
    session: Session, fournisseur: oidc.Fournisseur, identite: oidc.Identite
) -> Utilisateur | None:
    """Le compte lié à cette identité, ou `None`. L'appelant le juge ensuite comme après un
    mot de passe. Ne valide pas la transaction."""
    lien = _lien(session, fournisseur.code, identite.sujet)
    if lien is None:
        return None
    lien.utilisee_le = horloge.maintenant()
    session.add(lien)
    return session.get(Utilisateur, lien.utilisateur_id)


def ouvrir_l_inscription(
    session: Session, fournisseur: oidc.Fournisseur, identite: oidc.Identite, navigateur: str
) -> str:
    """Aucun compte n'est lié : le jeton qui tiendra lieu de mot de passe au formulaire
    d'inscription, dans le même onglet. Valide la transaction."""
    jeton = secrets.token_urlsafe(32)
    _tirer(
        session,
        jeton,
        navigateur,
        DUREE_INSCRIPTION,
        usage=INSCRIPTION,
        fournisseur=fournisseur.code,
        sujet=identite.sujet,
    )
    session.commit()
    return jeton


def servir_l_inscription(session: Session, jeton: str, navigateur: str) -> tuple[str, str]:
    """`(fournisseur, sujet)` prouvés pour cette inscription — 400 si le jeton ne vaut plus.
    Ne valide pas la transaction : une inscription refusée ensuite garde son jeton."""
    ligne = _servir(session, jeton, navigateur, INSCRIPTION)
    if ligne is None or ligne.sujet is None:
        raise HTTPException(400, INSCRIPTION_ECHUE)
    prouve = (ligne.fournisseur, ligne.sujet)
    if _lien(session, *prouve) is not None:
        raise HTTPException(409, DEJA_LIEE_AILLEURS)
    return prouve


def lier(session: Session, user: Utilisateur, fournisseur: str, sujet: str) -> IdentiteExterne:
    """Pose le lien — 409 si l'identité ouvre un autre compte, ou si celui-ci en a déjà une
    du même fournisseur. Ne valide pas la transaction."""
    existant = _lien(session, fournisseur, sujet)
    if existant is not None and existant.utilisateur_id != user.id:
        raise HTTPException(409, DEJA_LIEE_AILLEURS)
    if any(lien.fournisseur == fournisseur for lien in liens_du_compte(session, user)):
        raise HTTPException(409, DEJA_UN_LIEN)
    lien = IdentiteExterne(utilisateur_id=user.id, fournisseur=fournisseur, sujet=sujet)
    session.add(lien)
    session.flush()
    journaliser_securite(
        "identite_externe_ajoutee", acteur_id=user.id, cible_id=user.id, detail=fournisseur
    )
    return lien


def liens_du_compte(session: Session, user: Utilisateur) -> list[IdentiteExterne]:
    """Les identités externes de la personne, la plus ancienne d'abord."""
    return list(
        session.exec(
            select(IdentiteExterne)
            .where(IdentiteExterne.utilisateur_id == user.id)
            .order_by(IdentiteExterne.id)
        ).all()
    )


def exiger_un_autre_moyen(
    session: Session, user: Utilisateur, retire: IdentiteExterne | Passkey
) -> None:
    """409 avant de retirer le dernier moyen d'entrer d'un compte sans mot de passe."""
    if user.hashed_password:
        return
    for modele in (IdentiteExterne, Passkey):
        reste = select(exists().where(modele.utilisateur_id == user.id))
        if isinstance(retire, modele):
            reste = select(exists().where(modele.utilisateur_id == user.id, modele.id != retire.id))
        if session.exec(reste).one():
            return
    raise HTTPException(409, DERNIER_MOYEN)


def retirer(
    session: Session, user: Utilisateur, lien: IdentiteExterne, jeton_courant: str | None
) -> int:
    """Retire le lien et ferme les AUTRES sessions du compte ; rend leur nombre.
    Ne valide pas la transaction."""
    exiger_un_autre_moyen(session, user, lien)
    fournisseur = lien.fournisseur
    session.delete(lien)
    fermees = revoquer_sessions(session, user.id, sauf=jeton_courant)
    journaliser_securite(
        "identite_externe_retiree",
        acteur_id=user.id,
        cible_id=user.id,
        detail=f"{fournisseur} sessions_fermees={fermees}",
    )
    return fermees
