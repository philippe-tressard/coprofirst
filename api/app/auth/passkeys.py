"""Les passkeys d'un compte : les enregistrer, s'en servir pour entrer, les retirer (#3775).

## Ce que c'est, et ce que ce n'est pas

Une passkey (WebAuthn) est une paire de clés gardée par l'appareil de la personne et
déverrouillée par son visage, son empreinte ou son code. Elle S'AJOUTE au mot de passe,
qui reste toujours accepté (arbitré le 20/12/2026) : rien ici n'est obligatoire, et un
compte qui n'en enregistre aucune ne voit rien changer.

Elle ne remplace pas la session : une connexion par passkey prouve une identité, puis
`auth/session_ouverte.ouvrir_session` pose les mêmes cookies que la connexion par mot de
passe. Rotation, rejeu, `sid`, jetons d'appareil : tout reste où il était.

## Les règles

- **Le domaine (RP ID) est l'hôte de la copropriété servie** (`contexte.courante().adresse`),
  jamais un hôte parent : sur une installation commune, un domaine partagé laisserait la
  passkey d'une copropriété se présenter à une autre. Une adresse qui n'est ni un nom de
  domaine public ni `localhost` (une IP, l'`ORIGIN` d'un standby) n'a pas de passkeys.
- **Enregistrer redemande le mot de passe** : une session laissée ouverte ne suffit pas à
  poser un moyen d'entrer DURABLE — même règle que le changement d'adresse (#1549).
- **La connexion ne reçoit aucune adresse** : l'appareil présente lui-même la passkey du
  site (identifiant résident). La route publique ne dit donc de personne s'il a un
  compte, ni s'il a une passkey.
- **Les origines admises sont fermées** : `https://<hôte>` (le navigateur, l'app iOS) et
  l'origine de l'app Android installée par Google Play (`origines_apps`, #3904) — rien
  d'autre, ni la clé de débogage, ni une origine `android:` arbitraire.
- **La personne est vérifiée** (`user_verification` exigée) : un appareil déverrouillé
  qui traîne ne suffit pas, il faut le visage, l'empreinte ou le code.
- **Aucune attestation** : on ne demande pas à l'appareil de prouver sa marque.
- **Retirer ferme les autres sessions** (`revoquer_sessions`), comme un mot de passe
  posé : une session ouverte avec la passkey retirée ne lui survit pas. Celle qui
  retire est gardée.

🔒 `tests/test_passkeys.py` (les cérémonies de bout en bout, avec un appareil logiciel :
`tests/aides_passkeys.py`).
"""

from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlmodel import Session, select
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import options_to_json_dict
from webauthn.helpers.exceptions import InvalidAuthenticationResponse, InvalidRegistrationResponse
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app import contexte
from app.auth import passkeys_defis
from app.auth.origines_apps import ORIGINES_ANDROID
from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_rafraichissement import revoquer_sessions
from app.auth.passkeys_defis import depuis_base64url, en_base64url
from app.models.core import Utilisateur
from app.models.passkeys import Passkey
from app.utils import horloge
from app.utils.config_site import lire_cles
from app.utils.journal_securite import journaliser_securite
from app.utils.liens import est_adresse_publique, nom_site
from app.utils.noms import nom_affiche

#: Ce qu'un compte peut enregistrer : un téléphone, un ordinateur, une clé de secours et
#: de la marge — au-delà, ce n'est plus une personne qui range ses appareils.
PLAFOND_PAR_COMPTE = 10

NOM_MAX = 60

INDISPONIBLES = "Les passkeys ne sont pas disponibles à cette adresse."
PLAFOND_ATTEINT = "Vous avez atteint le nombre maximal de passkeys : retirez-en une d’abord."
ENREGISTREMENT_REFUSE = "Cette passkey n’a pas pu être enregistrée. Recommencez l’ajout."
#: Une seule phrase pour tous les motifs (`_refuser`). Elle nomme le cas courant : un ajout
#: interrompu laisse sur l'appareil une passkey que le site n'a jamais reçue (#4059).
NON_RECONNUE = (
    "Passkey non reconnue : elle n’est pas enregistrée sur ce site, ou la demande a expiré. "
    "Réessayez, ou connectez-vous avec votre mot de passe."
)

