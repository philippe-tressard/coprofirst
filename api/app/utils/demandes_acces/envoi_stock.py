"""Le courriel qui donne au syndic le stock complet, pour une commande groupée (#4370).

Le nombre de télécommandes, celui des Vigik de chaque bâtiment, leur total : tout, pas seulement
ce qui manque (demandé le 30/12/2026). Aucun nom n'y figure. Il part sur un clic du conseil, jamais
de lui-même.
"""

from __future__ import annotations

from sqlmodel import Session

from app.utils import horloge
from app.utils.dates_fr import date_longue
from app.utils.demandes_acces import stock
from app.utils.destinataires import formule_appel, interlocuteurs_syndic
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.types_acces import VIGIK

CODE_COURRIEL = "badge_stock_syndic"


def _lignes(session: Session, langue: str) -> list[dict]:
    return [
        {
            "libelle": ligne.libelle,
            "nombre": ligne.nombre,
            "compte": ligne.compte or ligne.sans_batiment,
            "epuise": ligne.compte and ligne.nombre == 0,
            "bas": ligne.bas,
            "en_attente": ligne.en_attente,
        }
        for ligne in stock.lignes(session, langue=langue)
    ]


def contexte_stock(session: Session) -> dict:
    """L'envoi et l'aperçu appellent CETTE fonction."""
    from app.utils.email.langue_envoi import figee, selon_langue

    total = sum(
        li.nombre
        for li in stock.lignes(session, langue=LANGUE_PAR_DEFAUT)
        if li.type_acces == VIGIK.cle
    )
    return {
        "interlocuteurs": formule_appel(interlocuteurs_syndic(session)),
        "date": selon_langue(date_longue, horloge.aujourd_hui()),
        "lignes": figee(lambda langue: _lignes(session, langue)),
        "total_vigik": total,
    }


__all__ = ["CODE_COURRIEL", "contexte_stock"]
