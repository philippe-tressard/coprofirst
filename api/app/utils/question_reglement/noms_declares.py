"""Les noms protégés que l'administration déclare — Ma résidence › Règlement (14/12/2026).

Une citation ne montre un nom protégé qu'à l'administrateur : le masque
(`utils/visibility/noms_proteges`) reconnaît les noms de cette liste, et un nom précédé
de « Maître ». La liste est la source de vérité ; le motif ne fait que la compléter.

## Saisie par l'administration, jamais écrite dans le code

Les noms d'une copropriété ne sont pas ceux d'une autre, et le dépôt est public : la
liste vit dans `ConfigSite` (clé `CLE`), comme la provenance (`provenance.py`), saisie à
côté d'elle. Elle ne se lit que de l'administration (`GET /reglement`) : `GET /config`
ne publie que sa liste blanche, et `PUT /config` la refuse (`utils/reglages.REFUSEES`).

Un nom par ligne, en base : une liste qui ne se lit pas ne se perd pas en silence.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import ConfigSite
from app.utils.config_site import ecrire_cle

#: La clé de `ConfigSite` qui porte la liste de CETTE copropriété.
CLE = "reglement_noms_proteges"
#: Des noms de personnes, pas un texte : bornés en nombre et en longueur.
MAX_NOMS = 100
MAX_CARACTERES = 120


def lire_noms_proteges(session: Session) -> list[str]:
    """Les noms déclarés, dans l'ordre de leur saisie — vide si aucun."""
    ligne = session.get(ConfigSite, CLE)
    return [n for n in (ligne.valeur.splitlines() if ligne else []) if n.strip()]


def enregistrer_noms_proteges(session: Session, noms: list[str]) -> list[str]:
    """Écrit la liste — chaque nom sans ses espaces de bord, les vides et les doublons
    retirés (le schéma de la route a déjà borné nombre et longueur)."""
    propres = list(dict.fromkeys(" ".join(n.split()) for n in noms if n.strip()))
    ecrire_cle(session, CLE, "\n".join(propres))
    session.commit()
    return propres


__all__ = ["CLE", "MAX_CARACTERES", "MAX_NOMS", "enregistrer_noms_proteges", "lire_noms_proteges"]
