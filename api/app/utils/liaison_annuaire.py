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

from typing import Optional

from sqlmodel import Session, col, select

from app.models.core import MembreCS, MembreSyndic, Utilisateur
from app.utils.homonymes import porteurs_du_nom
from app.utils.nom_valide import cle_de, nom_de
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


def lien_a_revoir(
    session: Session, user_id: Optional[int], nom: Optional[str], prenom: Optional[str]
) -> bool:
    """La fiche liée à ce compte n'en porte plus NI le nom NI le prénom.

    Un seul des deux qui diffère est une correction ou un nom d'usage : la même personne."""
    compte = session.get(Utilisateur, user_id) if user_id is not None else None
    if compte is None:
        return False
    nom_du_compte, prenom_du_compte = cle_de(compte)
    return _cle_de_nom(nom) != nom_du_compte and _cle_de_nom(prenom) != prenom_du_compte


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
