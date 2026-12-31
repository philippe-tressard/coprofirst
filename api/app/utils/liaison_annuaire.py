"""Relier une fiche du conseil ou du syndic au compte de la personne — la règle, écrite UNE fois.

Une fiche désigne le compte qui porte son nom **et** son prénom (#4368). Le nom de famille seul
suffisait : deux personnes d'une même famille, et la fiche prenait le compte de l'une pour
l'autre — sa photo, et les envois faits au membre du conseil. Deux comptes au même nom et au même
prénom, même d'un seul foyer : aucun n'est deviné, comme pour la personne qu'un aidant déclare
(`aide_du_compte`). Un lien déjà posé ne bouge pas : seul le conseil l'ôte.

Deux gestes la posent : un compte qui s'ouvre (`lier_a_l_annuaire`), une fiche qu'on saisit
(`annuaire.rapprochement`). Une fiche liée peut devenir celle d'une autre personne, son lien et
sa photo restant ceux de la première : `lien_a_revoir` le dit au client, qui avertit (#4386).

Sorti d'`auto_match_service` le 26/12/2026 (#4128), qui touchait au plafond de modularité :
l'annuaire du conseil et du syndic n'a rien à voir avec les fichiers d'import que ce service
rapproche.
"""

from __future__ import annotations

from collections import Counter
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.core import MembreCS, MembreSyndic, Utilisateur
from app.utils import noms
from app.utils.comptes import est_compte_ouvert
from app.utils.homonymes import porteurs_du_nom
from app.utils.nom_valide import cle_de, nom_de, noms_connus
from app.utils.rapprochement_noms import _cle_de_nom


def compte_de_la_fiche(
    session: Session, nom: Optional[str], prenom: Optional[str]
) -> Optional[Utilisateur]:
    """Le seul compte ouvert qui porte ce nom et ce prénom ; `None` si aucun, si plusieurs, ou
    si le prénom manque."""
    if not _cle_de_nom(prenom):
        return None
    porteurs = porteurs_du_nom(session, nom, prenom)
    return porteurs[0] if len(porteurs) == 1 else None


def exiger_comptes_ouverts(session: Session, entrees, existants: dict) -> None:
    """Un lien NEUF désigne le compte ouvert d'une personne, comme le rapprochement (#4386).

    Le `PUT` prend l'identifiant que l'écran lui envoie, et la fiche rend le nom et la photo de ce
    compte : sans ce contrôle, n'importe quel identifiant s'y lirait. Un lien déjà enregistré ne se
    rejuge pas : son compte a pu se fermer depuis, et la liste entière repart à chaque envoi.

    « Déjà enregistré » se dit fiche par fiche (`existants`, par identifiant). Un client peut ne pas
    renvoyer l'identifiant : le lien d'une fiche que la liste ne nomme pas vaut alors pour UNE de
    ses entrées anonymes, pas davantage.

    Le refus nomme la fiche comme le titre de sa carte, et jamais le compte (#4408)."""
    nommees = {entree.id for entree in entrees}
    sans_entree = Counter(m.user_id for ident, m in existants.items() if ident not in nommees)
    for entree in entrees:
        if entree.user_id is None:
            continue
        ancienne = existants.get(entree.id)
        if ancienne is not None:
            enregistre = ancienne.user_id == entree.user_id
        elif enregistre := sans_entree[entree.user_id] > 0:
            sans_entree[entree.user_id] -= 1
        if enregistre:
            continue
        compte = session.get(Utilisateur, entree.user_id)
        if compte is None or not est_compte_ouvert(compte):
            nom_affiche = noms.nom_affiche(entree.prenom, entree.nom, entree.genre)
            raise HTTPException(
                422,
                f"Le compte lié à la fiche « {nom_affiche} » n'est pas ouvert. "
                "Déliez-la, puis enregistrez.",
            )


def compte_a_juger(session: Session, ident: Optional[int]) -> Optional[Utilisateur]:
    """Le compte que l'annuaire peut porter : ouvert, ou déjà lié à une fiche. Tout autre se lit
    comme un compte absent."""
    compte = session.get(Utilisateur, ident) if ident is not None else None
    if compte is None or est_compte_ouvert(compte):
        return compte
    lie = any(
        session.exec(select(modele.id).where(modele.user_id == compte.id)).first() is not None
        for modele in (MembreCS, MembreSyndic)
    )
    return compte if lie else None


def lien_a_revoir(compte: Optional[Utilisateur], nom: Optional[str], prenom: Optional[str]) -> bool:
    """La fiche liée à ce compte n'en porte plus NI le nom NI le prénom, validés ou affichés.

    Un seul des deux qui diffère est une correction ou un nom d'usage : la même personne."""
    if compte is None:
        return False
    fiche = _cle_de_nom(nom), _cle_de_nom(prenom)
    return all(fiche[0] != n and fiche[1] != p for n, p in noms_connus(compte))


def lier_a_l_annuaire(user, session: Session) -> dict:
    """Relie ce compte aux fiches du conseil et du syndic qui le désignent, et rend leur nombre.
    Ne committe pas — l'appelant doit faire session.commit()."""
    lies = {"cs": 0, "syndic": 0}
    designe = compte_de_la_fiche(session, *nom_de(user))
    if designe is None or designe.id != user.id:
        return lies
    for cote, modele in (("cs", MembreCS), ("syndic", MembreSyndic)):
        for membre in session.exec(select(modele).where(col(modele.user_id).is_(None))).all():
            if (_cle_de_nom(membre.nom), _cle_de_nom(membre.prenom)) == cle_de(user):
                membre.user_id = user.id
                session.add(membre)
                lies[cote] += 1
    return lies
