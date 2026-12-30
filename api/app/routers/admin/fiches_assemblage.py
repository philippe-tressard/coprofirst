"""L'assemblage de la fiche d'une personne et de celle d'un lot (#3780) — écrit UNE fois.

La route JSON et l'export PDF lisent `fiche_personne` et `fiche_lot` : le PDF ne
réassemble rien, il rend ce que l'écran a reçu. Chaque section compose une lecture qui
existait (`lot_read`, `BailOut`, `acces_admin_out`, `lire_delegation`) ; ce module ne
décide que de ce qui ENTRE dans la fiche.

Ce qui n'y entre pas par règle :

- une affaire que le lecteur ne peut pas lire (`visibility.ticket_visible`) ;
- un document que son profil d'accès lui ferme (`visibility.document_visible`) ;
- un compte technique, pour qui n'est pas administrateur (`comptes.est_compte_technique`) ;
- le SENS d'un vote : la participation dit quels sondages, sans lire une option
  (`fiches_participation`).
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import or_
from sqlmodel import Session, select

from app.auth.appartenance import est_bailleur_du_bail
from app.auth.operateur import roles_effectifs
from app.models.bailleur import LocationBail
from app.models.copropriete import Batiment, Lot
from app.models.core import Mandat, RoleUtilisateur, Ticket, TypeLien, UserLot, Utilisateur
from app.models.delegations import Delegation
from app.models.documents import Document
from app.models.validations import (
    CommandeAcces,
    DemandeModificationProfil,
    StatutCommande,
    StatutDemandeProfil,
)
from app.routers.admin.fiches_annuaire import FICHIER, Annuaire, reference_du_fichier
from app.routers.admin.fiches_lecture import (
    TYPES,
    Nommeur,
    Verifications,
    acces_fiche,
    affaires_fiche,
    baux_fiche,
    mandats_fiche,
)
from app.routers.admin.fiches_participation import participation
from app.routers.admin.fiches_schemas import (
    CommandeFiche,
    CompteFiche,
    DelegationFiche,
    DocumentFiche,
    FicheLot,
    FichePersonne,
    LotDeLaPersonne,
    PersonneLiee,
)
from app.routers.admin.fiches_soi_schemas import MaFiche
from app.routers.delegations import lire_delegation
from app.routers.lots import lot_read
from app.utils.acces_constats import cle_de_lot
from app.utils.batiments import libelle_batiment
from app.utils.baux_en_cours import clause_en_place
from app.utils.communaute import ban_en_cours, fin_du_ban
from app.utils.comptes import est_compte_technique
from app.utils.demandes_acces import etapes
from app.utils.etages import etage_label
from app.utils.lecture import lire_objet
from app.utils.lecture_lots import designations
from app.utils.libelles_fiche import (
    libelle_lien,
    libelle_statut_delegation,
)
from app.utils.libelles_lot import nom_du_lot
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.lots_rattaches import rattachements_du_compte
from app.utils.noms import cle_de_classement, nom_du_fichier_affiche
from app.utils.porteurs_acces import acces_de
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.roles_libelles import libelle_role, libelle_statut
from app.utils.types_acces import libelle_type_acces
from app.utils.valeurs import valeur
from app.utils.vente_fiche import ventes_du_lot
from app.utils.ventes import dernieres_ventes
from app.utils.visibility import document_visible


def compte_fiche(session: Session, compte: Utilisateur, langue: str) -> CompteFiche:
    """Le compte, par sa liste ÉCRITE de champs (`CompteFiche`)."""
    roles = roles_effectifs(compte)
    batiment = session.get(Batiment, compte.batiment_id) if compte.batiment_id else None
    exclusion = ban_en_cours(compte)
    return lire_objet(
        CompteFiche,
        compte,
        statut=str(valeur(compte.statut)),
        statut_libelle=libelle_statut(compte.statut, langue),
        roles=[str(valeur(r)) for r in roles],
        roles_libelles=[libelle_role(r, langue) for r in roles],
        batiment_nom=libelle_batiment(batiment, langue) if batiment else None,
        etage_libelle=etage_label(compte.etage, langue=langue),
        communaute_exclusion=exclusion,
        communaute_exclu_jusqu_au=fin_du_ban(compte),
    )


def _commandes(nommeur: Nommeur, user_id: int) -> list[CommandeFiche]:
    """Les commandes de badge ou de télécommande que le conseil n'a pas encore traitées."""
    commandes = nommeur.session.exec(
        select(CommandeAcces)
        .where(CommandeAcces.user_id == user_id, CommandeAcces.statut == StatutCommande.en_attente)
        .order_by(CommandeAcces.cree_le)
    ).all()
    nommeur.precharger(lots=[c.lot_id for c in commandes])
    faites = etapes.faites(nommeur.session, [c.id for c in commandes])
    sortie = []
    for c in commandes:
        etape, rang, total = etapes.avancement(c, faites[c.id])
        sortie.append(
            lire_objet(
                CommandeFiche,
                c,
                type_libelle=libelle_type_acces(c.type, nommeur.langue),
                lot_nom=nommeur.lot(c.lot_id),
                etape=etape,
                rang=rang,
                total=total,
            )
        )
    return sortie


