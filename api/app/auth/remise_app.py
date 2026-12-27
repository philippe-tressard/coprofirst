"""La connexion de l'app par le navigateur : remettre un code, l'échanger (#3905).

L'app ne sait pas toujours présenter une passkey elle-même : sur iOS, seulement pour les
domaines inscrits à sa construction ; sur Android, seulement à partir d'Android 14. Le
navigateur du téléphone, lui, la présente sur tout site. La personne y prouve donc qui elle
est, et l'app reçoit de quoi ouvrir SA session. La spécification — décisions, menaces —
est `specs/architecture/connexion-app-par-navigateur.md`.

## Les règles

- **Le navigateur reçoit un code, jamais une session** : aucun cookie, et une session déjà
  ouverte n'en donne pas. Seule une passkey présentée ici en donne un.
- **Le condensé de l'app (PKCE) s'enregistre avec le défi** et se relit de cette ligne : la
  passkey signe la demande précise de l'app, et rien ne s'y substitue ensuite.
- **Seule l'origine du site est admise** : les origines des apps sont celles de la voie native.
- **Le code sert une fois**, même mal présenté : la consommation se valide AVANT de lever,
  sinon l'exception l'annulerait et le code resservirait.
- **Présenté deux fois, il ferme la session qu'il a ouverte** (RFC 9700) : l'un des deux
  porteurs l'a volé, et on ne sait pas lequel. D'où une ligne gardée dix minutes.
- **L'échange a UN refus** (`EXPIREE`) ; le journal, lui, distingue. Un compte fermé garde
  la phrase de la connexion (`exiger_compte_ouvert`), qu'on ne dit qu'à son titulaire.
- **Une connexion réussie ne s'écrit pas au journal**, comme partout ailleurs : la politique
  de confidentialité n'y annonce que les connexions refusées.

Les codes en attente partent avec les sessions du compte
(`jetons_rafraichissement.revoquer_sessions`).
"""

from __future__ import annotations

import hmac
import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, Response
from sqlalchemy import delete, update
from sqlmodel import Session, select

from app.auth import passkeys, passkeys_defis, pkce
from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_rafraichissement import fermer_session_designee, nouvelle_session
from app.auth.jwt import empreinte_du_compte
from app.auth.origine_session import APP
from app.auth.session_ouverte import exiger_compte_ouvert, ouvrir_session
from app.models.connexion_app import CodeConnexionApp
from app.models.core import Utilisateur
from app.utils import horloge
from app.utils.journal_securite import journaliser_securite

#: Où le navigateur rend la main à l'app — la même adresse pour toutes les installations,
#: que le système ne livre qu'à l'app déclarée par ce domaine (spécification §4.1).
RETOUR = "https://coprofirst.fr/app/retour"

#: Le temps de revenir dans l'app : l'échange suit le retour.
DUREE = timedelta(seconds=60)
#: Combien un code reste en base, servi ou non, à compter de sa remise.
GARDE = timedelta(minutes=10)

EXPIREE = "Cette connexion a expiré. Recommencez depuis l’app."


def purger_echus(session: Session, maintenant: datetime) -> int:
    """Supprime les codes dont la garde est passée. Ne valide pas la transaction. Appelée à
    chaque remise, et chaque jour par `utils/maintenance` : la politique servie promet « au
    plus tard le lendemain » (#4108)."""
    return (
        session.exec(
            delete(CodeConnexionApp).where(CodeConnexionApp.expire_le < maintenant + DUREE - GARDE)
        ).rowcount
        or 0
    )


def options(session: Session, condense_app: str) -> dict:
    """Le défi que la page fait signer, lié au condensé que l'app a tiré."""
    return passkeys.options_de_connexion(session, passkeys_defis.CONNEXION_APP, condense_app)


def remettre(session: Session, reponse: dict) -> str:
    """Le code, contre une passkey présentée ici — 401 si elle ne prouve rien, 403 si le
    compte n'ouvre pas de session. Valide la transaction."""
    _, origine = passkeys.domaine()
    try:
        user, condense_app = passkeys.eprouver(
            session, reponse, passkeys_defis.CONNEXION_APP, [origine]
        )
    except HTTPException:
        #  Le défi présenté est consommé même quand la réponse est refusée.
        session.commit()
        raise
    session.commit()
    exiger_compte_ouvert(user)
    maintenant = horloge.maintenant()
    purger_echus(session, maintenant)
    code = secrets.token_urlsafe(32)
    session.add(
        CodeConnexionApp(
            empreinte=empreinte(code),
            utilisateur_id=user.id,
            condense_app=condense_app,
            empreinte_compte=empreinte_du_compte(user.hashed_password, user.generation_sessions),
            session_id=nouvelle_session(),
            expire_le=maintenant + DUREE,
        )
    )
    session.commit()
    return code


def _refuser(session: Session, detail: str, cible_id: int | None = None) -> HTTPException:
    """Le refus unique de l'échange : la consommation validée, le motif au journal seul."""
    session.commit()
    journaliser_securite("connexion_refusee", cible_id=cible_id, detail=f"code d'app {detail}")
    return HTTPException(401, EXPIREE)


def _refuser_un_code_deja_servi(session: Session, ligne: CodeConnexionApp) -> HTTPException:
    """Un second passage : la session ouverte par le premier se ferme."""
    cible = ligne.utilisateur_id
    fermes = fermer_session_designee(session, cible, ligne.session_id)
    session.commit()
    journaliser_securite("code_app_rejoue", cible_id=cible, detail=f"jetons_fermes={fermes}")
    return HTTPException(401, EXPIREE)


def echanger(session: Session, code: str, verificateur: str, response: Response) -> Utilisateur:
    """Ouvre la session de l'app contre le code et le secret dont il porte le condensé.

    La consommation et l'ouverture partagent une transaction : de deux échanges simultanés,
    le second attend la fin du premier, trouve le code servi, et c'est un rejeu.
    """
    maintenant = horloge.maintenant()
    pris = session.exec(
        update(CodeConnexionApp)
        .where(
            CodeConnexionApp.empreinte == empreinte(code),
            CodeConnexionApp.servi_le.is_(None),
        )
        .values(servi_le=maintenant)
    ).rowcount
    ligne = session.exec(
        select(CodeConnexionApp).where(CodeConnexionApp.empreinte == empreinte(code))
    ).first()
    if ligne is None:
        raise _refuser(session, "inconnu")
    if not pris:
        raise _refuser_un_code_deja_servi(session, ligne)
    cible, session_id = ligne.utilisateur_id, ligne.session_id
    if ligne.expire_le < maintenant:
        raise _refuser(session, "échu", cible)
    if not hmac.compare_digest(pkce.condense(verificateur), ligne.condense_app):
        raise _refuser(session, "sans son vérificateur", cible)
    user = session.get(Utilisateur, cible)
    if user is None or not hmac.compare_digest(
        empreinte_du_compte(user.hashed_password, user.generation_sessions), ligne.empreinte_compte
    ):
        raise _refuser(session, "d'un compte changé depuis", cible)
    try:
        exiger_compte_ouvert(user)
    except HTTPException:
        session.commit()
        raise
    #  `ouvrir_session` committe : la consommation du code part avec les jetons.
    ouvrir_session(session, user, response, maintenant, session_id, origine=APP)
    return user
