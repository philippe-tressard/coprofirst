"""Traiter une demande de badge, étape par étape — le conseil et l'administration (#4370).

Les règles vivent dans `utils/demandes_acces` ; ce routeur dit à qui elles s'ouvrent, et rend
après chaque geste la demande telle qu'elle est devenue : l'écran n'a rien à recalculer.

⚠️ `POST /admin/commandes-acces/{id}/traiter` (`routers/admin/acces`) accepte ou refuse toujours
d'un seul geste : les apps publiées l'appellent.
"""

from __future__ import annotations

import asyncio
from typing import Callable, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, Request
from sqlmodel import Session

from app.auth.deps import est_rattache_au_lot, require_admin, require_cs_or_admin
from app.database import get_session
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.validations import CommandeAcces, StatutCommande
from app.routers.acces.resident_schemas import DemandeSaisieIn
from app.utils import horloge
from app.utils.annuaire_sans_compte import MOTIF_REFERENCE, Mention
from app.utils.apercu_diffusion import ApercuCanal, apercu_email
from app.utils.comptes import est_compte_ouvert
from app.utils.demandes_acces import (
    conservation,
    creation,
    demandeurs,
    envoi,
    etapes,
    facturation,
    gestes,
    lecture,
    recap,
)
from app.utils.demandes_acces.badges import contexte_liste
from app.utils.demandes_acces.etapes import Faites
from app.utils.demandes_acces.facturation import contexte_facturation
from app.utils.demandes_acces.schemas import (
    AncienIn,
    CodesIn,
    CommentaireIn,
    DemandeDetail,
    DemandeLigne,
    DemandeurOut,
    FacturationIn,
    Montant,
    RefusIn,
    RemiseIn,
)
from app.utils.journal_securite import journaliser_securite
from app.utils.langue import langue_de_la_requete
from app.utils.recuperer import ou_404, present_ou_404
from app.utils.types_acces import TYPES_ACCES

router = APIRouter(prefix="/demandes")


def _demande(session: Session, demande_id: int) -> CommandeAcces:
    commande = ou_404(session, CommandeAcces, demande_id, "Demande")
    if commande.type not in TYPES_ACCES:
        raise HTTPException(409, "Ce type de badge ne se traite plus ici")
    return commande


def _etape(
    session: Session,
    demande_id: int,
    request: Optional[Request],
    geste: Callable[[CommandeAcces, Faites], None],
) -> DemandeDetail:
    """Le même tour pour chaque étape : retenir la demande, faire le geste, rendre la suite."""
    commande = _demande(session, demande_id)
    geste(commande, etapes.verrouiller(session, commande))
    session.commit()
    return lecture.detail(session, commande, langue_de_la_requete(request))


# ── Lire ─────────────────────────────────────────────────────────────────────