def _baux_en_cours(session: Session, lot_ids: list[int]) -> dict[int, LocationBail]:
    """Le bail en place de chaque lot — le plus récent s'il y en a deux ; jamais celui d'un
    arrivant qui attend un départ (`utils/baux_en_cours`, #4132)."""
    baux = session.exec(
        select(LocationBail)
        .where(LocationBail.lot_id.in_(lot_ids), clause_en_place())  # type: ignore[attr-defined]
        .order_by(LocationBail.date_entree.nulls_first(), LocationBail.id)  # type: ignore[union-attr]
    ).all()
    return {bail.lot_id: bail for bail in baux}


def _autres_lots(nommeur: Nommeur, lot: Lot, comptes: list[int]) -> dict[int, list[str]]:
    """Les AUTRES lots de chacun de ces comptes, nommés — ce que la fiche d'un lot dit de
    ses personnes (« possède aussi… »), lu en une requête pour toutes."""
    liens = nommeur.session.exec(
        select(UserLot.user_id, UserLot.lot_id).where(
            UserLot.user_id.in_(comptes),  # type: ignore[attr-defined]
            UserLot.lot_id != lot.id,
            UserLot.actif == True,  # noqa: E712
        )
    ).all()
    nommeur.precharger(lots=[lot_id for _, lot_id in liens])
    par_compte: dict[int, dict[int, Lot]] = {}
    for user_id, lot_id in liens:
        if autre := nommeur.session.get(Lot, lot_id):
            par_compte.setdefault(user_id, {})[lot_id] = autre
    return {
        user_id: [
            nom_du_lot(autre, nommeur.langue)
            for autre in sorted(lots.values(), key=lambda x: cle_de_lot(x.numero))
        ]
        for user_id, lots in par_compte.items()
    }


