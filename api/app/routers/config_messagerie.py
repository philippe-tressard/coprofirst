"""Éprouver la messagerie depuis l'administration : l'envoi (SMTP) et la relève (IMAP).

Venus de `config.py` (#3500), qui passait 500 lignes quand l'essai SMTP a sorti ses
lectures de la boucle d'événements. Même préfixe `/config` : `main.py` additionne les
routeurs, les URL publiques ne changent pas.
"""

from html import escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import EmailStr
from sqlmodel import Session

from app.auth.deps import require_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_communs import CorpsRecu
from app.utils import demo
from app.utils.config_site import config_site
from app.utils.liens import nom_site
from app.utils.services import SERVICE_REPONSES_COURRIEL, service_actif

router = APIRouter(prefix="/config", tags=["config"])


class SmtpTestPayload(CorpsRecu):
    email: EmailStr


def _reglages_de_l_essai(session: Session) -> tuple[dict, str]:
    """La configuration SMTP et le nom du site — ou le refus d'un envoi désactivé."""
    from app.utils.email import _get_smtp_config, envoi_actif

    #  La règle de l'ENVOI, pas une recopie (#1718) : elle disait « actif » quand
    #  la base désactivait l'envoi et que l'environnement l'activait.
    if not envoi_actif(session):
        raise HTTPException(400, "L'envoi d'e-mails est désactivé. Activez-le avant de tester.")
    #  Le nom de CETTE résidence, lu dans sa configuration (#1725) : il était
    #  écrit « 5Hostachy » trois fois dans ce message.
    return _get_smtp_config(session), nom_site(config_site(session).get("site_nom"))


@router.post("/smtp-test")
async def smtp_test(
    payload: SmtpTestPayload,
    user: Utilisateur = Depends(require_admin),
    session: Session = Depends(get_session),
):
    """Envoie un e-mail de test à l'adresse fournie en utilisant la config SMTP actuelle (admin uniquement)."""
    from app.utils.email import connexion_smtp
    from app.utils.smtp import adresses_a_tester

    #  Les réglages se lisent dans le pool de fils, jamais sur la boucle (#3500).
    smtp_cfg, nom = await run_in_threadpool(_reglages_de_l_essai, session)

    #  UN envoi PAR ADRESSE d'expédition configurée (#756). Le test n'en exerçait
    #  qu'une, alors que deux servent désormais selon l'intention du message : un
    #  serveur qui refuse la seconde — cas courant quand elle est un ALIAS et non
    #  un compte — passait le test et échouait sur un vrai ticket.
    adresses = adresses_a_tester(smtp_cfg)
    site = escape(nom)
    envoyees: list[str] = []
    try:
        from fastapi_mail import FastMail, MessageSchema

        for adresse in adresses:
            cfg = connexion_smtp(smtp_cfg, expediteur=adresse)
            fm = FastMail(cfg)
            msg = MessageSchema(
                subject=f"[{nom}] Test de configuration SMTP — depuis {adresse}",
                recipients=[payload.email],
                body=(
                    "<p>Bonjour,</p>"
                    "<p>Ceci est un e-mail de test envoyé depuis l'interface "
                    f"d'administration de <strong>{site}</strong>.</p>"
                    f"<p>Il part de <strong>{adresse}</strong>. Si vous recevez un message "
                    "pour chacune des adresses configurées, l'envoi fonctionne pour les "
                    "deux ✅</p>"
                    f"<p style='color:#64748b;font-size:.85em'>— {site}</p>"
                ),
                subtype="html",
            )
            await fm.send_message(msg)
            envoyees.append(adresse)
    except Exception as e:  # noqa: BLE001 — toute panne SMTP se dit, avec ce qui est déjà parti
        #  Dire ce qui est DÉJÀ parti : sans cela, un échec sur la seconde adresse
        #  se lirait comme un échec total, et on chercherait la panne du côté du
        #  serveur alors que seule l'adresse ajoutée est en cause.
        deja = f" ({len(envoyees)} déjà envoyé depuis {', '.join(envoyees)})" if envoyees else ""
        raise HTTPException(500, f"Échec de l'envoi depuis {adresses[len(envoyees)]}{deja} : {e}")
    return {
        "ok": True,
        "message": (
            f"{len(envoyees)} e-mail(s) de test envoyé(s) à {payload.email}, "
            f"depuis {', '.join(envoyees)}"
        ),
    }


@router.post("/imap-test")
def imap_test(
    user: Utilisateur = Depends(require_admin),
    session: Session = Depends(get_session),
):
    """Ouvre la boîte des réponses et rend ce qu'elle contient (admin uniquement).

    🔴 Ce test existe parce qu'un réglage qu'on ne peut pas éprouver est un
    réglage qu'on croit bon. Il ne se contente pas de se connecter : il compte les
    messages **non lus**, c'est-à-dire exactement ce que la relève traitera.

    ⚠️ Il ne TRAITE rien et ne marque rien comme lu — le lancer dix fois ne change
    rien à l'état de la boîte. C'est ce qui le rend utilisable pour tâtonner sur
    les paramètres OVH sans conséquence.
    """
    import imaplib

    from app.utils.courriel_reglages import config_imap

    cfg = config_imap(session)
    manquants = [c for c in ("imap_server", "imap_username", "imap_password") if not cfg.get(c)]
    if manquants:
        raise HTTPException(400, f"Paramètre(s) manquant(s) : {', '.join(manquants)}")

    dossier = cfg.get("imap_dossier") or "INBOX"
    demo.exiger_hors_demo("Boîte de réception")  # doublé par la garde du lot D1 (#1902)
    try:
        boite = imaplib.IMAP4_SSL(cfg["imap_server"], int(cfg.get("imap_port") or 993))
    except Exception as e:  # noqa: BLE001 — réseau, TLS, DNS : tout échec de connexion vaut 502
        raise HTTPException(502, f"Connexion au serveur impossible : {e}")
    try:
        try:
            boite.login(cfg["imap_username"], cfg["imap_password"])
        except Exception as e:  # noqa: BLE001 — tout refus du serveur IMAP vaut 401
            raise HTTPException(401, f"Identifiants refusés par le serveur : {e}")
        statut, _ = boite.select(dossier, readonly=True)
        if statut != "OK":
            raise HTTPException(404, f"Répertoire « {dossier} » introuvable sur ce compte.")
        _st, donnees = boite.search(None, "UNSEEN")
        non_lus = len(donnees[0].split()) if donnees and donnees[0] else 0
    finally:
        try:
            boite.logout()
        except Exception:  # noqa: BLE001 — une déconnexion ratée ne change pas la réponse
            pass

    actif = service_actif(cfg, SERVICE_REPONSES_COURRIEL)
    return {
        "ok": True,
        "non_lus": non_lus,
        "dossier": dossier,
        "actif": actif,
        "message": (
            f"Connexion réussie — {non_lus} message(s) non lu(s) dans « {dossier} ». "
            + (
                "La relève est active."
                if actif
                else "⚠️ La relève est INACTIVE : cochez « Relever les réponses » et enregistrez."
            )
        ),
    }
