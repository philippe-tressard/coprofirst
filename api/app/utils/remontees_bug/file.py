"""QUAND un bug remonte : la file posée avec l'affaire, puis la tâche qui l'envoie.

## Les règles

1. **La ligne naît dans la transaction de l'affaire** (`mettre_en_file`, appelée par la
   création d'une affaire Bug) : l'affaire et sa remontée existent ensemble, ou aucune.
   Un envoi direct perdrait le signalement si GitHub ou le nœud tombe, et l'affaire ne
   doit jamais échouer à cause de GitHub.
2. **Rien ne sort sans accord** : le service `remontee_bugs` est coupé par défaut, relu à
   la mise en file ET à l'envoi. Coupé entre-temps, la ligne attend, sans rien consommer.
3. **La référence seule détient la clé de l'App** : une réplique envoie par le relais de
   la plateforme (`transport`, #3734), si son bail accorde le service ; sans bail, ou en
   essai, elle ne met rien en file.
4. **Un échec repousse l'essai** (`DELAIS`), et après `ESSAIS_MAX` la ligne est abandonnée
   et le dit au journal ; le gestionnaire du site a reçu le bug par sa cloche dans tous les
   cas. Une App non configurée ne consomme pas d'essai : c'est une attente, pas un échec.
5. **L'affaire est relue à l'envoi** : la ligne ne porte rien de personnel, et une affaire
   supprimée emporte sa remontée (`oublier`, appelée par `delete_ticket`).
6. **Le même passage relaie le dialogue** (`dialogue.relayer`, #3732) : un ticket ouvert
   prévient l'auteur dans son dossier, puis les messages vont et viennent.

⚠️ Un envoi accepté par GitHub dont la réponse se perd laisse la ligne en attente : le
ticket s'ouvrira deux fois. Le corps porte la référence de l'affaire, et le tri repère le
doublon — un ticket de trop vaut mieux qu'un bug perdu.

🔒 `tests/test_remontees_bug.py`.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Callable, Optional

from sqlmodel import Session, col, delete, select

from app.config import get_settings
from app.models.core import Ticket, Utilisateur
from app.models.remontees import RemonteeBug, RemonteeMessage
from app.utils import horloge, installation
from app.utils.remontees_bug import captures, dialogue, github, transport
from app.utils.remontees_bug.contrat import (
    DESCRIPTION_MAX,
    Signalement,
    corps_du_ticket,
    plafonner,
    titre_du_ticket,
)

logger = logging.getLogger("hostachy.remontees_bug")

#: L'identifiant de la tâche permanente (`TACHES_PERMANENTES`).
ID_TACHE = "remontees_bug"

EN_ATTENTE = "en_attente"
ENVOYE = "envoye"
ABANDONNE = "abandonne"
#: Les états d'une ligne — `test_colonnes_etat_fermees.VALEURS_ADMISES`.
STATUTS = (EN_ATTENTE, ENVOYE, ABANDONNE)

#: L'attente avant l'essai suivant, selon le nombre d'échecs déjà subis.
DELAIS = (
    timedelta(minutes=10),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=6),
    timedelta(hours=24),
)
#: Au-delà, la ligne est abandonnée : un peu plus de quatre jours d'essais.
ESSAIS_MAX = 8


def service_ouvert(session: Session) -> bool:
    """Le service est-il activé ici — et, sur une réplique, accordé dans son bail ?

    La référence ouvre ses tickets elle-même ; une réplique passe par son relais (#3734),
    et `service_actif` la coupe tant que le bail ne l'accorde pas. Une installation
    d'essai n'a pas de chemin (`transport.disponible`) : rien n'y entre en file.
    """
    from app.utils.config_site import config_site
    from app.utils.services import SERVICE_REMONTEE_BUGS, cle_actif, service_actif

    if not installation.est_reference() and not transport.disponible():
        return False
    cfg = config_site(session, cle_actif(SERVICE_REMONTEE_BUGS))
    return service_actif(cfg, SERVICE_REMONTEE_BUGS)


def mettre_en_file(session: Session, ticket: Ticket) -> Optional[RemonteeBug]:
    """Pose la remontée d'une affaire Bug, SANS valider : la création de l'affaire valide.

    L'appareil n'est pas relevé : le seul en-tête qui le dit, `User-Agent`, n'est posé
    que par un navigateur, et aucune route ne le lit (`test_client_hors_navigateur`).
    """
    if ticket.id is None or not service_ouvert(session):
        return None
    ligne = RemonteeBug(ticket_id=ticket.id)
    session.add(ligne)
    return ligne


def oublier(session: Session, ticket_id: int) -> None:
    """La remontée part avec son affaire, et la trace de son dialogue — SANS valider."""
    ids = select(RemonteeBug.id).where(col(RemonteeBug.ticket_id) == ticket_id)
    session.exec(delete(RemonteeMessage).where(col(RemonteeMessage.remontee_id).in_(ids)))
    session.exec(delete(RemonteeBug).where(col(RemonteeBug.ticket_id) == ticket_id))


def _nombre(json_liste: Optional[str]) -> int:
    try:
        valeur = json.loads(json_liste or "[]")
    except (TypeError, ValueError):
        return 0
    return len(valeur) if isinstance(valeur, list) else 0


def decrire_images(session: Session, ticket: Ticket, ligne: RemonteeBug) -> tuple[str, str]:
    """Les images du dossier décrites, une seule fois par remontée (`captures`) — SANS
    valider : la ligne est commitée avec son envoi, réussi ou non. Seul un résultat
    définitif se garde (`captures.DEFINITIFS`) : un échec passager ou un usage pas encore
    réglé se retente au prochain essai."""
    garde = captures.decoder(ligne.pieces_decrites)
    if garde is None:
        garde = captures.decrire(
            session, captures.images_de(ticket.photos_urls, ticket.fichiers_urls)
        )
        if garde[0] in captures.DEFINITIFS:
            ligne.pieces_decrites = captures.encoder(*garde)
    return garde


def composer(session: Session, ticket: Ticket, ligne: RemonteeBug) -> Signalement:
    """Le signalement d'une affaire, relue à l'instant — rien de personnel n'y entre."""
    from app import contexte
    from app.utils.annonce_hall import texte_brut
    from app.utils.config_site import config_site
    from app.utils.langue import LANGUE_PAR_DEFAUT
    from app.utils.recuperer import ou_rien
    from app.utils.liens import adresse_du_site, lien_ticket, nom_site
    from app.utils.roles_libelles import libelle_role

    reglages = get_settings()
    auteur = ou_rien(session, Utilisateur, ticket.auteur_id)
    copro = contexte.courante()
    etat_images, images_decrites = decrire_images(session, ticket, ligne)
    if etat_images == captures.AUCUNE:
        etat_images = ""
    return Signalement(
        reference=f"remontee:{reglages.instance_id or 'installation'}:{copro.identifiant}:{ticket.id}",
        numero_affaire=ticket.numero,
        lien=adresse_du_site() + lien_ticket(ticket.id),
        titre=plafonner(ticket.titre or "", 500),
        description=plafonner(texte_brut(ticket.description or ""), DESCRIPTION_MAX),
        residence=nom_site(config_site(session).get("site_nom")),
        #  Une réplique passe par le relais de la référence (#3734, `transport`).
        installation="référence" if installation.est_reference() else "réplique",
        version=installation.version_logicielle(),
        commit=(reglages.git_hash or "inconnu")[:12],
        role_auteur=libelle_role(auteur.role, LANGUE_PAR_DEFAUT) if auteur else "inconnu",
        cree_le=ticket.cree_le.strftime("%Y-%m-%d %H:%M") if ticket.cree_le else "inconnu",
        pieces_jointes=_nombre(ticket.photos_urls) + _nombre(ticket.fichiers_urls),
        etat_images=etat_images,
        images_decrites=images_decrites,
    )


def _echec(ligne: RemonteeBug, motif: str, maintenant: datetime) -> None:
    ligne.tentatives += 1
    ligne.motif = motif[:200]
    if ligne.tentatives >= ESSAIS_MAX:
        ligne.statut = ABANDONNE
        logger.warning("Remontée du bug du dossier %s abandonnée : %s", ligne.ticket_id, motif)
        return
    ligne.prochain_essai_le = maintenant + DELAIS[min(ligne.tentatives, len(DELAIS)) - 1]


def envoyer_en_attente(
    session: Optional[Session] = None,
    maintenant: Optional[datetime] = None,
    ouvrir: Optional[Callable[[str, str], int]] = None,
    relais: Optional[dict] = None,
) -> int:
    """La tâche permanente : envoie les remontées échues. Rend le nombre de tickets ouverts.

    ⚠️ Ne lève jamais : sous le planificateur, une exception tuerait la tâche pour de bon.
    Sans `ouvrir` (les tests en passent un), le ticket s'ouvre par `transport.ouvrir`, qui
    reçoit le signalement : une réplique qui réessaie retrouve son ticket (#3734).
    """
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    maintenant = maintenant or horloge.maintenant()
    ouverts = 0
    try:
        if not service_ouvert(session) or not transport.disponible():
            #  Un battement à chaque passage : une tâche muette ne se distingue pas d'une morte.
            logger.info("Remontées de bugs : service coupé ou App non configurée, rien n'est parti")
            return 0
        lignes = session.exec(
            select(RemonteeBug).where(
                RemonteeBug.statut == EN_ATTENTE,
                col(RemonteeBug.prochain_essai_le) <= maintenant,
            )
        ).all()
        for ligne in lignes:
            ticket = session.get(Ticket, ligne.ticket_id)
            if ticket is None:
                session.delete(ligne)
                continue
            sig = composer(session, ticket, ligne)
            try:
                ligne.numero_ticket = (
                    ouvrir(titre_du_ticket(sig), corps_du_ticket(sig))
                    if ouvrir
                    else transport.ouvrir(sig)
                )
            except github.RemonteeImpossible as exc:
                _echec(ligne, str(exc), maintenant)
            else:
                ligne.statut, ligne.envoye_le, ligne.motif = ENVOYE, maintenant, None
                ouverts += 1
                dialogue.prendre_en_charge(session, ligne, maintenant)
            session.add(ligne)
            #  Ligne par ligne : un ticket ouvert ne se rouvre pas si la suivante échoue.
            session.commit()
        logger.info("Remontées de bugs : %d ticket(s) ouvert(s)", ouverts)
        try:
            ecrits, relayees = dialogue.relayer(session, maintenant, **(relais or {}))
        except github.RemonteeImpossible as exc:
            session.rollback()
            logger.warning("Remontées de bugs : dialogue non relayé (%s)", exc)
        else:
            logger.info(
                "Remontées de bugs : %d message(s) au dossier, %d réponse(s) au ticket",
                ecrits,
                relayees,
            )
    except Exception as exc:  # noqa: BLE001 — la tâche planifiée ne meurt pas  # pragma: no cover
        session.rollback()
        logger.warning("Remontées de bugs non faites : %s", type(exc).__name__)
    finally:
        if propre:
            session.close()
    return ouverts


def enregistrer(planificateur) -> None:
    """La tâche permanente, toutes les dix minutes, jouée pour chaque copropriété."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(envoyer_en_attente, ID_TACHE),
        "interval",
        minutes=10,
        id="remontees_bug",  # littéral : `test_taches_planifiees_declarees` lit les add_job
    )


__all__ = [
    "ABANDONNE",
    "DELAIS",
    "ENVOYE",
    "EN_ATTENTE",
    "ESSAIS_MAX",
    "ID_TACHE",
    "STATUTS",
    "composer",
    "enregistrer",
    "envoyer_en_attente",
    "mettre_en_file",
    "oublier",
    "service_ouvert",
]
