"""Les réglages de la relève des réponses par courriel, lus dans `ConfigSite`.

Sorti de `courriel_boite` (#4236), qui arrivait à la limite de modularité : la relève
applique des réglages, ce module dit lesquels, et depuis quelle date elle lit la boîte.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlmodel import Session

from app.utils import horloge
from app.utils.config_site import ecrire_cle, lire_cles
from app.utils.services import SERVICE_REPONSES_COURRIEL, cle_actif

logger = logging.getLogger(__name__)

#: Les clés lues dans `ConfigSite`. L'activation d'abord : sans elle, rien.
_CLES = {
    cle_actif(SERVICE_REPONSES_COURRIEL),
    "imap_server",
    "imap_port",
    "imap_username",
    "imap_password",
    "imap_dossier",
    "imap_plancher",
}


def config_imap(session: Session) -> dict:
    return lire_cles(session, _CLES)


def plancher_de_releve(session: Session, cfg: dict) -> datetime:
    """La date avant laquelle un message relevé est ignoré.

    🔴 Son défaut était une date écrite dans le code, le 02/09/2026 — celle de la
    mise en service de 5Hostachy (#2060). Pour toute autre copropriété, la première
    relève aurait rejoué des mois d'archives dans ses affaires. Absente, la relève
    commence **aujourd'hui**, et la date est posée en base : l'écran la montre, et
    elle ne bouge plus d'une relève à l'autre. (La migration 0297 a posé l'ancienne
    date chez les installations qui relevaient déjà.)

    La clé porte un JOUR, celui que l'écran montre : la borne est son minuit de Paris, en
    UTC naïf comme `date_d_envoi`. Lue telle quelle, elle tombait une heure trop tard (deux
    l'été) : allumée juste après minuit, la relève ignorait ce qui arrivait.
    """
    valeur_lue = cfg.get("imap_plancher") or ""
    if valeur_lue:
        try:
            return horloge.debut_du_jour_utc(datetime.fromisoformat(valeur_lue).date())
        except ValueError:
            logger.warning("imap_plancher illisible (%s) — reposé à aujourd'hui", valeur_lue)
    jour = horloge.aujourd_hui()
    ecrire_cle(session, "imap_plancher", jour.isoformat())
    session.commit()
    return horloge.debut_du_jour_utc(jour)