#: Les hôtes sans point que WebAuthn accepte : le poste de développement et les tests.
_HOTES_LOCAUX = frozenset({"localhost"})


def domaine() -> tuple[str, str]:
    """`(RP ID, origine attendue)` de la copropriété servie — 409 si elle n'en a pas."""
    morceaux = urlsplit(contexte.courante().adresse.strip())
    hote = morceaux.hostname or ""
    if morceaux.scheme not in {"http", "https"} or not (
        hote in _HOTES_LOCAUX or est_adresse_publique(contexte.courante().adresse)
    ):
        raise HTTPException(409, INDISPONIBLES)
    return hote, f"{morceaux.scheme}://{morceaux.netloc}"


def origines_admises(origine: str) -> list[str]:
    """Les origines qu'une réponse WebAuthn peut porter : celle du site, et les apps."""
    return [origine, *ORIGINES_ANDROID]


def passkeys_du_compte(session: Session, user: Utilisateur) -> list[Passkey]:
    """Les passkeys de la personne, la plus récente d'abord."""
    return list(
        session.exec(
            select(Passkey)
            .where(Passkey.utilisateur_id == user.id)
            .order_by(Passkey.cree_le.desc(), Passkey.id.desc())
        ).all()
    )


def _poignee(user: Utilisateur) -> bytes:
    """L'identifiant que l'appareil range avec la passkey : stable pour le compte, et
    opaque — WebAuthn interdit d'y mettre une adresse ou un nom."""
    return bytes.fromhex(empreinte(f"passkey-compte:{user.id}"))


def options_d_enregistrement(session: Session, user: Utilisateur) -> dict:
    """Ce que le navigateur passe à `navigator.credentials.create` — un défi tiré pour
    ce compte, et ses passkeys déjà connues, que l'appareil ne redoublera pas."""
    rp_id, _ = domaine()
    existantes = passkeys_du_compte(session, user)
    if len(existantes) >= PLAFOND_PAR_COMPTE:
        raise HTTPException(409, PLAFOND_ATTEINT)
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name=nom_site(lire_cles(session, ("site_nom",)).get("site_nom")),
        user_id=_poignee(user),
        user_name=user.email,
        user_display_name=nom_affiche(user.prenom, user.nom) or user.email,
        challenge=passkeys_defis.tirer(session, passkeys_defis.ENREGISTREMENT, user.id),
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=depuis_base64url(p.identifiant)) for p in existantes
        ],
    )
    return options_to_json_dict(options)


def enregistrer(session: Session, user: Utilisateur, reponse: dict, nom: str) -> Passkey:
    """Vérifie la réponse de l'appareil et garde la passkey — 400 si elle ne vaut rien.
    Ne valide pas la transaction : l'appelant décide quand elle se termine."""
    rp_id, origine = domaine()
    defi = passkeys_defis.servir(session, reponse, passkeys_defis.ENREGISTREMENT, user.id)
    if defi is None or len(passkeys_du_compte(session, user)) >= PLAFOND_PAR_COMPTE:
        raise HTTPException(400, ENREGISTREMENT_REFUSE)
    try:
        verifiee = verify_registration_response(
            credential=reponse,
            expected_challenge=defi.octets,
            expected_rp_id=rp_id,
            expected_origin=origines_admises(origine),
            require_user_verification=True,
        )
    except (InvalidRegistrationResponse, ValueError, KeyError, TypeError) as erreur:
        raise HTTPException(400, ENREGISTREMENT_REFUSE) from erreur
    identifiant = en_base64url(verifiee.credential_id)
    if session.exec(select(Passkey).where(Passkey.identifiant == identifiant)).first():
        raise HTTPException(400, ENREGISTREMENT_REFUSE)
    passkey = Passkey(
        utilisateur_id=user.id,
        identifiant=identifiant,
        cle_publique=en_base64url(verifiee.credential_public_key),
        compteur=verifiee.sign_count,
        nom=nom.strip()[:NOM_MAX],
    )
    session.add(passkey)
    session.flush()
    journaliser_securite(
        "passkey_ajoutee", acteur_id=user.id, cible_id=user.id, detail=f"passkey {passkey.id}"
    )
    return passkey


