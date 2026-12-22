"""Le RELAIS des signalements — `POST /plateforme/signalements` (#3734).

Spécification : `specs/architecture/remontee-bugs.md` §7. Une route PUBLIQUE de la
référence, sous le nom dédié du registre, sur le modèle du relais des notifications
(`registre/relais.py`) : une réplique dont le bail accorde `remontee_bugs` y demande
un geste sur le dépôt privé des signalements, dont seule la référence détient la clé
de l'App. Ses gardes, dans l'ordre — toutes APPELÉES dans `registre/gardes` :

1. **Servie seulement ici** : `routeur.servi_ici` — ailleurs, 404.
2. **Taille et débit** : `gardes.lire_contrat` (`TAILLE_MAX`, contrat, version),
   `LIMITE_RELAIS_SIGNALEMENTS` par adresse, `PLAFOND_PAR_MINUTE` par installation.
3. **Le bail se croit**, l'installation est active, `remontee_bugs` y est accordé.
4. **Signée** par la clé dont le bail porte l'empreinte, sur les octets REÇUS.
5. **Fraîche et unique** : `emis_le` à moins de `FENETRE`, un nonce jamais vu.

Puis le **cloisonnement**, que porte la table `signalement_relaye` : une installation ne
relève, ne commente ni ne ferme que les tickets QU'ELLE a ouverts — un autre numéro
répond comme un ticket disparu (410), sans dire s'il existe. La relève ne rend que les
messages de l'éditeur au format fermé (`remontees_bug.contrat.lire_entrant`, auteur de
confiance) : ni l'analyse du robot, ni les notes de l'éditeur ne quittent le dépôt.

L'App GitHub écrit pour la réplique, et un message d'elle est de confiance : la
référence COMPOSE donc chaque texte qu'elle poste, à partir de valeurs typées
(`remontees_bug.contrat.corps_du_ticket`, `remontees_bug.sortants.ecrire_sortant`), et
le ticket dit quelle installation l'a ouvert — jamais un texte reçu tel quel. L'ouverture
est idempotente par la clé du dossier, propre à chaque installation : une file qui
réessaie retrouve son ticket. Les lignes s'oublient avec les tickets du dépôt
(`conservation.oublier_signalements`).

Le journal porte l'identifiant de l'installation, le geste et le numéro — jamais le
texte du signalement. 🔒 `tests/test_relais_signalements.py`.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from app.registre.base import get_session_plateforme
from app.registre.contrat import (
    DemandeSignalement,
    EnvoiSignalement,
    MessageRelaye,
    ReponseSignalement,
)
from app.registre.gardes import (
    bail_admis,
    exiger_signature,
    frais_et_unique,
    lire_contrat,
    registre_indisponible,
    sous_le_plafond,
)
from app.registre.modeles import SignalementRelaye
from app.registre.routeur import servi_ici
from app.utils import horloge
from app.utils.lecture import lire_objet
from app.utils.limiter import LIMITE_RELAIS_SIGNALEMENTS, limiter
from app.utils.remontees_bug import contrat, dialogue, github, sortants
from app.utils.remontees_bug.contrat import corps_du_ticket, titre_du_ticket
from app.utils.services import SERVICE_REMONTEE_BUGS

logger = logging.getLogger("hostachy.registre")

router = APIRouter(prefix="/plateforme", tags=["plateforme"])

#: Un signalement porte le texte d'un dossier : jusqu'à `contrat.DESCRIPTION_MAX`
#: caractères, et la description de ses images, en UTF-8.
TAILLE_MAX = 64 * 1024
#: L'âge maximal d'un envoi, et la durée pendant laquelle son nonce reste connu.
FENETRE = timedelta(minutes=5)
#: Une réplique relève toutes les dix minutes et ouvre quelques tickets par jour.
PLAFOND_PAR_MINUTE = 30
#: La relève ne remonte pas plus loin que la fenêtre que relit le dialogue.
RELEVE_MAX = dialogue.FENETRE + timedelta(days=1)
#: La clé d'un dossier, telle que `remontees_bug.file.composer` l'écrit.
#: Ni espace, ni chevron : elle s'écrit dans un commentaire HTML du ticket.
_REFERENCE = re.compile(r"^remontee:[^\s:<>]{1,80}:[^\s:<>]{1,80}:\d{1,12}$")


def _a_elle(session: Session, identifiant: str, numero: int) -> int:
    """Le numéro, s'il désigne un ticket ouvert par CETTE installation — sinon 410."""
    ligne = session.get(SignalementRelaye, numero) if numero else None
    if ligne is None or ligne.identifiant != identifiant:
        raise HTTPException(410, "Ticket absent.")
    return numero


