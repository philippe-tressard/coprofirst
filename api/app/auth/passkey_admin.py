"""La passkey de l'administrateur inscrit après le lot 1b, présentée à chaque connexion (#3775).

## La règle — arbitrée le 20/12/2026

Rien n'est obligatoire, sauf une chose : un compte **créé après la livraison** de ce lot
(`Utilisateur.passkey_exigible`, posé par l'inscription et le seed, migration 0385) qui
porte le rôle **Admin** doit entrer avec sa passkey. Les comptes plus anciens, le conseil
syndical et l'opérateur sans rôle Admin n'ont aucune contrainte nouvelle.

La règle ne vaut que là où une passkey peut servir (`passkeys_offertes`) : une adresse sans
passkeys (une IP, l'`ORIGIN` d'un standby) ou la démo publique la suspendent — sinon
l'administrateur y serait enfermé dehors.

## Les trois temps

1. **Aucune passkey encore** : le mot de passe ouvre une session RESTREINTE — comme le mot
   de passe temporaire (`auth/mot_de_passe_a_changer`, même table de chemins admis, même
   défaut fermé). Elle ne sert qu'à enregistrer la passkey (`MOTIF`, `ROUTES_ADMISES`). Le
   mot de passe temporaire se change d'abord : sa route est admise ici aussi.
2. **Une passkey enregistrée** : le mot de passe seul n'ouvre plus rien, et les sessions
   qu'il avait ouvertes se ferment (`fermer_les_sessions_sans_passkey`) — de même quand le
   rôle Admin arrive à un compte qui a déjà la sienne
   (`exiger_passkey_a_la_connexion`) — on entre par `POST /auth/passkeys/connexion`. La
   dernière passkey ne se retire pas (`exiger_une_passkey_restante`).
3. **L'appareil perdu** : un lien envoyé à l'adresse du compte, sur la preuve du mot de
   passe, retire ses passkeys et ferme ses sessions (`jeton_de_secours`, `servir_secours`).
   La connexion suivante revient au temps 1. Choix de Philippe du 21/12/2026, voie
   recommandée écartée (codes de secours) : la sûreté tient alors au mot de passe ET à la
   boîte aux lettres. D'où les bornes du lien : il ne s'obtient qu'avec le mot de passe,
   vit trente minutes, ne sert qu'une fois (il désigne les passkeys qu'il retire), et
   tombe avec un mot de passe changé.

🔒 `tests/test_passkey_admin.py`.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, exists
from sqlalchemy.orm import object_session
from sqlmodel import Session, select

from app.auth import passkeys
from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_rafraichissement import fermer_les_connexions, revoquer_sessions
from app.auth.jwt import creer_jeton_court, decode_token, empreinte_du_compte
from app.auth.mot_de_passe_a_changer import chemin_demande
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.passkeys import Passkey
from app.utils.demo import est_demo
from app.utils.journal_securite import journaliser_securite

#: Le motif du refus d'une session restreinte, stable : le site et les apps le reconnaissent.
MOTIF = "passkey_a_enregistrer"
MESSAGE = "Votre compte d’administrateur exige une passkey : enregistrez-la pour continuer."

PASSKEY_EXIGEE = (
    "Ce compte d’administrateur se connecte avec sa passkey : "
    "utilisez « Se connecter avec une passkey »."
)
DERNIERE_PASSKEY = (
    "Votre compte d’administrateur exige une passkey : ajoutez-en une autre avant de retirer "
    "celle-ci."
)
LIEN_INVALIDE = "Ce lien n’est plus valable : demandez-en un nouveau depuis la page de connexion."

#: 🔴 Ce qu'une session restreinte peut appeler — `(méthode, chemin servi)`. Ajouter une ligne
#: ouvre une route à un administrateur qui n'a prouvé que son mot de passe.
ROUTES_ADMISES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/auth/me"),
        ("POST", "/auth/change-password"),
        ("GET", "/auth/passkeys"),
        ("POST", "/auth/passkeys/defi"),
        ("POST", "/auth/passkeys"),
    }
)

#: Le type du jeton de secours, et sa durée : le temps de lire un courriel.
TYPE_SECOURS = "secours_passkey"
DUREE_SECOURS = timedelta(minutes=30)


def passkeys_offertes() -> bool:
    """Une passkey peut-elle servir ICI ? Ni sur une adresse sans passkeys, ni en démo."""
    if est_demo():
        return False
    try:
        passkeys.domaine()
    except HTTPException:
        return False
    return True


def _concerne(user: Utilisateur) -> bool:
    """La partie de la règle qui ne lit pas la base : compte d'après le lot, rôle Admin."""
    return bool(user.passkey_exigible) and user.has_role(RoleUtilisateur.admin)


def passkey_exigee(user: Utilisateur) -> bool:
    """La passkey est-elle exigée de ce compte, ici ? Aucune lecture de la base."""
    return _concerne(user) and passkeys_offertes()


