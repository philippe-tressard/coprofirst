"""Ce que l'écran du conseil lit d'une demande de badge, et ce que le demandeur en suit (#4370).

La liste ne lit rien par ligne (#1838) ; le détail rend tout ce que les étapes demandent, d'une
seule lecture : l'écran n'a aucune règle à recalculer.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Iterable, Optional

from sqlmodel import Session, col, select

from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.models.validations import CommandeAcces, StatutCommande
from app.schemas_communs import liste_depuis_json
from app.utils import horloge, messages_api
from app.utils.acces_gestes import _acces_json
from app.utils.batiment_du_lot import situations
from app.utils.demandes_acces import (
    badges,
    conservation,
    envoi,
    etapes,
    facturation,
    recap,
    reglages,
    stock,
)
from app.utils.demandes_acces.schemas import (
    BadgeConnu,
    DemandeDetail,
    DemandeLigne,
    EtapeFaite,
    Remettant,
)
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.lecture import lire_objet
from app.utils.libelles_lot import nom_du_lot
from app.utils.noms import nom_affiche
from app.utils.perimetres import perimetre_label_json
from app.utils.recuperer import precharger
from app.utils.types_acces import TYPES_ACCES, libelle_type_acces
from app.utils.valeurs import valeur

#: Une demande close reste dans la liste du conseil un an : le temps que ses noms y restent.
CLOSES_VISIBLES_JOURS = 365


def _nom(compte: Optional[Utilisateur]) -> Optional[str]:
    return nom_affiche(compte.prenom, compte.nom) if compte else None


def _epuisees(session: Session) -> set[stock.Cle]:
    """Les lignes de stock où plus aucun badge n'est libre."""
    lignes = stock.lignes(session, langue=LANGUE_PAR_DEFAUT)
    return {
        (li.type_acces, li.batiment_id) for li in lignes if not li.sans_batiment and not li.libres
    }


def lister(session: Session, *, closes: bool, langue: str) -> list[DemandeLigne]:
    """Les demandes à traiter, les plus anciennes d'abord ; ou les closes, les dernières d'abord."""
    requete = select(CommandeAcces)
    if closes:
        depuis = horloge.maintenant() - timedelta(days=CLOSES_VISIBLES_JOURS)
        requete = requete.where(
            CommandeAcces.statut != StatutCommande.en_attente,
            col(CommandeAcces.traite_le) >= depuis,
        ).order_by(col(CommandeAcces.traite_le).desc(), col(CommandeAcces.id).desc())
    else:
        requete = requete.where(CommandeAcces.statut == StatutCommande.en_attente).order_by(
            CommandeAcces.cree_le, CommandeAcces.id
        )
    return _lignes(session, list(session.exec(requete).all()), langue)


def _lignes(session: Session, commandes: list[CommandeAcces], langue: str) -> list[DemandeLigne]:
    if not commandes:
        return []
    #  Gardées le temps de la lecture : la session ne retient ses lignes que faiblement.
    comptes = {u.id: u for u in precharger(session, Utilisateur, {c.user_id for c in commandes})}
    lots = {lot.id: lot for lot in precharger(session, Lot, {c.lot_id for c in commandes})}
    situes = situations(session, lots.values(), langue)
    faites = etapes.faites(session, [c.id for c in commandes])
    batiments = stock.batiments_du_stock(session, reglages.lire(session))
    epuisees = _epuisees(session)
    sortie = []
    for commande in commandes:
        lot = lots.get(commande.lot_id)
        etape, rang, total = etapes.avancement(commande, faites[commande.id])
        attend = (
            etape == etapes.STOCK and stock.cle_du_lot(lot, commande.type, batiments) in epuisees
        )
        sortie.append(
            lire_objet(
                DemandeLigne,
                commande,
                type_libelle=libelle_type_acces(commande.type, langue),
                commentaire=commande.motif,
                demandeur_nom=_nom(comptes.get(commande.user_id)) or commande.demandeur_nom or "?",
                sans_compte=commande.sans_compte,
                lot=nom_du_lot(lot, langue) if lot else "?",
                batiment_situation=situes.get(commande.lot_id),
                etape=etape,
                rang=rang,
                total=total,
                en_attente_de_stock=attend,
            )
        )
    return sortie


