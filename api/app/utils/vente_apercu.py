"""Le récapitulatif d'une vente, en phrases, dans la langue du lecteur (#4129).

Le conseil relit ici tout ce que le geste va faire, avant de l'enregistrer. Rien ne se décide
dans ce module : il dit le `Plan` de `vente_preparation`, que le geste applique.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlmodel import Session, col, select

from app.auth.deps import est_moderateur
from app.models.acces import PersonneExterieure
from app.models.copropriete import Lot
from app.models.core import StatutUtilisateur, TypeLien, UserLot, Utilisateur
from app.schemas_ventes import AccesADire, ApercuVente, BadgeAilleurs, Devenir, VendeurApercu
from app.utils.demandes_acces import demandeurs
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import nom_du_lot
from app.utils.messages_api import formuler, traduire
from app.utils.noms import nom_affiche
from app.utils.types_acces import libelle_type_acces
from app.utils.vente_avis import destinataires
from app.utils.vente_preparation import Plan, Vendeur

SECTION = "ventes"


def nom_de(compte: Utilisateur) -> str:
    return nom_affiche(compte.prenom, compte.nom)


def libelle_badge(cle: str, objet, langue: str) -> str:
    """« Télécommande T-1 »."""
    return f"{libelle_type_acces(cle, langue=langue)} {objet.code}"


class _Recit:
    """Un plan, et les noms que ses phrases emploient."""

    def __init__(self, session: Session, plan: Plan, langue: str):
        self.session, self.plan, self.langue = session, plan, langue
        self.noms_des_lots = {lot.id: nom_du_lot(lot, langue=langue) for lot in plan.lots}

    def liste(self, noms: Iterable[str]) -> str:
        return ", ".join(noms)

    def autres_lots(self, vendeur: Vendeur) -> list[str]:
        lots = self.session.exec(
            select(Lot).where(col(Lot.id).in_(vendeur.autres_lots)).order_by(Lot.numero)
        ).all()
        return [nom_du_lot(lot, langue=self.langue) for lot in lots]

    def acheteurs(self) -> list[str]:
        return [
            nom_de(compte) if compte else nom_affiche(saisi.prenom, saisi.nom)
            for saisi, compte in self.plan.acheteurs
        ]


def _les_lots(r: _Recit) -> list[str]:
    acheteurs = r.liste(r.acheteurs())
    phrases = []
    for lot in r.plan.lots:
        siens = [
            nom_de(v.compte) for v in r.plan.vendeurs if lot.id in {li.lot_id for li in v.liens}
        ]
        valeurs = {"lot": r.noms_des_lots[lot.id], "acheteurs": acheteurs}
        if siens:
            phrases.append(
                formuler(
                    "{lot} : de {vendeurs} à {acheteurs}.",
                    r.langue,
                    "ventes",
                    vendeurs=r.liste(siens),
                    **valeurs,
                )
            )
        else:
            phrases.append(formuler("{lot} : à {acheteurs}.", r.langue, "ventes", **valeurs))
    return phrases


def _les_acheteurs(r: _Recit) -> list[str]:
    phrases = []
    for saisi, compte in r.plan.acheteurs:
        if compte is None and saisi.prenom:
            phrases.append(
                formuler(
                    "{nom} n'a pas de compte : le lot lui reviendra à son inscription, sous ce "
                    "même nom et ce même prénom.",
                    r.langue,
                    "ventes",
                    nom=nom_affiche(saisi.prenom, saisi.nom),
                )
            )
        elif compte is None:
            phrases.append(
                formuler(
                    "{nom} n'a pas de compte : à l'inscription de son représentant, rattachez-lui "
                    "le lot vous-même.",
                    r.langue,
                    "ventes",
                    nom=nom_affiche(None, saisi.nom),
                )
            )
        elif compte.statut == StatutUtilisateur.locataire:
            phrases.append(
                formuler(
                    "{nom} passe de locataire à copropriétaire.",
                    r.langue,
                    "ventes",
                    nom=nom_de(compte),
                )
            )
    return phrases


def _le_locataire(r: _Recit, bail) -> str:
    if bail.locataire_id:
        compte = r.session.get(Utilisateur, bail.locataire_id)
        if compte:
            return nom_de(compte)
    return nom_affiche(bail.locataire_prenom, bail.locataire_nom)


def _les_baux(r: _Recit) -> list[str]:
    phrases = []
    rang = r.plan.bailleur
    for bail in r.plan.baux:
        valeurs = {"locataire": _le_locataire(r, bail), "lot": r.noms_des_lots[bail.lot_id]}
        if rang is None:
            phrases.append(
                formuler(
                    "Le bail de {locataire} ({lot}) continue, sans bailleur désigné.",
                    r.langue,
                    "ventes",
                    **valeurs,
                )
            )
        elif r.plan.nouveau_bailleur is None:
            phrases.append(
                formuler(
                    "Le bail de {locataire} ({lot}) continue ; {bailleur} le reprendra à son "
                    "inscription.",
                    r.langue,
                    "ventes",
                    bailleur=r.acheteurs()[rang],
                    **valeurs,
                )
            )
        else:
            phrases.append(
                formuler(
                    "Le bail de {locataire} ({lot}) continue ; {bailleur} en devient le bailleur.",
                    r.langue,
                    "ventes",
                    bailleur=r.acheteurs()[rang],
                    **valeurs,
                )
            )
    if any(b.notes for b in r.plan.baux) or any(o.notes for o in r.plan.objets):
        phrases.append(
            formuler(
                "Les notes du vendeur sur le bail ne sont pas montrées à l'acheteur.",
                r.langue,
                "ventes",
            )
        )
    return phrases


def _les_vendeurs(r: _Recit) -> list[str]:
    phrases = []
    for v in r.plan.vendeurs:
        if v.sans_lot and v.devenir == Devenir.parti:
            phrases.append(
                formuler(
                    "{nom} n'a plus de lot : son compte perd l'accès réservé aux copropriétaires.",
                    r.langue,
                    "ventes",
                    nom=nom_de(v.compte),
                )
            )
        elif v.devenir == Devenir.locataire:
            phrases.append(
                formuler(
                    "{nom} reste dans le lot comme locataire.",
                    r.langue,
                    "ventes",
                    nom=nom_de(v.compte),
                )
            )
    return phrases


def _confies(r: _Recit) -> list[tuple[str, Any, str]]:
    """`(clé du type, badge, la personne extérieure qui l'a en main)`."""
    confies = []
    for cle, objet in r.plan.badges_confies:
        personne = r.session.get(PersonneExterieure, objet.personne_exterieure_id)
        confies.append((cle, objet, f"{personne.nom} ({personne.fonction})"))
    return confies


def _la_gestion(r: _Recit) -> list[str]:
    phrases = []
    for mandat in r.plan.mandats:
        gestionnaire = r.session.get(Utilisateur, mandat.mandataire_id)
        phrases.append(
            formuler(
                "Le mandat de gestion de {nom} sur ce lot prend fin.",
                r.langue,
                "ventes",
                nom=nom_de(gestionnaire),
            )
        )
    dits = {m.mandataire_id for m in r.plan.mandats}
    for compte in {a.compte.id: a.compte for a in r.plan.acces_finis}.values():
        if compte.id not in dits:
            phrases.append(
                formuler(
                    "{nom} gérait ou aidait pour le vendeur : son accès au lot prend fin.",
                    r.langue,
                    "ventes",
                    nom=nom_de(compte),
                )
            )
    for cle, objet, nom in _confies(r):
        phrases.append(
            formuler(
                "{badge} est repris à {nom} : ses coordonnées s'effacent, et ne reviennent pas si "
                "la vente est annulée.",
                r.langue,
                "ventes",
                badge=libelle_badge(cle, objet, r.langue),
                nom=nom,
            )
        )
    par_id = {v.compte.id: v.compte for v in r.plan.vendeurs}
    for delegation in r.plan.delegations:
        phrases.append(
            formuler(
                "La délégation de {nom} à un proche prend fin.",
                r.langue,
                "ventes",
                nom=nom_de(par_id[delegation.mandant_id]),
            )
        )
    for commande in r.plan.commandes:
        phrases.append(
            formuler(
                "La demande de badge de {nom}, en attente, est refusée.",
                r.langue,
                "ventes",
                nom=demandeurs.nom(r.session, commande),
            )
        )
    return phrases


def _inchange(r: _Recit) -> list[str]:
    phrases = [
        formuler("Les badges et les télécommandes du lot restent au lot.", r.langue, "ventes"),
        formuler("Les tantièmes du lot ne changent pas.", r.langue, "ventes"),
    ]
    for v in r.plan.vendeurs:
        if v.autres_lots:
            phrases.append(
                formuler(
                    "{nom} garde : {lots}.",
                    r.langue,
                    "ventes",
                    nom=nom_de(v.compte),
                    lots=r.liste(r.autres_lots(v)),
                )
            )
    for acces in r.plan.acces:
        if acces.fin is False:
            phrases.append(
                formuler(
                    "{nom} garde son accès à : {lots}.",
                    r.langue,
                    "ventes",
                    nom=nom_de(acces.compte),
                    lots=r.noms_des_lots[acces.lien.lot_id],
                )
            )
        elif acces.suit:
            phrases.append(
                formuler(
                    "{nom} aide un vendeur resté locataire : son accès au lot continue.",
                    r.langue,
                    "ventes",
                    nom=nom_de(acces.compte),
                )
            )
    for bail in r.plan.baux_gardes:
        phrases.append(
            formuler(
                "Le bail de {locataire} ({lot}) garde son bailleur.",
                r.langue,
                "ventes",
                locataire=_le_locataire(r, bail),
                lot=r.noms_des_lots[bail.lot_id],
            )
        )
    for lien in r.session.exec(
        select(UserLot).where(
            col(UserLot.lot_id).in_(set(r.plan.lot_ids) - r.plan.loues),
            UserLot.type_lien == TypeLien.locataire,
            col(UserLot.actif).is_(True),
        )
    ).all():
        if lien.user_id in {c.id for _, c in r.plan.acheteurs if c}:
            continue
        phrases.append(
            formuler(
                "{nom} reste locataire du lot, sans bail enregistré.",
                r.langue,
                "ventes",
                nom=nom_de(r.session.get(Utilisateur, lien.user_id)),
            )
        )
    return phrases


def _avertissements(r: _Recit) -> list[str]:
    achetent = {c.id for _, c in r.plan.acheteurs if c}
    restent = {
        lot.id: [nom_de(c) for c in r.plan.restes[lot.id] if c.id not in achetent]
        for lot in r.plan.sans_vendeur
    }
    phrases = [
        formuler(
            "Aucun vendeur coché pour {lot} : {noms} en garde une part, à côté de l'acheteur.",
            r.langue,
            "ventes",
            lot=r.noms_des_lots[lot_id],
            noms=r.liste(noms),
        )
        for lot_id, noms in restent.items()
        if noms
    ]
    for v in r.plan.vendeurs:
        if not v.sans_lot:
            continue
        if v.devenir == Devenir.garde:
            phrases.append(
                formuler(
                    "{nom} n'a plus de lot et garde l'accès réservé aux copropriétaires.",
                    r.langue,
                    "ventes",
                    nom=nom_de(v.compte),
                )
            )
        if est_moderateur(v.compte):
            phrases.append(
                formuler(
                    "{nom} garde son rôle au conseil syndical ou à l'administration.",
                    r.langue,
                    "ventes",
                    nom=nom_de(v.compte),
                )
            )
    return phrases


def dire(session: Session, plan: Plan, langue: str = LANGUE_PAR_DEFAUT) -> ApercuVente:
    """Le récapitulatif servi à l'écran."""
    r = _Recit(session, plan, langue)
    return ApercuVente(
        blocages=[traduire(b, langue, SECTION)[0] for b in plan.blocages],
        avertissements=_avertissements(r),
        vendeurs=[
            VendeurApercu(
                compte_id=v.compte.id,
                nom=nom_de(v.compte),
                autres_lots=r.autres_lots(v),
                sans_lot=v.sans_lot,
                devenir=v.devenir,
            )
            for v in plan.vendeurs
        ],
        demander_bailleur=len(plan.acheteurs) > 1 and bool(plan.baux),
        acces_a_dire=[
            AccesADire(
                lien_id=a.lien.id,
                nom=nom_de(a.compte),
                lot=r.noms_des_lots[a.lien.lot_id],
                fin=a.fin,
            )
            for a in plan.acces
            if a.demande
        ],
        badges_ailleurs=[
            BadgeAilleurs(
                type_acces=cle,
                objet_id=objet.id,
                libelle=libelle_badge(cle, objet, langue),
                vendeur=nom_de(vendeur),
                rendu=plan.reponses.get((cle, objet.id)),
            )
            for cle, objet, vendeur in plan.badges_ailleurs
        ],
        changements=[
            *_les_lots(r),
            *_les_acheteurs(r),
            *_les_baux(r),
            *_les_vendeurs(r),
            *_la_gestion(r),
        ],
        inchange=_inchange(r),
        a_reprendre=[
            formuler(
                "{badge}, en main de {nom}",
                langue,
                "ventes",
                badge=libelle_badge(cle, objet, langue),
                nom=nom,
            )
            for cle, objet, nom in (
                *((c, o, nom_de(vendeur)) for c, o, vendeur in plan.rendus),
                *_confies(r),
            )
        ],
        prevenus=[nom_de(compte) for compte, _ in destinataires(session, plan)],
        pret=plan.pret,
        empreinte=plan.empreinte,
    )


__all__ = ["SECTION", "dire", "libelle_badge", "nom_de"]