def a_une_passkey(session: Session, user: Utilisateur) -> bool:
    return bool(session.exec(select(exists().where(Passkey.utilisateur_id == user.id))).one())


def passkey_a_enregistrer(session: Session, user: Utilisateur) -> bool:
    """Le compte doit-il enregistrer sa passkey avant tout autre geste ?"""
    return passkey_exigee(user) and not a_une_passkey(session, user)


def exiger_passkey_enregistree(user: Utilisateur, request: Request) -> Utilisateur:
    """Rend le compte, ou lève 403 (`MOTIF`) si sa passkey reste à enregistrer et que la
    route demandée n'est pas de celles qui y mènent. Appelée par `deps.get_current_user` :
    un compte qui n'est pas concerné ne coûte aucune lecture."""
    if not _concerne(user) or (request.method, chemin_demande(request)) in ROUTES_ADMISES:
        return user
    session = object_session(user)
    if session is not None and passkey_a_enregistrer(session, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail={"code": MOTIF, "message": MESSAGE}
        )
    return user


def exiger_passkey_a_la_connexion(session: Session, user: Utilisateur) -> None:
    """Le mot de passe seul n'ouvre pas la session d'un administrateur qui a sa passkey :
    403, une PHRASE (les apps en circulation lisent `detail` ainsi), reconnue par son code.
    Appelée APRÈS le mot de passe vérifié et `exiger_compte_ouvert`."""
    if passkey_exigee(user) and a_une_passkey(session, user):
        journaliser_securite("connexion_refusee", cible_id=user.id, detail="passkey exigée")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=PASSKEY_EXIGEE)


def exiger_une_passkey_restante(session: Session, user: Utilisateur, *, retirees: int = 1) -> None:
    """409 avant de retirer la dernière passkey d'un compte qui en exige une : il
    retomberait au premier temps, où le mot de passe seul en pose une nouvelle."""
    if passkey_exigee(user) and len(passkeys.passkeys_du_compte(session, user)) <= retirees:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DERNIERE_PASSKEY)


def fermer_les_sessions_sans_passkey(
    session: Session, user: Utilisateur, jeton_courant: str | None = None
) -> int:
    """La passkey vient d'être exigée de ce compte, ou enregistrée : ses autres sessions, ouvertes
    par le mot de passe seul, se ferment. Rend leur nombre.

    Un compte qui n'en exige pas garde les siennes, qu'il ait une passkey ou non. Ne valide pas
    la transaction."""
    if not (passkey_exigee(user) and a_une_passkey(session, user)):
        return 0
    fermees = fermer_les_connexions(session, user.id, sauf=jeton_courant)
    if fermees:
        journaliser_securite(
            "session_fermee", cible_id=user.id, detail=f"jetons={fermees} passkey exigée"
        )
    return fermees


def _empreinte_des_passkeys(session: Session, user: Utilisateur) -> str:
    """Ce que le lien retire : servi, il ne désigne plus rien — il ne sert qu'une fois."""
    identifiants = sorted(p.identifiant for p in passkeys.passkeys_du_compte(session, user))
    return empreinte("secours:" + ",".join(identifiants))[:32]


def jeton_de_secours(session: Session, user: Utilisateur) -> str:
    """Le jeton du lien de secours : le compte, son mot de passe et ses passkeys du moment."""
    return creer_jeton_court(
        TYPE_SECOURS,
        {
            "sub": str(user.id),
            "pwd": empreinte_du_compte(user.hashed_password, user.generation_sessions),
            "pk": _empreinte_des_passkeys(session, user),
        },
        DUREE_SECOURS,
    )


def servir_secours(session: Session, jeton: str) -> Utilisateur:
    """Retire les passkeys du compte que le lien désigne et ferme toutes ses sessions — 400
    si le lien est échu, déjà servi, ou d'avant un mot de passe changé. Ne valide pas la
    transaction."""
    charge = decode_token(jeton)
    user = None
    if charge and charge.get("type") == TYPE_SECOURS and str(charge.get("sub", "")).isdigit():
        user = session.get(Utilisateur, int(charge["sub"]))
    if (
        user is None
        or charge.get("pwd") != empreinte_du_compte(user.hashed_password, user.generation_sessions)
        or charge.get("pk") != _empreinte_des_passkeys(session, user)
        or not a_une_passkey(session, user)
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=LIEN_INVALIDE)
    retirees = session.exec(delete(Passkey).where(Passkey.utilisateur_id == user.id)).rowcount
    fermees = revoquer_sessions(session, user.id)
    journaliser_securite(
        "passkeys_retirees_par_lien",
        acteur_id=user.id,
        cible_id=user.id,
        detail=f"passkeys={retirees} sessions_fermees={fermees}",
    )
    return user
