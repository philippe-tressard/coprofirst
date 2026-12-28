"""Les droits RGPD d'un compte sur SA télémétrie — accès, effacement, opposition.

## Pourquoi ce module (#835, 08/09/2026)

Extrait d'`auth.py` quand le garde-fou de modularité a refusé de le laisser
grossir (601 → 621 lignes). Le refus disait vrai : ces trois routes ne parlent
pas d'authentification. Elles répondent aux articles 15, 17, 20 et 21 du RGPD sur
une donnée que le site collecte — c'est un sujet à part entière, et il vivait au
milieu de la connexion, du rafraîchissement de jeton et de la vérification
d'adresse.

⚠️ Le préfixe reste `/auth` : ces routes sont publiées sous `/auth/me/telemetrie`
depuis toujours, et un client les appelle. Déplacer le code ne déplace pas
l'adresse — c'est le seul point sur lequel une extraction peut casser en silence.
"""

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select

from app.auth.deps import get_current_user
from app.database import get_session
from app.models.core import PresenceMensuelle, TelemetryEvent, Utilisateur
from app.models.telemetrie import DerniereVisite
from app.schemas_communs import CorpsRecu
from app.utils import telemetrie_compte
from app.utils.limiter import LIMITE_DONNEES_PERSONNELLES, LIMITE_PREFERENCE, limiter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me/telemetrie")
@limiter.limit(LIMITE_DONNEES_PERSONNELLES)
def export_telemetrie(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Exporter ses données de télémétrie (RGPD art. 15 + 20 — droit d'accès et portabilité)."""
    events = session.exec(
        select(TelemetryEvent)
        .where(TelemetryEvent.user_id == user.id)
        .order_by(TelemetryEvent.cree_le.desc())  # type: ignore
    ).all()
    #  Et les mois où le compte est venu (0254) : le seul fait gardé au-delà des
    #  30 jours d'évènements, exporté avec eux — on rend TOUT ce qu'on tient.
    presences = session.exec(
        select(PresenceMensuelle.mois)
        .where(PresenceMensuelle.user_id == user.id)
        .order_by(PresenceMensuelle.mois.desc())  # type: ignore
    ).all()
    #  Et le jour de la dernière visite (#1629), gardé 12 mois.
    visite = session.get(DerniereVisite, user.id)
    return {
        "evenements": [
            {
                "page": ev.page,
                "action": ev.action,
                "detail": ev.detail,
                "canal": ev.canal,  # site, app Apple… (14/11/2026)
                "appareil": ev.appareil,  # téléphone, tablette… ; None = non précisé (#2774)
                "date": ev.cree_le.isoformat() if ev.cree_le else None,
            }
            for ev in events
        ],
        "mois_de_presence": list(presences),
        "jour_de_derniere_visite": visite.jour if visite else None,
        #  L'accord et sa date (#4226) ; une date absente : pas encore répondu.
        "accord": not user.opt_out_telemetrie,
        "repondu_le": (
            user.telemetrie_repondu_le.isoformat() if user.telemetrie_repondu_le else None
        ),
    }


@router.delete("/me/telemetrie", status_code=204)
@limiter.limit(LIMITE_DONNEES_PERSONNELLES)
def effacer_telemetrie(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Effacer ses données de télémétrie (RGPD art. 17 — droit à l'effacement).

    Évènements, présence mensuelle (0254) et jour de la dernière visite (#1629) :
    « l'effacement porte sur le tout », écrit une fois dans `utils/telemetrie_compte`.
    """
    telemetrie_compte.effacer_telemetrie(session, user.id)
    session.commit()


class OptOutTelemetrieBody(CorpsRecu):
    opt_out_telemetrie: bool
    #: La réponse a été donnée au texte « sans mon nom » (#4287) ; une app publiée ne l'envoie pas.
    anonyme: bool = False


@router.patch("/me/opt-out-telemetrie", status_code=204)
@limiter.limit(LIMITE_PREFERENCE)
def toggle_opt_out_telemetrie(
    request: Request,
    body: OptOutTelemetrieBody,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Donner ou refuser son accord à la mesure rattachée au compte (RGPD art. 6-1-a et 7-3).

    La réponse à la question de la connexion et la case du profil : un seul geste. Un refus
    efface ce qui était rattaché au compte (#4226).
    """
    telemetrie_compte.enregistrer_reponse(
        session, user, accepte=not body.opt_out_telemetrie, anonyme=body.anonyme
    )
    session.commit()


@router.post("/question-mesure/fermer", status_code=204)
@limiter.limit(LIMITE_PREFERENCE)
def fermer_question_mesure(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Fermer la question sans y répondre (#4255) : elle ne revient plus, rien n'est accepté.

    Les pages vues restent comptées sans le compte ; le choix reste ouvert au profil.
    """
    telemetrie_compte.fermer_la_question(session, user)
    session.commit()


@router.post("/question-mesure/plus-tard", status_code=204)
@limiter.limit(LIMITE_PREFERENCE)
def reporter_question_mesure(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """« Plus tard » (#4287) : la question revient à la connexion suivante, rien ne change."""
    telemetrie_compte.reporter_la_question(session, user)
    session.commit()