def _coproprietaires(nommeur: Nommeur, lot_ids: list[int]) -> dict[int, list[PersonneLiee]]:
    """À qui sont ces lots : les comptes d'un lien actif de nature copropriétaire, classés par
    nom ; à défaut, le nom que porte le fichier des lots — sinon il redirait, sous une autre
    graphie, quelqu'un déjà nommé. Lu en une requête pour tous les lots, et écrit une fois
    pour les deux fiches."""
    if not lot_ids:
        return {}
    session = nommeur.session
    lignes = session.exec(
        select(UserLot, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(UserLot.lot_id.in_(lot_ids), UserLot.actif == True)  # type: ignore[attr-defined]  # noqa: E712
    ).all()
    par_lot: dict[int, dict[int, tuple[tuple, PersonneLiee]]] = {}
    for lien, compte in lignes:
        type_lien = str(valeur(lien.type_lien))
        if type_lien not in TYPES_COPROPRIETAIRES or (
            est_compte_technique(compte) and not nommeur.par_admin
        ):
            continue
        par_lot.setdefault(lien.lot_id, {})[compte.id] = (
            cle_de_classement(compte.prenom, compte.nom),
            nommeur.compte(compte.id, type_lien),
        )
    resultat = {
        lot_id: [p for _, p in sorted(comptes.values(), key=lambda x: x[0])]
        for lot_id, comptes in par_lot.items()
    }
    if sans_compte := [lot_id for lot_id in lot_ids if lot_id not in resultat]:
        fichier = nom_du_fichier_par_lot(session)
        vendus = dernieres_ventes(session) if nommeur.de_soi else {}
        for lot_id in sans_compte:
            if lot_id not in vendus and (cellule := fichier.get(lot_id)):
                resultat[lot_id] = [
                    nommeur.sans_compte(
                        nom_du_fichier_affiche(cellule),
                        "propriétaire",
                        FICHIER,
                        reference_du_fichier(lot_id),
                    )
                ]
    return resultat


def _occupants(nommeur: Nommeur, lot_ids: list[int]) -> dict[int, list[PersonneLiee]]:
    """Qui occupe ces lots en location : le locataire du bail en cours, puis les comptes d'un
    lien « locataire » actif, classés par nom — chacun une fois. Le conjoint du titulaire du
    bail n'est connu que par son lien (23/12/2026)."""
    if not lot_ids:
        return {}
    baux = _baux_en_cours(nommeur.session, lot_ids)
    nommeur.precharger(comptes=[b.locataire_id for b in baux.values()])
    resultat = {lot_id: [nommeur.locataire(bail)] for lot_id, bail in baux.items()}
    lignes = nommeur.session.exec(
        select(UserLot.lot_id, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(
            UserLot.lot_id.in_(lot_ids),  # type: ignore[attr-defined]
            UserLot.actif == True,  # noqa: E712
            UserLot.type_lien == TypeLien.locataire,
        )
    ).all()
    for lot_id, compte in sorted(lignes, key=lambda x: cle_de_classement(x[1].prenom, x[1].nom)):
        if est_compte_technique(compte) and not nommeur.par_admin:
            continue
        occupants = resultat.setdefault(lot_id, [])
        if compte.id not in {p.id for p in occupants}:
            occupants.append(nommeur.compte(compte.id, "locataire"))
    return resultat


def lots_de_la_personne(
    nommeur: Nommeur,
    liens: list[tuple[Lot, str, str]],
    lues: dict,
    est_elle: Callable[[PersonneLiee], bool],
) -> list[LotDeLaPersonne]:
    """Les lots d'une personne — `(lot, code du lien, le même en clair)` —, chacun avec qui
    l'occupe et à qui il est : une écriture pour la personne inscrite et la sans-compte."""
    langue, ids = nommeur.langue, [lot.id for lot, *_ in liens]
    occupants = _occupants(nommeur, ids)
    #  À qui est chaque lot — sauf s'il n'est qu'à elle : la fiche ne le lui redit pas. À deux,
    #  elle les nomme TOUS LES DEUX : le conjoint inscrit n'est connu que par son lien.
    proprietaires = {
        lot_id: personnes
        for lot_id, personnes in _coproprietaires(nommeur, ids).items()
        if not all(est_elle(p) for p in personnes)
    }
    return [
        LotDeLaPersonne(
            **lot_read(lot, lues[lot.id], langue=langue).model_dump(),
            type_lien_libelle=libelle,
            occupants=occupants.get(lot.id, []),
            coproprietaires=proprietaires.get(lot.id, []),
        ).model_copy(update={"type_lien": type_lien})
        for lot, type_lien, libelle in liens
    ]


def _dossier(
    nommeur: Nommeur, compte: Utilisateur, lecteur: Utilisateur, rattachements: list, lues: dict
) -> dict:
    """Les sections communes à la fiche que lit le conseil et à celle que la personne lit
    d'elle-même : tout, sauf ses badges et « À vérifier »."""
    session, langue = nommeur.session, nommeur.langue
    liens = [(lot, str(valeur(lien.type_lien))) for lot, lien in rattachements]
    lots = lots_de_la_personne(
        nommeur,
        [(lot, type_lien, libelle_lien(type_lien, langue)) for lot, type_lien in liens],
        lues,
        lambda p: p.id == compte.id,
    )
    baux = session.exec(
        select(LocationBail).where(
            or_(LocationBail.locataire_id == compte.id, LocationBail.bailleur_id == compte.id)
        )
    ).all()
    mandats = session.exec(
        select(Mandat).where(
            or_(Mandat.mandataire_id == compte.id, Mandat.bailleur_id == compte.id)
        )
    ).all()
    delegations = session.exec(
        select(Delegation)
        .where(or_(Delegation.mandant_id == compte.id, Delegation.aidant_id == compte.id))
        .order_by(Delegation.id.desc())  # type: ignore[union-attr]
    ).all()
    nommeur.precharger(comptes=[i for d in delegations for i in (d.mandant_id, d.aidant_id)])
    tickets = session.exec(
        select(Ticket).where(
            or_(Ticket.auteur_id == compte.id, Ticket.saisi_pour_user_id == compte.id)
        )
    ).all()
    demande = session.exec(
        select(DemandeModificationProfil.id).where(
            DemandeModificationProfil.utilisateur_id == compte.id,
            DemandeModificationProfil.statut_demande == StatutDemandeProfil.en_attente,
        )
    ).first()
    return dict(
        compte=compte_fiche(session, compte, langue),
        lots=lots,
        baux=baux_fiche(nommeur, baux),
        mandats=mandats_fiche(nommeur, mandats),
        delegations=[
            DelegationFiche(
                **lire_delegation(d, session, lecteur).model_dump(),
                statut_libelle=libelle_statut_delegation(d.statut, langue),
            )
            for d in delegations
        ],
        affaires=affaires_fiche(nommeur, tickets, lecteur),
        participation=participation(session, compte.id),
        commandes=_commandes(nommeur, compte.id),
        demande_profil_en_attente=demande is not None,
    )


def fiche_personne(
    session: Session, compte: Utilisateur, lecteur: Utilisateur, langue: str
) -> FichePersonne:
    """Tout ce que l'application sait de cette personne, dans l'ordre de ses sections."""
    nommeur = Nommeur(session, langue, lecteur)
    verifications = Verifications(session, langue)
    rattachements = rattachements_du_compte(session, compte.id)
    lues = designations(session, [lot for lot, _ in rattachements], lambda _lot: True, langue)
    return FichePersonne(
        **_dossier(nommeur, compte, lecteur, rattachements, lues),
        acces=acces_fiche(nommeur, verifications.objets_de(compte.id)),
        a_verifier=verifications.de_la_personne(
            compte, {lot.id: lues[lot.id].alertes for lot, _ in rattachements if lot.id in lues}
        ),
    )


def fiche_de_soi(session: Session, compte: Utilisateur, langue: str) -> MaFiche:
    """Le même dossier, lu par la personne elle-même (#4026) : `MaFiche` ne retient que ses
    champs, donc ni ce que le conseil se dit, ni les coordonnées des autres."""
    nommeur = Nommeur(session, langue, compte, de_soi=True)
    rattachements = rattachements_du_compte(session, compte.id)
    lues = designations(session, [lot for lot, _ in rattachements], lambda _lot: False, langue)
    complete = FichePersonne(
        **_dossier(nommeur, compte, compte, rattachements, lues),
        acces=acces_fiche(nommeur, {t: acces_de(session, t, compte.id) for t in TYPES}),
    )
    for bail in complete.baux:
        if not est_bailleur_du_bail(bail, compte):
            bail.notes = None
    return MaFiche.model_validate(complete.model_dump())


def personnes_du_lot(
    session: Session, nommeur: Nommeur, lot: Lot, lecteur: Utilisateur
) -> list[PersonneLiee]:
    """Qui est lié à ce lot : les comptes d'un lien actif, classés par nom ; puis ceux que
    l'application ne connaît que par un bail en cours, ou par le fichier des lots.

    Le copropriétaire du FICHIER ne se montre que si aucun compte de copropriétaire n'est
    lié : la règle de `_coproprietaires`.
    """
    liens = session.exec(
        select(UserLot).where(UserLot.lot_id == lot.id, UserLot.actif == True)  # noqa: E712
    ).all()
    nommeur.precharger(comptes=[lien.user_id for lien in liens])
    par_admin = lecteur.has_role(RoleUtilisateur.admin)
    personnes: list[tuple[tuple, PersonneLiee]] = []
    a_un_copro = False
    for lien in liens:
        compte = session.get(Utilisateur, lien.user_id)
        if compte is None or (est_compte_technique(compte) and not par_admin):
            continue
        type_lien = str(valeur(lien.type_lien))
        a_un_copro = a_un_copro or type_lien in TYPES_COPROPRIETAIRES
        personnes.append(
            (cle_de_classement(compte.prenom, compte.nom), nommeur.compte(compte.id, type_lien))
        )
    lies = [personne for _, personne in sorted(personnes, key=lambda p: p[0])]
    autres = _autres_lots(nommeur, lot, [p.id for p in lies if p.id])
    lies = [p.model_copy(update={"autres_lots": autres.get(p.id, [])}) for p in lies]
    inscrits = len(lies)
    connus = {p.id for p in lies}
    for bail in session.exec(
        select(LocationBail).where(LocationBail.lot_id == lot.id, clause_en_place())
    ).all():
        locataire = nommeur.locataire(bail)
        if locataire.id is None and locataire.nom:
            lies.append(locataire)
        elif locataire.id is not None and locataire.id not in connus:
            connus.add(locataire.id)
            lies.append(locataire)
    if not a_un_copro:
        lies += _coproprietaires(nommeur, [lot.id]).get(lot.id, [])
    if any(p.fiche_sans_compte for p in lies[inscrits:]):
        annuaire = Annuaire.lire(session, par_admin)
        for p in lies[inscrits:]:
            if p.fiche_sans_compte:
                p.autres_lots = [
                    nom_du_lot(autre, nommeur.langue)
                    for autre in annuaire.lots_du_nom(p.nom)
                    if autre.id != lot.id
                ]
    return lies


def fiche_lot(session: Session, lot: Lot, lecteur: Utilisateur, langue: str) -> FicheLot:
    """Tout ce que l'application sait de ce lot, dans l'ordre de ses sections."""
    nommeur = Nommeur(session, langue, lecteur)
    verifications = Verifications(session, langue)
    designation = designations(session, [lot], lambda _lot: True, langue)[lot.id]
    baux = session.exec(select(LocationBail).where(LocationBail.lot_id == lot.id)).all()
    mandats = session.exec(select(Mandat).where(Mandat.lot_id == lot.id)).all()
    tickets = session.exec(select(Ticket).where(Ticket.lot_id == lot.id)).all()
    documents = session.exec(
        select(Document).where(Document.lot_id == lot.id).order_by(Document.publie_le.desc())  # type: ignore[attr-defined]
    ).all()
    return FicheLot(
        lot=lot_read(lot, designation, langue=langue),
        personnes=personnes_du_lot(session, nommeur, lot, lecteur),
        baux=baux_fiche(nommeur, baux),
        mandats=mandats_fiche(nommeur, mandats),
        acces=acces_fiche(nommeur, verifications.objets_du_lot(lot.id)),
        affaires=affaires_fiche(nommeur, tickets, lecteur),
        documents=[
            lire_objet(DocumentFiche, d) for d in documents if document_visible(lecteur, d, session)
        ],
        ventes=ventes_du_lot(session, lot.id, langue=langue),
        a_verifier=verifications.du_lot(lot.id, designation.alertes),
    )
