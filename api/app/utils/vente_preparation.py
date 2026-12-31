"""Ce qu'une vente va changer — lu, jamais écrit (#4129).

`preparer` sert deux fois : au récapitulatif que le conseil relit (`vente_apercu`) et au geste
(`vente_geste.enregistrer`). Les deux ne peuvent donc pas diverger, et `Plan.empreinte` dit si le
lot a changé entre les deux.

## Ce qui suit le lot, ce qui reste à la personne (décision de Philippe, 25/12/2026)

« Tout ce qui est rattaché aux lots est transféré au nouveau copropriétaire. » Les badges, les
baux en cours, les objets remis et les tantièmes tiennent au LOT : ils suivent d'eux-mêmes, ou
changent de bailleur. Restent à la personne : ses baux terminés, son compte, ses autres lots.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, RemiseObjet, StatutBail
from app.models.copropriete import Lot
from app.models.core import Mandat, StatutUtilisateur, UserLot, Utilisateur
from app.models.delegations import Delegation, StatutDelegation
from app.models.documents import Document
from app.models.validations import CommandeAcces, StatutCommande
from app.models.ventes import Vente, VenteLot
from app.schemas_ventes import AcheteurSaisi, Devenir, VenteSaisie
from app.utils import horloge
from app.utils.comptes import est_compte_ouvert
from app.utils.dates_fr import date_courte
from app.utils.demandes_acces import etapes
from app.utils.recuperer import ou_404
from app.utils.types_acces import TYPES_ACCES
from app.utils.valeurs import valeur
from app.utils.vente_depuis_fichier import est_nomme_en_entier
from app.utils.vente_liens import (
    COPROPRIETAIRES,
    AccesTiers,
    classer,
    faire_suivre,
    liens_ouverts,
)
from app.utils.ventes import Identite

#: Les profils qui achètent sans que le conseil ait d'abord à corriger leur compte.
_ACHETEURS_ADMIS = (
    StatutUtilisateur.copropriétaire_résident,
    StatutUtilisateur.copropriétaire_bailleur,
    StatutUtilisateur.locataire,
)

ACHETEUR_LOCATAIRE = "L'acheteur est le locataire de ce lot : terminez d'abord son bail."


@dataclass
class Vendeur:
    compte: Utilisateur
    #: Les liens que la vente éteint, et les lots qu'il garde.
    liens: list[UserLot]
    autres_lots: list[int]
    devenir: Devenir

    @property
    def sans_lot(self) -> bool:
        return not self.autres_lots


@dataclass
class Plan:
    lots: list[Lot]
    date_vente: date
    vendeurs: list[Vendeur] = field(default_factory=list)
    acheteurs: list[tuple[AcheteurSaisi, Optional[Utilisateur]]] = field(default_factory=list)
    bailleur: Optional[int] = None
    baux: list[LocationBail] = field(default_factory=list)
    #: Baux en cours du lot qui gardent leur bailleur : un copropriétaire resté.
    baux_gardes: list[LocationBail] = field(default_factory=list)
    objets: list[RemiseObjet] = field(default_factory=list)
    #: `(clé du type, badge, vendeur)` : ceux des lots vendus, puis ceux qui n'en sont pas.
    badges: list[tuple[str, Any, Utilisateur]] = field(default_factory=list)
    badges_ailleurs: list[tuple[str, Any, Utilisateur]] = field(default_factory=list)
    #: `(clé du type, badge)` : ceux qu'une personne extérieure a en main pour le vendeur.
    badges_confies: list[tuple[str, Any]] = field(default_factory=list)
    reponses: dict[tuple[str, int], bool] = field(default_factory=dict)
    mandats: list[Mandat] = field(default_factory=list)
    #: Les lots où un copropriétaire reste, et l'accès de qui gère ou aide (`vente_liens`).
    restes: dict[int, list[Utilisateur]] = field(default_factory=dict)
    acces: list[AccesTiers] = field(default_factory=list)
    commandes: list[CommandeAcces] = field(default_factory=list)
    #: Celles d'un vendeur qui s'en va sans plus aucun lot : son proche n'a plus rien à lire ici.
    delegations: list[Delegation] = field(default_factory=list)
    blocages: list[str] = field(default_factory=list)

    @property
    def lot_ids(self) -> list[int]:
        return [lot.id for lot in self.lots]

    @property
    def nouveau_bailleur(self) -> Optional[Utilisateur]:
        """Le COMPTE qui reprend les baux ; `None` s'il n'en a pas, ou si personne n'est désigné."""
        return self.acheteurs[self.bailleur][1] if self.bailleur is not None else None

    @property
    def acces_changes(self) -> list[AccesTiers]:
        """Ceux de qui gérait ou aidait pour le vendeur."""
        return [a for a in self.acces if a.fin]

    @property
    def acces_finis(self) -> list[AccesTiers]:
        return [a for a in self.acces_changes if not a.suit]

    @property
    def acces_gardes(self) -> set[tuple[int, int]]:
        """`(compte, lot)` de qui gère pour quelqu'un qui reste — un vendeur compris."""
        return {(a.compte.id, a.lien.lot_id) for a in self.acces if a.fin is False}

    @property
    def loues(self) -> set[int]:
        return {b.lot_id for b in (*self.baux, *self.baux_gardes)}

    def restes_locataires(self) -> dict[int, set[int]]:
        """`{lot sans bail: les vendeurs qui y restent comme locataires}`."""
        restent: dict[int, set[int]] = {}
        for v in self.vendeurs:
            if v.devenir == Devenir.locataire:
                for lien in v.liens:
                    if lien.lot_id not in self.loues:
                        restent.setdefault(lien.lot_id, set()).add(v.compte.id)
        return restent

    @property
    def sans_vendeur(self) -> list[Lot]:
        """Les lots dont personne d'inscrit ne vend sa part, et où un copropriétaire reste."""
        vendus = {lien.lot_id for v in self.vendeurs for lien in v.liens}
        return [lot for lot in self.lots if lot.id in self.restes and lot.id not in vendus]

    @property
    def sans_reponse(self) -> bool:
        return any(a.fin is None for a in self.acces) or any(
            (cle, objet.id) not in self.reponses for cle, objet, _ in self.badges_ailleurs
        )

    @property
    def rendus(self) -> list[tuple[str, Any, Utilisateur]]:
        """Les badges à récupérer : ceux des lots vendus, et ceux que le conseil a cochés."""
        return self.badges + [
            b for b in self.badges_ailleurs if self.reponses.get((b[0], b[1].id)) is True
        ]

    @property
    def pret(self) -> bool:
        return not self.blocages and not self.sans_reponse

    @property
    def empreinte(self) -> str:
        """Ce que la vente toucherait, et l'état de ce qu'elle touche."""
        faits = [
            sorted(self.lot_ids),
            self.date_vente.isoformat(),
            [
                (v.compte.id, valeur(v.compte.statut), v.devenir.value, sorted(v.autres_lots))
                + tuple(sorted(lien.id for lien in v.liens))
                for v in self.vendeurs
            ],
            [
                (s.nom, s.prenom, c.id if c else None, valeur(c.statut) if c else None)
                for s, c in self.acheteurs
            ],
            self.bailleur,
            sorted((b.id, b.bailleur_id or 0, valeur(b.statut)) for b in self.baux),
            sorted((b.id, b.bailleur_id or 0) for b in self.baux_gardes),
            sorted(o.id for o in self.objets),
            sorted((cle, o.id, v.id) for cle, o, v in self.badges),
            sorted((cle, o.id, v.id) for cle, o, v in self.badges_ailleurs),
            sorted((*cle, rendu) for cle, rendu in self.reponses.items()),
            sorted(m.id for m in self.mandats),
            sorted((a.lien.id, a.fin is True, a.suit) for a in self.acces),
            sorted((lot_id, *sorted(c.id for c in r)) for lot_id, r in self.restes.items()),
            sorted((cle, o.id, o.personne_exterieure_id) for cle, o in self.badges_confies),
            sorted(c.id for c in self.commandes),
            sorted(d.id for d in self.delegations),
        ]
        return hashlib.sha256(json.dumps(faits).encode()).hexdigest()


