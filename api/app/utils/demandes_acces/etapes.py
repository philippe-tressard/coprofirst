"""Les étapes d'une demande de badge : lesquelles, dans quel ordre, laquelle est faite (#4370).

Une étape faite a sa ligne (`EtapeDemandeAcces`) ; l'étape courante s'en DÉDUIT, elle ne
s'enregistre pas. L'ordre est imposé : la suivante attend la précédente.
"""

from __future__ import annotations

from typing import Iterable, Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.demandes_acces import EtapeDemandeAcces
from app.models.validations import CommandeAcces, StatutCommande
from app.utils import horloge

#: Pourquoi on demande un badge.
PERTE, VOL, SUPPLEMENTAIRE = "perte", "vol", "supplementaire"
RAISONS = (PERTE, VOL, SUPPLEMENTAIRE)

ANCIEN = "ancien"  # désactiver celui qui est perdu ou volé
STOCK = "stock"  # prendre dans le stock, ou un code qui n'y est pas
AFFECTATION = "affectation"  # le lot, le porteur et ce que le badge ouvre
SITE = "site"  # la même chose sur le site de gestion, ou le lecteur
REMISE = "remise"  # par qui, quand, où
FACTURATION = "facturation"  # le courriel au syndic

_PARCOURS = (STOCK, AFFECTATION, SITE, REMISE, FACTURATION)

#: Hors du parcours, et qui ne retient rien : la liste de ses badges envoyée au demandeur, et
#: sa réponse « C'est à jour ».
LISTE_ENVOYEE, LISTE_VERIFIEE = "liste_envoyee", "liste_verifiee"
#: Hors du parcours aussi : le conseil l'a saisie au nom du demandeur.
SAISIE = "saisie"

#: Une étape faite se refait tant que la suivante attend : un autre code, une date corrigée.
_REPRENABLES = {STOCK: AFFECTATION, REMISE: FACTURATION}

BAL_DEMANDEUR, BAL_BAILLEUR, MAIN_PROPRE = "bal_demandeur", "bal_bailleur", "main_propre"
LIEUX = (BAL_DEMANDEUR, BAL_BAILLEUR, MAIN_PROPRE)

DEJA_TRAITEE = "Cette commande a déjà été traitée."
AUTRE_ETAPE = "Cette étape n'est pas la prochaine à faire : rafraîchissez la demande."
SANS_COMPTE = "Demande d'une personne sans compte : cette version du site ne la traite pas."

Faites = dict[str, EtapeDemandeAcces]


def etapes_de(commande: CommandeAcces) -> tuple[str, ...]:
    """PURE. Le parcours de CETTE demande : l'ancien badge d'abord, s'il est perdu ou volé."""
    return (ANCIEN, *_PARCOURS) if commande.raison in (PERTE, VOL) else _PARCOURS


def faites(session: Session, commande_ids: Iterable[int]) -> dict[int, Faites]:
    """`{demande: {étape: sa ligne}}`, d'une requête pour toute la liste."""
    ids = set(commande_ids)
    par_demande: dict[int, Faites] = {i: {} for i in ids}
    if ids:
        for ligne in session.exec(
            select(EtapeDemandeAcces).where(col(EtapeDemandeAcces.commande_id).in_(ids))
        ).all():
            par_demande[ligne.commande_id][ligne.etape] = ligne
    return par_demande


def courante(commande: CommandeAcces, deja: Faites) -> Optional[str]:
    """PURE. L'étape à faire ; `None` quand la demande est close."""
    if commande.statut != StatutCommande.en_attente:
        return None
    return next((e for e in etapes_de(commande) if e not in deja), None)


def avancement(commande: CommandeAcces, deja: Faites) -> tuple[Optional[str], int, int]:
    """PURE. L'étape à faire (`None` : close), son rang, et le nombre d'étapes : « 2 sur 6 »."""
    parcours, etape = etapes_de(commande), courante(commande, deja)
    return etape, parcours.index(etape) + 1 if etape else len(parcours), len(parcours)


def affectee(deja: Faites) -> bool:
    """PURE. Un badge est posé au nom du demandeur : la demande ne se refuse plus."""
    return AFFECTATION in deja


def exiger_un_compte(commande: CommandeAcces) -> None:
    """409 pour une demande dont personne n'a de compte : cette version ne sait pas en écrire, mais
    la base peut en porter après un retour à elle (#1757, #4370). Elle attend, intacte."""
    if commande.user_id is None:
        raise HTTPException(409, SANS_COMPTE)


def verrouiller(session: Session, commande: CommandeAcces) -> Faites:
    """La demande retenue pour ce geste, et ses étapes. 409 si elle est close.

    Deux membres du conseil l'ouvrent en même temps : le second lit ce que le premier a fait.
    """
    session.refresh(commande, with_for_update=True)
    if commande.statut != StatutCommande.en_attente:
        raise HTTPException(409, DEJA_TRAITEE)
    return faites(session, [commande.id])[commande.id]


def exiger(commande: CommandeAcces, deja: Faites, etape: str) -> None:
    """409 si ce n'est pas le tour de cette étape, ni une correction encore possible."""
    prochaine = courante(commande, deja)
    if etape == prochaine or (etape in deja and _REPRENABLES.get(etape) == prochaine):
        return
    raise HTTPException(409, AUTRE_ETAPE)


def marquer_faite(
    session: Session, commande: CommandeAcces, deja: Faites, etape: str, acteur_id
) -> None:
    """L'étape est faite, par cette personne, maintenant. Refaite, elle prend la dernière."""
    ligne = deja.get(etape) or EtapeDemandeAcces(commande_id=commande.id, etape=etape)
    ligne.fait_le, ligne.fait_par_id = horloge.maintenant(), acteur_id
    commande.mouvement_le = ligne.fait_le
    session.add_all([ligne, commande])
    deja[etape] = ligne


__all__ = [
    "AFFECTATION",
    "ANCIEN",
    "BAL_BAILLEUR",
    "BAL_DEMANDEUR",
    "FACTURATION",
    "Faites",
    "LIEUX",
    "LISTE_ENVOYEE",
    "LISTE_VERIFIEE",
    "MAIN_PROPRE",
    "PERTE",
    "RAISONS",
    "REMISE",
    "SAISIE",
    "SITE",
    "STOCK",
    "SUPPLEMENTAIRE",
    "VOL",
    "affectee",
    "avancement",
    "courante",
    "etapes_de",
    "exiger",
    "exiger_un_compte",
    "faites",
    "marquer_faite",
    "verrouiller",
]