@router.get("", response_model=list[DemandeLigne])
def lister(
    etat: Literal["ouvertes", "closes"] = "ouvertes",
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les demandes à traiter, ou celles closes depuis un an."""
    return lecture.lister(session, closes=etat == "closes", langue=langue_de_la_requete(request))


@router.get("/{demande_id}", response_model=DemandeDetail)
def lire(
    demande_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    demande = _demande(session, demande_id)
    return lecture.detail(session, demande, langue_de_la_requete(request))


# ── Saisir au nom d'un résident ──────────────────────────────────────────────


def _compte_ouvert(session: Session, compte_id: int) -> Utilisateur:
    """Un compte fermé ou technique ne demande rien : il ne lirait jamais la suite."""
    compte = ou_404(session, Utilisateur, compte_id, "Compte")
    if not est_compte_ouvert(compte):
        raise HTTPException(409, "Ce compte n'est pas ouvert : choisissez une autre personne.")
    return compte


@router.get("/demandeurs/{compte_id}", response_model=DemandeurOut)
def lire_le_demandeur(
    compte_id: int,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Ses lots, et ce qu'un badge coûtera pour chacun."""
    compte = _compte_ouvert(session, compte_id)
    return creation.demandeur(session, compte, langue_de_la_requete(request))


@router.get("/demandeurs-sans-compte/{reference}", response_model=DemandeurOut)
def lire_le_demandeur_sans_compte(
    reference: str = Path(pattern=MOTIF_REFERENCE),
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les lots qu'un bail ou le fichier des lots donne à cette personne."""
    mentions = _mentions(session, reference, user)
    return creation.demandeur_sans_compte(session, mentions, langue_de_la_requete(request))


def _mentions(session: Session, reference: str, lecteur: Utilisateur) -> list[Mention]:
    """404 si la référence ne désigne plus personne : elle s'est inscrite, ou elle est partie."""
    mentions = demandeurs.mentions(session, reference, lecteur.has_role(RoleUtilisateur.admin))
    return present_ou_404(mentions or None, "Personne introuvable")


def _a_qui(session: Session, body: DemandeSaisieIn, lecteur: Utilisateur) -> dict:
    """Les colonnes qui disent à qui est la demande, une fois vérifié que le lot est le sien."""
    if body.fiche_sans_compte is None:
        compte = _compte_ouvert(session, body.user_id)
        if not est_rattache_au_lot(compte, body.lot_id):
            raise HTTPException(409, "Ce compte n'est pas rattaché à ce lot")
        return {"user_id": compte.id}
    for mention in _mentions(session, body.fiche_sans_compte, lecteur):
        if mention.lot.id == body.lot_id:
            bail = mention.bail
            return {"demandeur_nom": mention.nom, "bail_id": bail.id if bail else None}
    raise HTTPException(409, "Ce lot n'est pas à cette personne")


@router.post("", response_model=DemandeDetail, status_code=201)
def saisir(
    body: DemandeSaisieIn,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Une demande reçue de vive voix ou par courriel : elle est au résident, qui l'apprend s'il
    a un compte."""
    commande = CommandeAcces(
        **_a_qui(session, body, user),
        lot_id=body.lot_id,
        type=body.type,
        quantite=body.quantite,
        raison=body.raison,
        commentaire_cs=(body.commentaire_cs or "").strip() or None,
    )
    creation.enregistrer(session, commande, background_tasks, saisie_par=user)
    session.commit()
    return lecture.detail(session, commande, langue_de_la_requete(request))


# ── Les étapes, dans l'ordre ─────────────────────────────────────────────────


@router.post("/{demande_id}/ancien", response_model=DemandeDetail)
def desactiver_ancien(
    demande_id: int,
    body: AncienIn,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le badge perdu ou volé n'ouvre plus rien : « Perdu » ici, désactivé là où il se programme."""
    return _etape(
        session,
        demande_id,
        request,
        lambda c, deja: gestes.desactiver_ancien(session, c, deja, body.objet_ids, user),
    )


@router.post("/{demande_id}/codes", response_model=DemandeDetail)
def choisir_les_codes(
    demande_id: int,
    body: CodesIn,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les badges pris dans le stock — ou reçus pour cette demande, sans y passer."""
    return _etape(
        session,
        demande_id,
        request,
        lambda c, deja: gestes.prendre(session, c, deja, body.codes, user),
    )


@router.post("/{demande_id}/affectation", response_model=DemandeDetail)
def affecter(
    demande_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le badge prend le lot, le porteur et les accès du lot, dans le registre."""
    return _etape(
        session, demande_id, request, lambda c, deja: gestes.affecter(session, c, deja, user)
    )


@router.post("/{demande_id}/site", response_model=DemandeDetail)
def programmer(
    demande_id: int,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """C'est fait sur le site de gestion des badges : l'application n'y a pas accès."""
    return _etape(
        session, demande_id, request, lambda c, deja: gestes.programmer(session, c, deja, user)
    )


@router.post("/{demande_id}/remise", response_model=DemandeDetail)
def remettre(
    demande_id: int,
    body: RemiseIn,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Remis par qui, quel jour, où : le demandeur l'apprend."""
    return _etape(
        session,
        demande_id,
        request,
        lambda c, deja: gestes.valider_la_remise(
            session,
            c,
            deja,
            user,
            par_id=body.remis_par_id,
            par_nom=body.remis_par_nom,
            le=body.le,
            lieu=body.lieu,
        ),
    )


# ── La facturation ───────────────────────────────────────────────────────────


@router.get("/{demande_id}/facturation/apercu", response_model=ApercuCanal)
def apercu_facturation(
    demande_id: int,
    montant_centimes: Montant,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Le courriel tel qu'il partira au syndic."""
    commande = _demande(session, demande_id)
    return apercu_email(
        session,
        code_modele=facturation.CODE_COURRIEL,
        contexte=contexte_facturation(session, commande, montant_centimes),
        destinataires=envoi.destinataires(session),
        lecteur=user,
    )


@router.get("/{demande_id}/recap/apercu", response_model=ApercuCanal)
def apercu_recap(
    demande_id: int,
    montant_centimes: Optional[Montant] = None,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
):
    """Le récap tel qu'il partira au demandeur — à son bailleur, s'il n'a pas de compte."""
    commande = _demande(session, demande_id)
    destinataires = recap.destinataires(session, commande)
    lu_par = demandeurs.compte(session, commande) or next(iter(destinataires), None)
    if lu_par is None:
        raise HTTPException(409, "Personne ne reçoit ce récapitulatif")
    return apercu_email(
        session,
        code_modele=recap.CODE_COURRIEL,
        contexte=recap.contexte_recap(session, commande, lu_par, montant_centimes),
        destinataires=[(c.id, c.email) for c in destinataires],
        lecteur=user,
    )


def _clore(session: Session, demande_id: int, montant: Optional[int], user: Utilisateur) -> None:
    """La demande est close AVANT l'envoi : un second membre du conseil lit 409 au lieu d'écrire
    une seconde fois au syndic. Un envoi qui échoue la rouvre (`_rouvrir`)."""
    commande = _demande(session, demande_id)
    gestes.terminer(session, commande, etapes.verrouiller(session, commande), montant, user)
    session.commit()


def _rouvrir(session: Session, demande_id: int) -> None:
    session.rollback()  # un envoi interrompu a pu laisser la session en échec
    commande = _demande(session, demande_id)
    commande.statut, commande.traite_par_id = StatutCommande.en_attente, None
    commande.traite_le, commande.montant_centimes = None, None
    session.add(commande)
    if ligne := etapes.faites(session, [demande_id])[demande_id].get(etapes.FACTURATION):
        session.delete(ligne)
    session.commit()


@router.post("/{demande_id}/facturation", response_model=DemandeDetail)
def facturer(
    demande_id: int,
    body: FacturationIn,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le syndic reçoit de quoi facturer, le demandeur et son bailleur leur récap : c'est terminé."""
    from app.utils.email import send_email

    commande = _demande(session, demande_id)
    langue = langue_de_la_requete(request)
    if body.sans_envoi:
        _clore(session, demande_id, body.montant_centimes, user)
        recap.envoyer(session, commande, background_tasks)
        return lecture.detail(session, commande, langue)
    if body.montant_centimes is None:
        raise HTTPException(422, "Indiquez le montant à facturer")
    adresse = envoi.exiger_possible(session)
    _clore(session, demande_id, body.montant_centimes, user)
    ctx = contexte_facturation(session, commande, body.montant_centimes)
    #  Attendu, dans le fil de la route : la demande ne se dit terminée que si le syndic a reçu.
    try:
        parti = asyncio.run(
            send_email(
                code="badge_facturation_syndic",
                to=adresse,
                context=ctx,
                session=session,
            )
        )
    except Exception:
        _rouvrir(session, demande_id)
        raise
    if not parti:
        _rouvrir(session, demande_id)
    envoi.exiger_parti(parti)
    recap.envoyer(session, commande, background_tasks)
    return lecture.detail(session, commande, langue)


# ── À tout moment ────────────────────────────────────────────────────────────


@router.post("/{demande_id}/refus", response_model=DemandeDetail)
def refuser(
    demande_id: int,
    body: RefusIn,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """La demande est refusée, tant qu'aucun badge n'est posé au nom du demandeur."""

    def geste(commande: CommandeAcces, deja: Faites) -> None:
        gestes.exiger_refusable(deja)
        motif = (body.motif or "").strip() or None
        gestes.fermer_la_demande(session, commande, StatutCommande.refusee, motif, user)
        gestes.dire_la_decision(session, commande, background_tasks)

    return _etape(session, demande_id, request, geste)


@router.delete("/{demande_id}", status_code=204)
def supprimer(
    demande_id: int,
    session: Session = Depends(get_session),
    admin: Utilisateur = Depends(require_admin),
):
    """La demande d'une personne sans compte, effacée parce qu'elle le demande (#4404)."""
    conservation.effacer(session, ou_404(session, CommandeAcces, demande_id, "Demande"))
    session.commit()
    #  Un IDENTIFIANT, jamais le nom qu'on vient d'effacer (`test_journal_securite.py`).
    journaliser_securite(
        "demande_badge_effacee", acteur_id=admin.id, detail=f"demande {demande_id}"
    )


@router.put("/{demande_id}/commentaire", response_model=DemandeDetail)
def commenter(
    demande_id: int,
    body: CommentaireIn,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le commentaire du conseil, lu par le conseil seul ; la demande close le garde."""
    commande = _demande(session, demande_id)
    commande.commentaire_cs = (body.commentaire or "").strip() or None
    commande.mouvement_le = horloge.maintenant()
    session.add(commande)
    session.commit()
    return lecture.detail(session, commande, langue_de_la_requete(request))


@router.post("/{demande_id}/liste", response_model=DemandeDetail)
def envoyer_la_liste(
    demande_id: int,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(require_cs_or_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Le demandeur reçoit la liste de ses badges, à mettre à jour. Rien ne l'attend."""
    from app.utils.email import send_email

    def geste(commande: CommandeAcces, deja: Faites) -> None:
        gestes.demander_a_verifier(session, commande, deja, user)
        demandeur = ou_404(session, Utilisateur, commande.user_id, "Compte")
        ctx = contexte_liste(session, demandeur)
        if demandeur.email:
            background_tasks.add_task(
                send_email,
                code="badge_liste_a_verifier",
                to=demandeur.email,
                context=ctx,
                destinataire_id=demandeur.id,
            )

    return _etape(session, demande_id, request, geste)