def _vendeurs(session: Session, plan: Plan, saisie: VenteSaisie) -> None:
    devenirs = {d.compte_id: d.devenir for d in saisie.devenirs}
    for compte_id in dict.fromkeys(saisie.vendeur_ids):
        compte = ou_404(session, Utilisateur, compte_id, "Vendeur")
        siens = [
            lien
            for lien, _ in liens_ouverts(session, COPROPRIETAIRES, UserLot.user_id == compte_id)
        ]
        vendus = [lien for lien in siens if lien.lot_id in plan.lot_ids]
        if not vendus:
            raise HTTPException(422, "Un vendeur n'est copropriétaire d'aucun de ces lots")
        autres = sorted({lien.lot_id for lien in siens} - set(plan.lot_ids))
        devenir = devenirs.get(compte_id, Devenir.parti)
        plan.vendeurs.append(Vendeur(compte, vendus, autres, devenir))


def compte_refuse(compte: Utilisateur) -> Optional[str]:
    """Pourquoi ce compte ne peut pas acheter, ou `None`."""
    if not est_compte_ouvert(compte):
        return "Le compte de l'acheteur n'est pas ouvert : validez-le d'abord."
    if compte.statut not in _ACHETEURS_ADMIS:
        return (
            "Le profil de l'acheteur n'est ni copropriétaire ni locataire : "
            "corrigez d'abord son compte."
        )
    return None


