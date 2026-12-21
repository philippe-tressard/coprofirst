"""Un compte rendu déjà rangé, refait sans le contact des présents (#3803).

Décision de Philippe, 21/12/2026 14:55 : « oui regénérer ». Depuis ce lot, le PDF validé
n'imprime plus le téléphone ni le courriel d'un présent, et la validation les efface.
Les PDF rangés AVANT l'impriment encore : ils se refont une fois, par la purge
(`conservation_donnees.purger`), jamais par une migration — le rendu passe par
WeasyPrint, hors du processus.

## La garde : rien d'autre ne change

Le document se recompose depuis l'état d'AUJOURD'HUI (`expedition.document`) : une
affaire qui a bougé depuis la validation y perd sa ligne « État décidé », un compte
renommé y change de nom. Le nouveau PDF ne remplace donc l'ancien que si leurs textes,
blancs retirés, sont identiques aux seules coordonnées près. Sinon l'ancien reste, le
contact aussi — il est la seule trace de ce qui reste à refaire —, et l'écart se
journalise. Rien n'est renvoyé à personne : seul `expedition.expedier` envoie.
"""

from __future__ import annotations

import io
import logging

from sqlmodel import Session

from app.models.points_conseil import PointConseil, PresentPoint
from app.utils.points_conseil import presents_du_point
from app.utils.points_conseil_expedition import pdf_du_point
from app.utils.stockage import stockage

logger = logging.getLogger(__name__)


def texte_du_pdf(octets: bytes) -> str:
    """Le texte d'un PDF, page après page."""
    from pypdf import PdfReader

    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(octets)).pages)


def _compact(texte: str) -> str:
    """Le texte sans aucun blanc : retirer une coordonnée déplace les retours à la ligne."""
    return "".join(texte.split())


def _coordonnees(p: PresentPoint) -> str:
    """Ce que l'ancien PDF imprimait après le nom (`points_conseil_pdf._presents`)."""
    return "— " + ", ".join(x for x in (p.telephone, p.email) if x)


def _avec_contact(session: Session, point: PointConseil) -> list[PresentPoint]:
    return [p for p in presents_du_point(session, point.id) if p.telephone or p.email]


def regenerer_sans_contact(session: Session, point: PointConseil) -> bool:
    """Refait le PDF rangé du point s'il n'a changé que par les coordonnées. Rend `True`
    quand le contact peut s'effacer : PDF refait, ou rien à refaire."""
    presents = _avec_contact(session, point)
    depot = stockage()
    cle = depot.cle_de(point, "pdf")
    if not presents or cle is None:
        return True
    attendu = _compact(texte_du_pdf(depot.lire(cle)))
    for p in presents:
        attendu = attendu.replace(_compact(_coordonnees(p)), "", 1)
    nouveau = pdf_du_point(session, point, None)
    if _compact(texte_du_pdf(nouveau)) != attendu:
        logger.warning(
            "points conseil : compte rendu du point %s non refait — il a changé ailleurs",
            point.id,
        )
        return False
    depot.ecrire(cle, nouveau)
    return True


__all__ = ["regenerer_sans_contact", "texte_du_pdf"]
