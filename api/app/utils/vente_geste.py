"""Enregistrer une vente : tout ce qu'elle change, en une transaction (#4129).

Chaque chose changée laisse un `VenteEffet` avec son état d'avant : c'est ce que
`vente_annulation` rend. Un seul instant pour tout le geste : l'acheteur lit l'historique du
bail à partir de lui, et un geste daté d'une milliseconde plus tôt lui ouvrirait ce qui précède.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, col, func, select

from app.models.bailleur import NatureGeste
from app.models.core import StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation
from app.models.validations import StatutCommande
from app.models.ventes import NatureEffet, RoleVente, Vente, VenteEffet, VenteLot, VentePartie
from app.schemas_ventes import Devenir, VenteEnregistrement
from app.utils import horloge
from app.utils.acces_personne_exterieure import reprendre
from app.utils.historique_bail import tracer
from app.utils.demandes_acces.demandeurs import rejoindre_le_proprietaire
from app.utils.demandes_acces.stock import sortir_du_stock
from app.utils.journal_securite import journaliser_securite
from app.utils.lots_rattaches import poser_titre
from app.utils.mes_batiments import invalider_cache
from app.utils.resolution_acces import changer_de_main
from app.utils.revocation_delegation import revoquer
from app.utils.types_acces import TYPES_ACCES
from app.utils.valeurs import valeur
from app.utils.vente_preparation import Plan, Vendeur, preparer
from app.utils.arrivee_ancien import oublier_l_ancien_de
from app.utils.ventes import CONFIE, changer_de_profil, poser_lien_coproprietaire

MOTIF_COMMANDE = "Le lot a été vendu."


class _Ecriture:
    """Le geste en cours : la vente, son auteur, son instant, et la trace de chaque effet."""

    def __init__(self, session: Session, plan: Plan, acteur: Utilisateur, le: datetime):
        self.session, self.plan, self.acteur, self.le = session, plan, acteur, le
        self.vente = Vente(
            date_vente=plan.date_vente,
            enregistree_le=le,
            enregistree_par_id=acteur.id,
            dernier_lien=session.exec(select(func.max(UserLot.id))).one() or 0,
        )
        session.add(self.vente)
        session.flush()

    def effet(self, nature: NatureEffet, compte_id: int | None = None, **champs: Any) -> None:
        self.session.add(
            VenteEffet(
                vente_id=self.vente.id,
                nature=nature.value,
                compte_id=compte_id,
                **champs,
            )
        )

    def parties(self) -> None:
        vente_id = self.vente.id
        self.session.add_all([VenteLot(vente_id=vente_id, lot_id=i) for i in self.plan.lot_ids])
        self.session.add_all(
            [
                VentePartie(vente_id=vente_id, role=RoleVente.vendeur.value, compte_id=v.compte.id)
                for v in self.plan.vendeurs
            ]
        )
        self.session.add_all(
            [
                VentePartie(
                    vente_id=vente_id,
                    role=RoleVente.acheteur.value,
                    compte_id=compte.id if compte else None,
                    nom=saisi.nom,
                    prenom=saisi.prenom,
                    bailleur=bool(self.plan.baux) and rang == self.plan.bailleur,
                )
                for rang, (saisi, compte) in enumerate(self.plan.acheteurs)
            ]
        )
        for saisi, compte in self.plan.acheteurs:
            if compte is None:
                oublier_l_ancien_de(self.session, saisi.nom, saisi.prenom)

    def statut(self, compte: Utilisateur, statut: StatutUtilisateur) -> None:
        changer_de_profil(self.session, compte, statut, self.vente.id, self.acteur.id)

    def vendeur(self, vendeur: Vendeur) -> None:
        for lien in vendeur.liens:
            reste = vendeur.devenir == Devenir.locataire and lien.lot_id not in self.plan.loues
            apres = TypeLien.locataire if reste else lien.type_lien
            self.effet(
                NatureEffet.lien_vendeur,
                vendeur.compte.id,
                lien_id=lien.id,
                avant=valeur(lien.type_lien),
                apres=valeur(apres),
            )
            #  Éteint, jamais supprimé : c'est ce lien qui retient l'appariement de le recréer
            #  tant qu'un fichier du syndic porte encore ce nom.
            lien.type_lien, lien.actif = apres, reste
            self.session.add(lien)
        if vendeur.sans_lot and vendeur.devenir != Devenir.garde:
            self.statut(vendeur.compte, StatutUtilisateur.locataire)
        invalider_cache(vendeur.compte.id)

    def acheteurs(self) -> None:
        for _, compte in self.plan.acheteurs:
            if compte is None:
                continue
            if compte.statut == StatutUtilisateur.locataire:
                self.statut(compte, StatutUtilisateur.copropriétaire_résident)
            for lot_id in self.plan.lot_ids:
                poser_lien_coproprietaire(self.session, compte, lot_id, self.vente.id)

    def baux(self) -> None:
        """Le bail continue avec l'acheteur. Les notes du vendeur ne lui sont pas transmises."""
        nouveau = self.plan.nouveau_bailleur
        for bail in self.plan.baux:
            self.effet(NatureEffet.bail, bail.bailleur_id, bail_id=bail.id, note=bail.notes)
            bail.bailleur_id, bail.notes = nouveau.id if nouveau else None, None
            self.session.add(bail)
            tracer(self.session, bail, NatureGeste.vendu, self.acteur.id, le=self.le)
        for objet in self.plan.objets:
            if objet.notes:
                self.effet(NatureEffet.objet, objet_id=objet.id, note=objet.notes)
                objet.notes = None
                self.session.add(objet)

    def badges(self) -> None:
        """Le badge appartient au lot : il change de copropriétaire avec lui. Seul « en main »
        s'efface, et le récapitulatif dit au conseil qu'il est à récupérer."""
        for cle, objet, vendeur in self.plan.rendus:
            self.effet(NatureEffet.badge, vendeur.id, **{f"{cle}_id": objet.id})
            changer_de_main(self.session, TYPES_ACCES[cle], objet, None, self.acteur)
            sortir_du_stock(objet)  # sans lot, il est encore chez le vendeur
            objet.modifie_le = self.le  # l'annulation y lit que personne n'y a touché depuis
            self.session.add(objet)
        #  Sa fiche s'efface comme à toute reprise, et l'annulation ne la rend pas : la garder
        #  deux ans démentirait la durée que la politique annonce pour elle.
        for cle, objet in self.plan.badges_confies:
            self.effet(NatureEffet.badge, avant=CONFIE, **{f"{cle}_id": objet.id})
            reprendre(self.session, objet)
            changer_de_main(self.session, TYPES_ACCES[cle], objet, None, self.acteur)
            objet.modifie_le = self.le
            self.session.add(objet)

    def gestion(self) -> None:
        for mandat in self.plan.mandats:
            self.effet(
                NatureEffet.mandat,
                mandat.mandataire_id,
                mandat_id=mandat.id,
                date_avant=mandat.date_fin,
            )
            mandat.actif, mandat.date_fin = False, self.plan.date_vente
            self.session.add(mandat)
        des_vendeurs = set(
            self.session.exec(
                select(Delegation.id).where(
                    col(Delegation.mandant_id).in_([v.compte.id for v in self.plan.vendeurs])
                )
            ).all()
        )
        for acces in self.plan.acces:
            if acces.fin is False and acces.lien.delegation_id in des_vendeurs:
                #  Le conseil l'a dit : il ne tenait pas ce lot du vendeur.
                poser_titre(acces.lien, acces.lien.type_lien)
                self.session.add(acces.lien)
        for acces in self.plan.acces_changes:
            lien = acces.lien
            apres = TypeLien.locataire if acces.suit else lien.type_lien
            self.effet(
                NatureEffet.lien_vendeur,
                lien.user_id,
                lien_id=lien.id,
                avant=valeur(lien.type_lien),
                apres=valeur(apres),
            )
            lien.type_lien, lien.actif = apres, acces.suit
            self.session.add(lien)
            invalider_cache(lien.user_id)
        for commande in self.plan.commandes:
            self.effet(NatureEffet.commande, commande.user_id, commande_id=commande.id)
            commande.statut = StatutCommande.refusee
            commande.motif_refus = MOTIF_COMMANDE
            commande.traite_par_id, commande.traite_le = self.acteur.id, self.le
            self.session.add(commande)

    def delegations(self) -> None:
        """Après les acheteurs : l'aidant qui achète tient désormais ce lot de lui-même, et la
        révocation éteint les autres copies (`lots_delegues`)."""
        for delegation in self.plan.delegations:
            self.effet(
                NatureEffet.delegation,
                delegation.mandant_id,
                delegation_id=delegation.id,
                avant=valeur(delegation.statut),
            )
            revoquer(self.session, delegation, self.acteur.id, self.le)


