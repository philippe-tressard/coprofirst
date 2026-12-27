"""Les départs, pour le conseil : la liste, et ses deux gestes — garder ouvert, fermer (#4132)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from fastapi import BackgroundTasks, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, col, select

from app.models.core import Utilisateur
from app.models.departs import DepartCompte
from app.utils import horloge
from app.utils.depart_compte import message, regles
from app.utils.depart_compte.fermeture import fermer_apres_depart
from app.utils.noms import nom_affiche
from app.utils.recuperer import ou_404, precharger

EtatDepart = Literal["a_prevenir", "prevenu", "non_prevenu", "garde", "ferme", "sans_depart"]


class DepartLu(BaseModel):
    """Un compte ouvert que rien ne rattache, ou un compte fermé après un départ."""

    compte_id: int
    nom_affiche: str
    etat: EtatDepart
    #: Vide : aucun départ enregistré. Ce compte ne se ferme jamais d'office.
    depart_le: Optional[date] = None
    prevenu_le: Optional[datetime] = None
    #: Le jour où il se ferme d'office.
    ferme_prevu_le: Optional[date] = None
    ferme_le: Optional[datetime] = None
    #: Celui du conseil, et le membre qui a décidé.
    motif: Optional[str] = None
    decide_par: Optional[str] = None


def _etat(ligne: DepartCompte) -> EtatDepart:
    if ligne.ferme_le:
        return "ferme"
    if ligne.garde_le:
        return "garde"
    if ligne.prevenu_le:
        return "prevenu"
    return "non_prevenu" if ligne.echec_envoi_le else "a_prevenir"


def _lu(compte: Utilisateur, ligne: DepartCompte, noms: dict[int, str]) -> DepartLu:
    return DepartLu(
        compte_id=compte.id,
        nom_affiche=nom_affiche(compte.prenom, compte.nom),
        etat=_etat(ligne),
        depart_le=ligne.depart_le,
        prevenu_le=ligne.prevenu_le,
        ferme_prevu_le=None if ligne.ferme_le else regles.echeance(ligne),
        ferme_le=ligne.ferme_le,
        motif=ligne.motif,
        decide_par=noms.get(ligne.decide_par_id or 0),
    )


def lister(session: Session) -> list[DepartLu]:
    """Les départs en cours, puis les comptes sans départ enregistré, puis les fermés."""
    partis = regles.comptes_sans_lien(session)
    departs, lignes = regles.departs(session), regles.lignes_de(session, partis)
    fermees = session.exec(
        select(DepartCompte, Utilisateur)
        .join(Utilisateur, col(Utilisateur.id) == col(DepartCompte.utilisateur_id))
        .where(col(DepartCompte.ferme_le).is_not(None), col(Utilisateur.actif).is_(False))
        .order_by(col(DepartCompte.ferme_le).desc())
    ).all()
    decideurs = {ligne.decide_par_id for ligne in [*lignes.values(), *(f[0] for f in fermees)]}
    noms = {
        c.id: nom_affiche(c.prenom, c.nom)
        for c in precharger(session, Utilisateur, decideurs - {None})
    }
    en_cours, sans_depart = [], []
    for compte_id, compte in partis.items():
        ligne = lignes.get(compte_id)
        if ligne and (ligne.ferme_le or not (ligne.garde_le or compte_id in departs)):
            ligne = None  # rouvert, ou départ retiré depuis le dernier passage
        if ligne is None and compte_id in departs:
            #  Le passage du matin n'a pas encore eu lieu.
            ligne = DepartCompte(utilisateur_id=compte_id, depart_le=departs[compte_id])
        if ligne is None:
            nom = nom_affiche(compte.prenom, compte.nom)
            sans_depart.append(DepartLu(compte_id=compte_id, nom_affiche=nom, etat="sans_depart"))
        else:
            en_cours.append(_lu(compte, ligne, noms))
    en_cours.sort(key=lambda d: (d.depart_le, d.nom_affiche))
    sans_depart.sort(key=lambda d: d.nom_affiche)
    return [*en_cours, *sans_depart, *(_lu(compte, ligne, noms) for ligne, compte in fermees)]


def _ligne_a_decider(session: Session, compte_id: int) -> tuple[Utilisateur, DepartCompte]:
    """Le conseil ne décide que d'un départ enregistré, d'un compte ouvert que rien ne rattache."""
    compte = ou_404(session, Utilisateur, compte_id, "Utilisateur")
    if not compte.actif:
        raise HTTPException(409, "Ce compte est déjà fermé")
    if compte_id in regles.rattaches(session):
        raise HTTPException(409, "Cette personne est encore rattachée à la copropriété")
    ligne = session.exec(
        select(DepartCompte).where(DepartCompte.utilisateur_id == compte_id).with_for_update()
    ).first()
    if ligne is None:
        depart = regles.departs(session).get(compte_id)
        if depart is None:
            raise HTTPException(409, "Aucun départ n'est enregistré pour ce compte")
        ligne = DepartCompte(utilisateur_id=compte_id, depart_le=depart)
    elif ligne.ferme_le:
        #  Rouvert par l'administration : on repart de zéro.
        ligne.ferme_le = ligne.prevenu_le = ligne.motif = ligne.decide_par_id = None
    return compte, ligne


def garder(session: Session, compte_id: int, motif: str, conseil: Utilisateur) -> None:
    """Le compte reste ouvert tant que cette décision tient. Ne committe pas."""
    compte, ligne = _ligne_a_decider(session, compte_id)
    if ligne.prevenu_le:
        message.dire_qu_il_reste_ouvert(session, compte)
    ligne.garde_le, ligne.prevenu_le, ligne.echec_envoi_le = horloge.maintenant(), None, None
    ligne.motif, ligne.decide_par_id = motif, conseil.id
    session.add(ligne)


def ne_plus_garder(session: Session, compte_id: int) -> None:
    """La décision prend fin, son motif s'efface : la personne sera prévenue, trente jours courent.
    Ne committe pas."""
    _, ligne = _ligne_a_decider(session, compte_id)
    ligne.garde_le = ligne.motif = ligne.decide_par_id = None
    session.add(ligne)


def fermer(
    session: Session,
    compte_id: int,
    motif: str,
    conseil: Utilisateur,
    taches: BackgroundTasks,
) -> None:
    """Fermé avant l'heure : la personne en est prévenue. Committe, puis journalise."""
    compte, ligne = _ligne_a_decider(session, compte_id)
    ligne.garde_le, ligne.motif, ligne.decide_par_id = None, motif, conseil.id
    message.annoncer_la_fermeture(session, taches, compte)
    fermer_apres_depart(session, compte, ligne, conseil.id)


__all__ = ["DepartLu", "fermer", "garder", "lister", "ne_plus_garder"]