def _ouvrir(session: Session, identifiant: str, envoi: EnvoiSignalement) -> ReponseSignalement:
    sig = envoi.signalement
    if sig is None or not _REFERENCE.match(sig.reference):
        raise HTTPException(422, "Signalement incomplet : clé du dossier, titre et texte.")
    connu = session.exec(
        select(SignalementRelaye).where(
            SignalementRelaye.identifiant == identifiant,
            SignalementRelaye.reference == sig.reference,
        )
    ).first()
    if connu is not None:
        return ReponseSignalement(numero=connu.numero)
    #  Qui l'a ouvert, la référence l'écrit : la réplique ne se fait pas passer pour elle.
    sig = sig.model_copy(update={"installation": f"réplique {identifiant}"})
    numero = github.ouvrir_ticket(titre_du_ticket(sig), corps_du_ticket(sig))
    session.add(SignalementRelaye(numero=numero, identifiant=identifiant, reference=sig.reference))
    session.commit()
    return ReponseSignalement(numero=numero)


def _relever(
    session: Session, identifiant: str, envoi: EnvoiSignalement, maintenant: datetime
) -> ReponseSignalement:
    if envoi.depuis is None:
        raise HTTPException(422, "Relève sans instant de départ.")
    siens = set(
        session.exec(
            select(SignalementRelaye.numero).where(SignalementRelaye.identifiant == identifiant)
        ).all()
    )
    if not siens:
        return ReponseSignalement()
    depuis = max(envoi.depuis, maintenant - RELEVE_MAX)
    messages = [
        lire_objet(MessageRelaye, c)
        for c in github.commentaires_depuis(depuis)
        if c.numero in siens
        and contrat.de_confiance(c.association, c.auteur)
        and contrat.lire_entrant(c.corps) is not None
    ]
    return ReponseSignalement(messages=messages)


def _geste(
    session: Session, identifiant: str, envoi: EnvoiSignalement, maintenant: datetime
) -> ReponseSignalement:
    """Le geste demandé, sur les seuls tickets de l'installation — GitHub hors de la boucle."""
    if not github.configuree():
        raise HTTPException(503, "Le dépôt des signalements n'est pas configuré.")
    try:
        if envoi.geste == "ouvrir":
            return _ouvrir(session, identifiant, envoi)
        if envoi.geste == "relever":
            return _relever(session, identifiant, envoi, maintenant)
        numero = _a_elle(session, identifiant, envoi.numero)
        if envoi.geste == "commenter":
            if envoi.sortant is None:
                raise HTTPException(422, "Commentaire vide.")
            corps = sortants.ecrire_sortant(envoi.sortant)
            return ReponseSignalement(commentaire_id=github.commenter(numero, corps))
        github.clore(numero)
        return ReponseSignalement()
    except github.TicketDisparu:
        raise HTTPException(410, "Ticket disparu du dépôt.") from None
    except github.RemonteeImpossible as exc:
        logger.warning(
            "relais signalements : %s, %s, GitHub muet (%s)", identifiant, envoi.geste, exc
        )
        raise HTTPException(502, "Le dépôt des signalements n'a pas répondu.") from None
    except SQLAlchemyError as exc:
        raise registre_indisponible(session, exc, "geste de signalement non rangé") from None


@router.post("/signalements", response_model=ReponseSignalement, dependencies=[Depends(servi_ici)])
@limiter.limit(LIMITE_RELAIS_SIGNALEMENTS)
async def relayer(request: Request, session: Session = Depends(get_session_plateforme)):
    """Un geste sur le dépôt des signalements, pour une réplique au bail cru."""
    corps = await request.body()
    demande = lire_contrat(corps, DemandeSignalement, taille_max=TAILLE_MAX)
    maintenant = horloge.maintenant()
    if SERVICE_REMONTEE_BUGS not in bail_admis(demande, maintenant):
        raise HTTPException(403, "Le bail n'accorde pas la remontée des bugs à l'éditeur.")
    exiger_signature(demande.cle_publique, corps, request)
    sous_le_plafond(SERVICE_REMONTEE_BUGS, demande.identifiant, maintenant, PLAFOND_PAR_MINUTE)
    frais_et_unique(
        SERVICE_REMONTEE_BUGS, demande.envoi.emis_le, demande.envoi.nonce, maintenant, FENETRE
    )
    reponse = await run_in_threadpool(
        _geste, session, demande.identifiant, demande.envoi, maintenant
    )
    logger.info(
        "relais signalements : %s, %s, ticket %s",
        demande.identifiant,
        demande.envoi.geste,
        reponse.numero or demande.envoi.numero or "-",
    )
    return reponse


__all__ = ["FENETRE", "PLAFOND_PAR_MINUTE", "TAILLE_MAX", "relayer"]