def _acheteurs(session: Session, plan: Plan, saisie: VenteSaisie) -> None:
    vus: set[int] = set()
    for saisi in saisie.acheteurs:
        if saisi.compte_id is None:
            plan.acheteurs.append((saisi, None))
            continue
        compte = ou_404(session, Utilisateur, saisi.compte_id, "Acheteur")
        if compte.id in vus:
            raise HTTPException(422, "Le même acheteur est saisi deux fois")
        vus.add(compte.id)
        plan.acheteurs.append((saisi, compte))
        if motif := compte_refuse(compte):
            plan.blocages.append(motif)
        if compte.id in {v.compte.id for v in plan.vendeurs}:
            plan.blocages.append("La même personne ne peut pas vendre et acheter.")
    plan.bailleur = 0 if len(plan.acheteurs) == 1 else saisie.bailleur


def _bloquer(session: Session, plan: Plan) -> None:
    if plan.date_vente > horloge.aujourd_hui():
        plan.blocages.append("La vente s'enregistre le jour de la signature, ou après.")
    recente = session.exec(
        select(Vente.date_vente)
        .join(VenteLot, col(VenteLot.vente_id) == Vente.id)
        .where(col(VenteLot.lot_id).in_(plan.lot_ids), col(Vente.annulee_le).is_(None))
        .order_by(col(Vente.date_vente).desc())
    ).first()
    if recente and recente > plan.date_vente:
        plan.blocages.append(
            f"Une vente du {date_courte(recente)} est déjà enregistrée sur un de ces lots."
        )
    #  Aucun écran ne réserve un document à un lot. S'il en existe un, l'acheteur le lirait.
    reserves = session.exec(
        select(Document.titre).where(
            Document.perimetre == "lot", col(Document.lot_id).in_(plan.lot_ids)
        )
    ).all()
    for titre in reserves:
        plan.blocages.append(
            f"Le document « {titre} » est réservé à ce lot : l'acheteur le lirait. "
            "Retirez-le d'abord."
        )


def _baux(session: Session, plan: Plan, vendeurs: set[int]) -> None:
    finis = {(a.compte.id, a.lien.lot_id) for a in plan.acces_finis}
    for bail in session.exec(
        select(LocationBail)
        .where(
            col(LocationBail.lot_id).in_(plan.lot_ids), LocationBail.statut != StatutBail.termine
        )
        .order_by(col(LocationBail.id))
    ).all():
        sans_bailleur = bail.bailleur_id is None and bail.lot_id not in plan.restes
        if bail.locataire_id and bail.locataire_id in {c.id for _, c in plan.acheteurs if c}:
            plan.blocages.append(ACHETEUR_LOCATAIRE)
        #  Un gestionnaire peut avoir enregistré le bail à son nom.
        geres = (bail.bailleur_id, bail.lot_id) in finis
        change = bail.bailleur_id in vendeurs or geres or sans_bailleur
        (plan.baux if change else plan.baux_gardes).append(bail)
    if plan.baux:
        plan.objets = list(
            session.exec(
                select(RemiseObjet).where(col(RemiseObjet.bail_id).in_([b.id for b in plan.baux]))
            ).all()
        )


def _badges(session: Session, plan: Plan, saisie: VenteSaisie) -> None:
    par_id = {v.compte.id: v for v in plan.vendeurs}
    restent = plan.restes_locataires()
    for cle, type_acces in TYPES_ACCES.items():
        modele = type_acces.modele
        for objet in session.exec(
            select(modele).where(col(modele.user_id).in_(par_id)).order_by(modele.id)
        ).all():
            vendeur = par_id[objet.user_id]
            if (objet.user_id, objet.lot_id) in plan.acces_gardes:
                continue
            if objet.lot_id in plan.lot_ids:
                #  Resté locataire du lot, il garde ses badges en main.
                if objet.user_id not in restent.get(objet.lot_id, ()):
                    plan.badges.append((cle, objet, vendeur.compte))
            elif objet.lot_id is None or objet.lot_id not in vendeur.autres_lots:
                plan.badges_ailleurs.append((cle, objet, vendeur.compte))
        #  Le badge du lot que le gestionnaire ou l'aidant avait en main n'est plus à lui non plus.
        for acces in plan.acces_finis:
            if acces.compte.id in par_id:
                continue  # il vend un autre de ces lots : les siens sont déjà comptés
            siens = select(modele).where(
                modele.user_id == acces.compte.id, modele.lot_id == acces.lien.lot_id
            )
            for objet in session.exec(siens.order_by(modele.id)).all():
                plan.badges.append((cle, objet, acces.compte))
    connus = {(cle, objet.id) for cle, objet, _ in plan.badges_ailleurs}
    plan.reponses = {
        (r.type_acces, r.objet_id): r.rendu
        for r in saisie.badges
        if (r.type_acces, r.objet_id) in connus
    }


