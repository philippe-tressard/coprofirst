"""La tâche qui annonce l'état du site au dépôt privé des signalements (#3735, spec §5).

Chez la référence seule, qui détient la clé de l'App (`github.configuree`). Toutes les cinq
minutes, elle demande si le robot de livraison a besoin de l'annonce, et ne l'écrit qu'alors :
un correctif proposé attend, ou la version annoncée n'est plus celle qui tourne. Le ticket
n'est donc pas réécrit trois cents fois par jour pour personne.

Elle MODIFIE le corps d'un seul ticket : ni commentaire ni courriel, et aucun workflow du
dépôt privé ne réagit à cette modification. Le format et sa lecture : `etat_site.py`.
"""

from __future__ import annotations

import logging
from typing import Optional

from app import contrat
from app.utils import etat_base, horloge, installation
from app.utils.remontees_bug import correctif, etat_site, github

logger = logging.getLogger(__name__)

CADENCE_MINUTES = 5


def etat_courant() -> etat_site.EtatDuSite:
    """Les mêmes sources que `GET /config` (version, contrat) et `/health` (base)."""
    return etat_site.EtatDuSite(
        emis_le=horloge.maintenant(),
        version_logicielle=installation.version_logicielle(),
        version_contrat=contrat.VERSION_CONTRAT,
        base_repond=etat_base.etat() == etat_base.OK,
    )


def a_annoncer(etat: etat_site.EtatDuSite, tickets: list[dict], correctif_attend: bool) -> bool:
    """PURE. Quelqu'un attend cette annonce, ou la précédente nomme une autre version."""
    ancien = etat_site.dernier(tickets)
    return (
        correctif_attend
        or ancien is None
        or (ancien.version_logicielle, ancien.version_contrat)
        != (etat.version_logicielle, etat.version_contrat)
    )


def annoncer() -> bool:
    """Un passage. Rend vrai si l'annonce est partie ; ne lève jamais."""
    if not installation.est_reference() or not github.configuree():
        return False

    def composer(tickets: list[dict], correctif_attend: bool) -> Optional[str]:
        etat = etat_courant()
        return etat_site.ecrire(etat) if a_annoncer(etat, tickets, correctif_attend) else None

    try:
        ecrite = github.tenir_etat(
            etat_site.TITRE, etat_site.ETIQUETTE, correctif.PROPOSE, composer
        )
    except github.RemonteeImpossible as exc:
        logger.warning("État du site non annoncé : %s", exc)
        return False
    except Exception as exc:  # noqa: BLE001 — la tâche planifiée ne meurt pas
        logger.warning("État du site non annoncé : %s", type(exc).__name__)
        return False
    if ecrite:
        logger.info("État du site annoncé : version %s", installation.version_logicielle())
    return ecrite


def enregistrer(planificateur) -> None:
    """La tâche de la plateforme : une installation, une annonce."""
    planificateur.add_job(annoncer, "interval", minutes=CADENCE_MINUTES, id="annonce_etat_site")


__all__ = ["CADENCE_MINUTES", "a_annoncer", "annoncer", "enregistrer", "etat_courant"]
