"""Enregistrer une demande de badge : celle d'un résident, ou celle que le conseil saisit en son
nom (#4370) — reçue de vive voix ou par courriel, elle suit le même parcours.

La demande est toujours à celui qui a besoin du badge : c'est lui, et son lot, qu'on traite et
qu'on facture. Qui l'a saisie est une ligne de ses étapes (`etapes.SAISIE`). Le conseil peut la
saisir pour une personne sans compte (`demandeurs`).
"""

from __future__ import annotations

from typing import Optional

from fastapi import BackgroundTasks
from sqlmodel import Session

from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.validations import CommandeAcces
from app.utils.annuaire_sans_compte import Mention
from app.utils.batiment_du_lot import situations
from app.utils.cloche import sonner, sonner_systeme
from app.utils.demandes_acces import demandeurs, etapes, reglages
from app.utils.demandes_acces.gestes import lien_demande, prevenir_le_bailleur
from app.utils.demandes_acces.schemas import DemandeurOut, LotDemandeur, PrixType
from app.utils.destinataires import membres_cs_notifiables, membres_cs_ou_admin
from app.utils.email.langue_envoi import selon_langue
from app.utils.langue import LANGUE_PAR_DEFAUT, LANGUES, langue_des_envois
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import lots_du_compte, loue_le_lot
from app.utils.types_acces import TYPES_ACCES, libelle_type_acces


def prix_annonces(session: Session) -> list[PrixType]:
    prix = reglages.lire(session).prix
    return [PrixType(type=t, prix_centimes=prix[t]) for t in TYPES_ACCES]


def _demandeur(session: Session, lots: list[tuple[Lot, bool]], langue: str) -> DemandeurOut:
    """Ses lots, chacun avec « il le loue »."""
    situes = situations(session, [lot for lot, _ in lots], langue)
    return DemandeurOut(
        prix=prix_annonces(session),
        lots=[
            LotDemandeur(
                id=lot.id,
                nom_du_lot=nom_du_lot(lot, langue),
                batiment_situation=situes.get(lot.id),
                facture_au_bailleur=loue,
            )
            for lot, loue in lots
        ],
    )


def demandeur(session: Session, compte: Utilisateur, langue: str) -> DemandeurOut:
    """Pour qui le conseil saisit : ses lots, et qui paierait pour chacun."""
    lots = lots_du_compte(session, compte.id)
    return _demandeur(
        session, [(lot, loue_le_lot(session, compte.id, lot.id)) for lot in lots], langue
    )


def demandeur_sans_compte(session: Session, mentions: list[Mention], langue: str) -> DemandeurOut:
    return _demandeur(session, [(m.lot, m.bail is not None) for m in mentions], langue)


def enregistrer(
    session: Session,
    commande: CommandeAcces,
    taches: BackgroundTasks,
    *,
    saisie_par: Optional[Utilisateur] = None,
) -> CommandeAcces:
    """La demande, et ceux qui l'apprennent. L'appelant a vérifié que le lot est le sien, et
    valide la transaction."""
    session.add(commande)
    session.flush()
    prevenir_le_bailleur(session, commande)
    if saisie_par is not None:
        etapes.marquer_faite(session, commande, {}, etapes.SAISIE, saisie_par.id)
        if not demandeurs.sans_compte(commande):
            _prevenir_le_demandeur(session, commande)
    _prevenir_le_conseil(session, commande, taches, saisie_par)
    return commande


def _prevenir_le_demandeur(session: Session, commande: CommandeAcces) -> None:
    libelle = libelle_type_acces(commande.type, langue=LANGUE_PAR_DEFAUT)
    sonner_systeme(
        session,
        "sa_demande",
        destinataire_id=commande.user_id,
        type="vigik",
        titre="Le conseil a enregistré votre demande de badge",
        corps=f"{libelle} : vous suivez sa préparation dans Mes lots & accès.",
        lien="/mon-lot",
    )


def _prevenir_le_conseil(
    session: Session,
    commande: CommandeAcces,
    taches: BackgroundTasks,
    saisie_par: Optional[Utilisateur],
) -> None:
    """La cloche et le courriel du conseil, sauf à celui qui vient de la saisir."""
    #  Le lot tel qu'il se nomme partout (`nom_du_lot`, #3975), composé ICI dans chaque langue :
    #  le courriel part après le commit, session close.
    lot = session.get(Lot, commande.lot_id)
    lot_numero = lot.numero if lot else str(commande.lot_id)
    noms_du_lot = {
        langue: nom_du_lot(lot, langue) if lot else str(commande.lot_id) for langue in LANGUES
    }
    auteur_id = saisie_par.id if saisie_par else None
    nom = demandeurs.nom(session, commande)
    cle = commande.type

    #  Par ses RÔLES (`membres_cs_ou_admin`), jamais par `Utilisateur.role`, le rôle principal
    #  hérité : un conseiller dont le rôle principal est « résident » n'était pas prévenu (#1187).
    for membre in membres_cs_ou_admin(session):
        if membre.id == auteur_id:
            continue
        sonner(
            session,
            destinataire_id=membre.id,
            type="vigik",
            #  Composé en français, traduit entier pour son destinataire (`cloche.rediger`, #3392).
            titre=f"Nouvelle demande de {libelle_type_acces(cle, langue=LANGUE_PAR_DEFAUT)}",
            corps=f"{nom} — {noms_du_lot[langue_des_envois(membre)]}",
            lien=lien_demande(commande),
        )

    #  Une demande attend une décision humaine : le conseil la reçoit aussi par courriel
    #  (01/08/2026). `membres_cs_notifiables` est la source unique de ses destinataires.
    destinataires = [d for d in membres_cs_notifiables(session) if d[0] != auteur_id]
    if destinataires:
        from app.utils.email import send_email_group

        taches.add_task(
            send_email_group,
            code="vigik_commande_recue",
            to_recipients=destinataires,
            context={
                "type": selon_langue(libelle_type_acces, cle),
                "lot": {
                    "numero": lot_numero,
                    "nom": selon_langue(lambda langue: noms_du_lot[langue]),
                },
                "demandeur": demandeurs.contexte(session, commande),
            },
        )


__all__ = ["demandeur", "demandeur_sans_compte", "enregistrer", "prix_annonces"]