def _badges_connus(
    session: Session, trouves: Iterable[tuple[str, object]], langue: str
) -> list[BadgeConnu]:
    trouves = list(trouves)
    lots = {lot.id: lot for lot in precharger(session, Lot, {o.lot_id for _, o in trouves})}
    return [
        BadgeConnu(
            id=o.id,
            type=type_cle,
            type_libelle=libelle_type_acces(type_cle, langue),
            code=o.code,
            statut=str(valeur(o.statut)),
            statut_libelle=badges.libelle_statut_acces(o.statut, langue),
            lot=nom_du_lot(lots[o.lot_id], langue) if o.lot_id in lots else None,
        )
        for type_cle, o in trouves
    ]


def detail(session: Session, commande: CommandeAcces, langue: str) -> DemandeDetail:
    [ligne] = _lignes(session, [commande], langue)
    type_acces = TYPES_ACCES[commande.type]
    regles = reglages.lire(session)
    deja = etapes.faites(session, [commande.id])[commande.id]
    acteurs = {
        u.id: u
        for u in precharger(
            session, Utilisateur, {e.fait_par_id for e in deja.values()} | {commande.traite_par_id}
        )
    }
    lot = session.get(Lot, commande.lot_id)
    cle = stock.cle_du_lot(lot, commande.type, stock.batiments_du_stock(session, regles))
    ou_se_servir = next(
        (
            li
            for li in stock.lignes(session, langue=langue, reglages=regles)
            if (li.type_acces, li.batiment_id) == cle and not li.sans_batiment
        ),
        None,
    )
    anciens = precharger(
        session, type_acces.modele, map(int, liste_depuis_json(commande.anciens_objets))
    )
    qui = facturation.payeur(session, commande)
    ouverts = _acces_json(session, type_acces, None, commande.lot_id, commande.user_id)

    motif = envoi.impossible(session)
    site = reglages.site_affiche(regles.site[commande.type])

    def quand(etape: str):
        return deja[etape].fait_le if etape in deja else None

    def qui_a_fait(etape: str):
        return _nom(acteurs.get(deja[etape].fait_par_id)) if etape in deja else None

    return lire_objet(
        DemandeDetail,
        commande,
        **{nom: getattr(ligne, nom) for nom in DemandeLigne.model_fields},
        user_id=commande.user_id or 0,
        saisie_le=quand(etapes.SAISIE),
        saisie_par=qui_a_fait(etapes.SAISIE),
        traite_par=_nom(acteurs.get(commande.traite_par_id)),
        etapes=[
            EtapeFaite(
                cle=e,
                fait_le=quand(e),
                fait_par=qui_a_fait(e),
            )
            for e in etapes.etapes_de(commande)
        ],
        peut_refuser=commande.statut == StatutCommande.en_attente and not etapes.affectee(deja),
        peut_effacer=conservation.effacable(commande, deja),
        badges=_badges_connus(session, badges.connus(session, commande), langue),
        liste_envoyee_le=quand(etapes.LISTE_ENVOYEE),
        liste_verifiee_le=quand(etapes.LISTE_VERIFIEE),
        remplacables=_badges_connus(
            session, [(commande.type, o) for o in badges.remplacables(session, commande)], langue
        ),
        anciens=_badges_connus(session, [(commande.type, o) for o in anciens], langue),
        disponibles=stock.disponibles(session, commande, regles),
        stock_libelle=ou_se_servir.libelle if ou_se_servir else ligne.type_libelle,
        stock_compte=bool(ou_se_servir and ou_se_servir.compte),
        codes=stock.codes_pris(commande),
        ouvre=perimetre_label_json(ouverts, langue=langue),
        site=site.nom,
        site_url=site.url,
        locataire=qui.locataire,
        proprietaire_nom=qui.nom,
        remettants=[
            Remettant(id=m.id, nom=nom_affiche(m.prenom, m.nom))
            for m in membres_cs_ou_admin(session)
        ],
        montant_propose_centimes=facturation.montant_propose(commande, regles),
        recap_a=[nom_affiche(c.prenom, c.nom) for c in recap.destinataires(session, commande)],
        envoi_impossible=messages_api.traduire(motif, langue)[0] if motif else None,
    )


__all__ = ["CLOSES_VISIBLES_JOURS", "detail", "lister"]