def options_de_connexion(
    session: Session, usage: str = passkeys_defis.CONNEXION, condense_app: str | None = None
) -> dict:
    """Ce que le navigateur passe à `navigator.credentials.get` : un défi, et aucune
    liste de passkeys — l'appareil propose celles qu'il garde pour ce site. `usage` et
    `condense_app` : la connexion de l'app par le navigateur (`auth/remise_app`)."""
    rp_id, _ = domaine()
    options = generate_authentication_options(
        rp_id=rp_id,
        challenge=passkeys_defis.tirer(session, usage, condense_app=condense_app),
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return options_to_json_dict(options)


def _refuser(detail: str, cible_id: int | None = None) -> HTTPException:
    """Le refus d'une connexion par passkey : journalisé, et la même réponse quel qu'en
    soit le motif — l'appelant n'apprend pas ce qui a manqué."""
    journaliser_securite("connexion_refusee", cible_id=cible_id, detail=detail)
    return HTTPException(401, NON_RECONNUE)


def compte_de_la_passkey(session: Session, reponse: dict) -> Utilisateur:
    """Le compte d'une connexion au site, ou depuis l'app par sa voie native (`eprouver`)."""
    _, origine = domaine()
    return eprouver(session, reponse, passkeys_defis.CONNEXION, origines_admises(origine))[0]


def eprouver(
    session: Session, reponse: dict, usage: str, origines: list[str]
) -> tuple[Utilisateur, str | None]:
    """Le compte que la passkey présentée désigne, sa signature vérifiée — 401 sinon — et
    le condensé que son défi portait (`auth/remise_app` ; `None` ailleurs).

    Le défi est consommé AVANT toute autre lecture : une réponse rejouée est refusée
    même si tout le reste en est juste. L'appelant juge ensuite le compte comme le fait
    la connexion par mot de passe (`session_ouverte.exiger_compte_ouvert`) et ouvre la
    session. Ne valide pas la transaction.
    """
    rp_id, _ = domaine()
    defi = passkeys_defis.servir(session, reponse, usage)
    presentee = reponse.get("id")
    passkey = (
        session.exec(select(Passkey).where(Passkey.identifiant == presentee)).first()
        if isinstance(presentee, str)
        else None
    )
    if defi is None or passkey is None:
        raise _refuser("passkey inconnue ou défi échu")
    try:
        verifiee = verify_authentication_response(
            credential=reponse,
            expected_challenge=defi.octets,
            expected_rp_id=rp_id,
            expected_origin=origines,
            credential_public_key=depuis_base64url(passkey.cle_publique),
            credential_current_sign_count=passkey.compteur,
            require_user_verification=True,
        )
    except (InvalidAuthenticationResponse, ValueError, KeyError, TypeError) as erreur:
        raise _refuser("passkey", passkey.utilisateur_id) from erreur
    user = session.get(Utilisateur, passkey.utilisateur_id)
    if user is None:
        raise _refuser("passkey sans compte")
    passkey.compteur = verifiee.new_sign_count
    passkey.utilisee_le = horloge.maintenant()
    session.add(passkey)
    return user, defi.condense_app


def retirer(
    session: Session, user: Utilisateur, passkey: Passkey, jeton_courant: str | None
) -> int:
    """Retire la passkey et ferme les AUTRES sessions du compte ; rend leur nombre.
    Ne valide pas la transaction."""
    retiree = passkey.id
    session.delete(passkey)
    fermees = revoquer_sessions(session, user.id, sauf=jeton_courant)
    journaliser_securite(
        "passkey_retiree",
        acteur_id=user.id,
        cible_id=user.id,
        detail=f"passkey {retiree} sessions_fermees={fermees}",
    )
    return fermees