def _badges_confies(session: Session, plan: Plan) -> None:
    """La personne extérieure à qui un badge du lot est confié ne concerne pas l'acheteur : sa
    fonction peut dire l'état de santé du vendeur. Un copropriétaire resté la garde, et le vendeur
    resté locataire aussi : elle vient toujours chez eux."""
    restes = set(plan.restes) | set(plan.restes_locataires())
    for cle, type_acces in TYPES_ACCES.items():
        modele = type_acces.modele
        for objet in session.exec(
            select(modele)
            .where(
                col(modele.lot_id).in_(set(plan.lot_ids) - restes),
                col(modele.personne_exterieure_id).is_not(None),
            )
            .order_by(modele.id)
        ).all():
            plan.badges_confies.append((cle, objet))


def _d_un_vendeur_sans_compte(plan: Plan, commande: CommandeAcces) -> bool:
    """Seul le fichier des lots dit que le demandeur possède ce lot (`demandes_acces.demandeurs`) :
    vendu, il n'est plus à lui. Ni celle d'un locataire, dont le bail continue, ni celle d'un lot où
    un inscrit reste, ni celle de l'acheteur, quand le fichier le nomme avant la vente."""
    return (
        commande.sans_compte
        and commande.bail_id is None
        and commande.lot_id not in plan.restes
        and not any(
            est_nomme_en_entier(commande.demandeur_nom, compte or Identite(saisi.nom, saisi.prenom))
            for saisi, compte in plan.acheteurs
        )
    )


def _gestion(session: Session, plan: Plan, vendeurs: set[int]) -> None:
    plan.mandats = list(
        session.exec(
            select(Mandat).where(
                col(Mandat.lot_id).in_(plan.lot_ids),
                col(Mandat.bailleur_id).in_(vendeurs),
                col(Mandat.actif).is_(True),
            )
        ).all()
    )
    partis = {v.compte.id for v in plan.vendeurs if v.devenir != Devenir.locataire}
    finis = {(a.compte.id, a.lien.lot_id) for a in plan.acces_finis}
    demandes = session.exec(
        select(CommandeAcces).where(
            col(CommandeAcces.lot_id).in_(plan.lot_ids),
            CommandeAcces.statut == StatutCommande.en_attente,
        )
    ).all()
    #  Un badge déjà posé n'est plus une demande à refuser (#4370) : il reste à remettre et à
    #  facturer au vendeur (`demandes_acces.facturation.payeur`).
    faites = etapes.faites(session, [c.id for c in demandes])
    plan.commandes = [
        c
        for c in demandes
        if (
            c.user_id in partis
            or (c.user_id, c.lot_id) in finis
            or _d_un_vendeur_sans_compte(plan, c)
        )
        and (c.user_id, c.lot_id) not in plan.acces_gardes
        and not etapes.affectee(faites[c.id])
    ]


def _delegations(session: Session, plan: Plan) -> None:
    sans_rien = {v.compte.id for v in plan.vendeurs if v.sans_lot and v.devenir == Devenir.parti}
    plan.delegations = list(
        session.exec(
            select(Delegation).where(
                col(Delegation.mandant_id).in_(sans_rien),
                col(Delegation.statut).in_([StatutDelegation.en_attente, StatutDelegation.active]),
            )
        ).all()
    )


def preparer(session: Session, saisie: VenteSaisie, *, verrouiller: bool = False) -> Plan:
    """Tout ce que cette vente changerait. `verrouiller` : le geste retient les lots, pour que
    deux conseillers n'enregistrent pas la même vente."""
    ids = sorted(set(saisie.lot_ids))
    if verrouiller:
        session.exec(select(Lot.id).where(col(Lot.id).in_(ids)).order_by(Lot.id).with_for_update())
    plan = Plan(
        lots=[ou_404(session, Lot, lot_id, "Lot") for lot_id in ids], date_vente=saisie.date_vente
    )
    _vendeurs(session, plan, saisie)
    vendeurs = {v.compte.id for v in plan.vendeurs}
    _acheteurs(session, plan, saisie)
    plan.restes, plan.acces = classer(
        session,
        plan.lot_ids,
        [v.compte for v in plan.vendeurs],
        {c.id for _, c in plan.acheteurs if c},
        {r.lien_id: r.fin for r in saisie.acces},
    )
    _bloquer(session, plan)
    _baux(session, plan, vendeurs)
    faire_suivre(plan.acces, plan.restes_locataires())
    _badges(session, plan, saisie)
    _badges_confies(session, plan)
    _gestion(session, plan, vendeurs)
    _delegations(session, plan)
    plan.blocages = list(dict.fromkeys(plan.blocages))
    return plan


__all__ = ["Plan", "Vendeur", "preparer"]
