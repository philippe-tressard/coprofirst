"""Les téléphones de la personne connectée — enregistrer, retirer, lire l'alerte (#2493, #4053).

Spécification : `specs/architecture/notifications-push.md` §6.2. Appelé par les
applications iOS et Android (#2789) : à la connexion (`POST`), à la déconnexion (`DELETE`).
La PWA n'enregistre pas d'appareil — aucun client TypeScript ; le client Swift se
génère du contrat publié (#2456).

Les règles — changement de main, retraits, purge — vivent dans `utils/push/appareils` ;
celles du jeton de lecture, dans `auth/jetons_avertissement`. Aucune réponse ne répète le
jeton d'Apple ou de Google ; le jeton de lecture n'est rendu qu'à son émission.

`GET /appareils/avertissement` est la seule route que ce jeton ouvre : la bannière d'une
alerte ⚡ s'y lit application fermée.
"""

from fastapi import APIRouter, Depends, Request, Response
from sqlmodel import Session

from app.auth.appartenance import appareil_du_compte
from app.auth.deps import get_current_user, lecteur_du_compte
from app.auth.jetons_avertissement import emettre
from app.database import get_session
from app.models.appareils import Appareil
from app.models.core import Utilisateur
from app.routers.appareils_schemas import AppareilEnregistre, AvertissementLu, JetonLectureEmis
from app.utils import horloge
from app.utils.langue import langue_de_la_requete
from app.utils.limiter import LIMITE_PREFERENCE, limiter
from app.utils.pastilles_cloche import derniere_alerte, pastilles
from app.utils.push.appareils import enregistrer
from app.utils.recuperer import present_ou_404

router = APIRouter(prefix="/appareils", tags=["appareils"])

SANS_ALERTE = "Alerte introuvable"


@router.post("", status_code=204, response_class=Response)
@limiter.limit(LIMITE_PREFERENCE)
def enregistrer_appareil(
    request: Request,
    body: AppareilEnregistre,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Enregistre (ou rafraîchit) l'appareil de la personne connectée."""
    enregistrer(session, user.id, **body.model_dump())
    session.commit()
    return Response(status_code=204)


@router.delete("/{abonnement}", status_code=204, response_class=Response)
@limiter.limit(LIMITE_PREFERENCE)
def retirer_appareil(
    request: Request,
    abonnement: str,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Retire l'appareil de la personne — l'abonnement d'un autre compte rend 404."""
    appareil = present_ou_404(
        appareil_du_compte(session, Appareil, abonnement, user, cle="abonnement"),
        "Appareil introuvable",
    )
    session.delete(appareil)
    session.commit()
    return Response(status_code=204)


@router.post("/{abonnement}/jeton-lecture", response_model=JetonLectureEmis, status_code=201)
@limiter.limit(LIMITE_PREFERENCE)
def emettre_jeton_lecture(
    request: Request,
    abonnement: str,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
):
    """Émet le jeton par lequel CE téléphone lira la dernière alerte, application fermée.
    Il remplace le précédent, qui cesse aussitôt de servir."""
    appareil = present_ou_404(
        appareil_du_compte(session, Appareil, abonnement, user, cle="abonnement"),
        "Appareil introuvable",
    )
    jeton, brut = emettre(session, user, appareil, horloge.maintenant())
    session.commit()
    return JetonLectureEmis(jeton=brut, expire_le=jeton.expire_le)


@router.get("/avertissement", response_model=AvertissementLu)
def lire_avertissement(
    request: Request,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(lecteur_du_compte),
):
    """La dernière alerte ⚡ du compte, pour la bannière du téléphone. 404 s'il n'y en a pas
    de récente, ou si la personne ne lit plus l'actualité ou le dossier dont elle parle."""
    alerte = present_ou_404(derniere_alerte(session, user, horloge.maintenant()), SANS_ALERTE)
    lues = pastilles(session, user, [alerte], langue_de_la_requete(request))
    return AvertissementLu(
        notification_id=alerte.id,
        titre=alerte.titre,
        #  Absente : le dossier ne se lit plus, l'alerte se tait avec lui.
        etiquettes=present_ou_404(lues.get(alerte.id), SANS_ALERTE),
        extrait=alerte.corps,
        urgente=alerte.urgente,
        lien=alerte.lien,
    )
