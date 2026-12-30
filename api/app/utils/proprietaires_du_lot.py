"""Le nom du propriétaire d'un lot, tel que le conseil syndical le lit.

Ses copropriétaires inscrits, sinon celui que le fichier des lots nomme. Né dans les seconds
locataires (#4323), sorti quand l'écran des baux a nommé à son tour le bailleur : deux calculs
du même nom divergeraient au premier lot vendu.

⚠️ Le nom du fichier ne regarde que le conseil (`lot_des_imports.nom_du_fichier_par_lot`) :
ne le servir que derrière `require_cs_or_admin`.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlmodel import Session

from app.models.core import LocationBail, StatutBail, Utilisateur
from app.utils.bailleur_du_lot import coproprietaires_des_lots
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.noms import nom_affiche, nom_du_fichier_affiche
from app.utils.recuperer import precharger


def noms_des_proprietaires(session: Session, lot_ids: Iterable[int]) -> dict[int, str]:
    """`{lot: son propriétaire}` : les comptes inscrits, sinon le fichier des lots ; `""` sinon."""
    lots = set(lot_ids)
    if not lots:
        return {}
    inscrits = coproprietaires_des_lots(session, lots)
    comptes = {
        c.id: nom_affiche(c.prenom, c.nom)
        for c in precharger(session, Utilisateur, {i for ids in inscrits.values() for i in ids})
    }
    fichier = nom_du_fichier_par_lot(session)
    return {
        lot_id: ", ".join(sorted(comptes[i] for i in inscrits[lot_id]))
        or nom_du_fichier_affiche(fichier.get(lot_id))
        for lot_id in lots
    }


def noms_des_bailleurs(session: Session, baux: Iterable[LocationBail]) -> dict[int, str]:
    """`{bail: le nom de son bailleur}`, `""` si personne ne le connaît.

    Le compte que porte le bail fait foi. Sans lui, un bail EN COURS se lit sur son lot. Un bail
    terminé, non : le lot a pu être vendu depuis, et l'écran nommerait l'acheteur.
    """
    baux = list(baux)
    comptes = {
        c.id: nom_affiche(c.prenom, c.nom)
        for c in precharger(session, Utilisateur, {b.bailleur_id for b in baux if b.bailleur_id})
    }
    sans_compte = {b.lot_id for b in baux if not b.bailleur_id and b.statut != StatutBail.termine}
    du_lot = noms_des_proprietaires(session, sans_compte)
    return {
        b.id: comptes.get(b.bailleur_id, "")
        if b.bailleur_id
        else ("" if b.statut == StatutBail.termine else du_lot[b.lot_id])
        for b in baux
    }


__all__ = ["noms_des_bailleurs", "noms_des_proprietaires"]