def enregistrer(
    session: Session, saisie: VenteEnregistrement, acteur: Utilisateur
) -> tuple[Vente, Plan]:
    """La vente, et le plan qui vient d'être appliqué. Ne committe pas."""
    plan = preparer(session, saisie, verrouiller=True)
    if plan.blocages:
        raise HTTPException(409, "Cette vente ne peut pas s'enregistrer : relisez le récapitulatif")
    if plan.sans_reponse:
        raise HTTPException(422, "Il reste une question sans réponse : relisez le récapitulatif")
    if plan.empreinte != saisie.empreinte:
        raise HTTPException(409, "Ce lot a changé depuis le récapitulatif : relisez-le")
    ecriture = _Ecriture(session, plan, acteur, horloge.maintenant())
    ecriture.parties()
    ecriture.baux()
    ecriture.badges()
    ecriture.gestion()
    for vendeur in plan.vendeurs:
        ecriture.vendeur(vendeur)
    ecriture.acheteurs()
    session.flush()
    rejoindre_le_proprietaire(session)
    ecriture.delegations()
    #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
    journaliser_securite(
        "vente_enregistree",
        acteur_id=acteur.id,
        detail=f"vente {ecriture.vente.id} lots " + ",".join(str(i) for i in plan.lot_ids),
    )
    session.flush()
    return ecriture.vente, plan


__all__ = ["MOTIF_COMMANDE", "enregistrer"]
