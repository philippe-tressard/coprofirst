"""L'état du site, annoncé par le site lui-même au dépôt privé (#3735, spec §5).

Le robot de livraison tourne sur une machine de GitHub, à qui la protection anti-robots du
site refuse toute lecture (24/12/2026). On ne la contourne pas : l'API de la référence écrit
dans UN ticket du dépôt privé la release et le contrat qu'elle sert, et si sa base répond
(`annonce_etat.py`). Le robot le lit ici — la seule lecture, pour ses scripts Python comme
pour le conducteur de MEP (`livrer_signalement.py etat`).

1. **Une annonce a un âge** : une API morte laisserait « tout va bien » pour toujours.
   Au-delà de `FRAICHEUR`, elle ne dit plus rien.
2. **Un ticket d'utilisateur n'est jamais une annonce.** La même App poste le texte des
   signalements : l'auteur ne suffit donc pas. `ETIQUETTE` ne se pose que sur l'annonce, un
   ticket marqué `signalement-utilisateur` est écarté, et le corps doit être, à la lettre,
   celui qu'`ecrire` compose.
3. **Ce qu'elle ne dit pas** : que le site public répond, ni ce que le navigateur reçoit.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Iterable, Optional

from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, ValidationError

from app.utils.remontees_bug import contrat, tri

#: L'étiquette du ticket d'état. Elle se crée À LA MAIN dans le dépôt privé : sans elle, rien
#: ne s'annonce — un ticket ouvert sans étiquette se rouvrirait à chaque passage.
ETIQUETTE = "état du site"
TITRE = "État du site — écrit par le site, ne pas modifier"
#: Trois annonces manquées (une toutes les cinq minutes) : le site ne parle plus.
FRAICHEUR = timedelta(minutes=15)
#: L'écart admis entre l'horloge du site et celle du lecteur.
AVANCE_ADMISE = timedelta(minutes=2)

_ENTETE = (
    "<!-- coprofirst:etat-du-site -->\n"
    "Le robot de livraison lit ici ce que le site sert. Aucune réponse n'est attendue.\n\n"
)


class EtatDuSite(BaseModel):
    """Ce que l'API de la référence atteste d'elle-même — aucune donnée d'une personne."""

    model_config = ConfigDict(extra="forbid")

    emis_le: NaiveDatetime
    version_logicielle: str = Field(pattern=r"^[\w.+-]{1,40}$")
    version_contrat: str = Field(pattern=r"^[\w.+-]{1,40}$")
    base_repond: bool


def ecrire(etat: EtatDuSite) -> str:
    """PURE. Le corps du ticket d'état."""
    return _ENTETE + json.dumps(etat.model_dump(mode="json"), sort_keys=True)


def lire(ticket: dict) -> Optional[EtatDuSite]:
    """PURE. L'état que porte ce ticket (tel que GitHub le rend), ou `None`."""
    etiquettes = {e["name"] for e in ticket.get("labels") or []}
    if (ticket.get("user") or {}).get("login") != contrat.APP_DES_NOEUDS:
        return None
    if ETIQUETTE not in etiquettes or tri.ETIQUETTE_PERMANENTE in etiquettes:
        return None
    corps = str(ticket.get("body") or "").replace("\r\n", "\n").strip()
    if not corps.startswith(_ENTETE):
        return None
    try:
        etat = EtatDuSite.model_validate_json(corps.removeprefix(_ENTETE))
    except ValidationError:
        return None
    return etat if ecrire(etat) == corps else None


def dernier(tickets: Iterable[dict]) -> Optional[EtatDuSite]:
    """PURE. L'annonce la plus récente de ces tickets, ou `None`."""
    return max((e for t in tickets if (e := lire(t))), key=lambda e: e.emis_le, default=None)


def defaut(etat: Optional[EtatDuSite], maintenant: datetime) -> str:
    """PURE. Pourquoi cette annonce ne prouve rien — une chaîne vide si elle vaut."""
    if etat is None:
        return "aucune annonce lisible"
    if etat.emis_le > maintenant + AVANCE_ADMISE:
        return "annonce datée du futur"
    if maintenant - etat.emis_le > FRAICHEUR:
        minutes = int((maintenant - etat.emis_le).total_seconds() // 60)
        return f"annonce vieille de {minutes} minutes"
    return "" if etat.base_repond else "le site dit que sa base ne répond pas"


__all__ = [
    "AVANCE_ADMISE",
    "ETIQUETTE",
    "EtatDuSite",
    "FRAICHEUR",
    "TITRE",
    "defaut",
    "dernier",
    "ecrire",
    "lire",
]
