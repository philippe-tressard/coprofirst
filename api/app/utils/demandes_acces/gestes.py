"""Ce que fait chaque étape d'une demande de badge — et sa clôture, par le parcours ou d'un geste (#4370).

Chaque fonction reçoit la demande déjà verrouillée (`etapes.verrouiller`) et ses étapes faites ;
aucune ne committe. Les routes : `routers/acces/demandes` (le parcours) et `routers/admin/acces`
(✓ et ✗, que les apps publiées appellent).
"""

from __future__ import annotations

import json
from datetime import date
from typing import Any, Iterable, Optional

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.copropriete import Lot
from app.models.core import StatutAcces, Utilisateur
from app.models.validations import CommandeAcces, StatutCommande
from app.utils import horloge, messages_api
from app.utils.acces_bail import remettre
from app.utils.acces_gestes import (
    _acces_json,
    etat_avant,
    journaliser_acces,
    noter_si_modifie,
)
from app.utils.cloche import sonner, sonner_systeme
from app.utils.dates_fr import date_courte
from app.utils.demandes_acces import badges, demandeurs, etapes, facturation, stock
from app.utils.demandes_acces.etapes import Faites
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.email.langue_envoi import selon_langue
from app.utils.langue import LANGUE_PAR_DEFAUT, LANGUES, langue_des_envois
from app.utils.libelles_lot import nom_du_lot
from app.utils.lots_rattaches import loue_le_lot
from app.utils.noms import nom_affiche
from app.utils.recuperer import ou_rien
from app.utils.resolution_acces import exiger_code_libre, synchroniser_import
from app.utils.types_acces import TYPES_ACCES, libelle_statut_commande, libelle_type_acces

# ── Désactiver l'ancien ──────────────────────────────────────────────────────


def desactiver_ancien(
    session: Session,
    commande: CommandeAcces,
    deja: Faites,
    objet_ids: list[int],
    acteur: Utilisateur,
) -> None:
    """Les anciens badges passent « Perdu », un par badge demandé au plus. Vide : ils ne sont pas
    au registre."""
    etapes.exiger(commande, deja, etapes.ANCIEN)
    voulus = list(dict.fromkeys(objet_ids))
    if len(voulus) > commande.quantite:
        raise HTTPException(422, f"Cette demande remplace {commande.quantite} badge(s) au plus")
    candidats = {o.id: o for o in badges.remplacables(session, commande)}
    for objet_id in voulus:
        objet = candidats.get(objet_id)
        if objet is None:
            raise HTTPException(422, "Ce badge n'est ni au demandeur ni à son lot")
        etat = etat_avant(objet)
        objet.statut = StatutAcces.perdu
        noter_si_modifie(objet, etat, acteur)
        session.add(objet)
        synchroniser_import(session, TYPES_ACCES[commande.type], objet)
    commande.anciens_objets = json.dumps(voulus) if voulus else None
    session.add(commande)
    etapes.marquer_faite(session, commande, deja, etapes.ANCIEN, acteur.id)


# ── Prendre, puis affecter ───────────────────────────────────────────────────


def _exiger_encore_au_lot(session: Session, commande: CommandeAcces) -> None:
    """409 si le demandeur a quitté le lot depuis sa demande : le badge ne serait à personne."""
    if not demandeurs.encore_au_lot(session, commande):
        raise HTTPException(409, "Le demandeur n'est plus à ce lot : refusez la demande")


def _badge_retenu(session: Session, modele, code: str):
    """Le badge de ce code, verrouillé et relu : deux gestes au même instant ne le donnent pas
    deux fois."""
    return session.exec(
        select(modele)
        .where(modele.code == code)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()


def _exiger_prenable(session: Session, commande: CommandeAcces, code: str) -> None:
    """Ce code est en stock, ou neuf — et personne d'autre ne l'a choisi."""
    type_acces = TYPES_ACCES[commande.type]
    objet = _badge_retenu(session, type_acces.modele, code)
    if objet is None or not stock.est_en_stock(objet):
        exiger_code_libre(session, type_acces, code)
    if (commande.type, code) in stock.codes_retenus(session, sauf=commande.id):
        raise HTTPException(409, f"{code} est déjà choisi pour une autre demande")


def prendre(
    session: Session, commande: CommandeAcces, deja: Faites, codes: list[str], acteur: Utilisateur
) -> None:
    """Les codes remis pour cette demande : autant que demandé, en stock ou non."""
    etapes.exiger(commande, deja, etapes.STOCK)
    _exiger_encore_au_lot(session, commande)
    voulus = list(dict.fromkeys(" ".join(c.split()) for c in codes if c.strip()))
    if len(voulus) != commande.quantite:
        raise HTTPException(422, f"Il faut {commande.quantite} code(s) pour cette demande")
    for code in voulus:
        _exiger_prenable(session, commande, code)
    commande.codes_pris = stock.codes_json(voulus)
    session.add(commande)
    etapes.marquer_faite(session, commande, deja, etapes.STOCK, acteur.id)


def poser_les_badges(
    session: Session, commande: CommandeAcces, codes: Iterable[str], acteur: Utilisateur
) -> None:
    """Chaque badge reçoit le lot de la demande, son porteur, et les accès du lot.

    Pris en stock, c'est la même ligne du registre qui change ; sinon elle se crée. Un locataire
    l'a en main par son bail (`acces_bail.remettre`) : la fin du bail le rendra au lot.
    """
    type_acces = TYPES_ACCES.get(commande.type)
    if type_acces is None:
        return
    modele = type_acces.modele
    voulus = list(dict.fromkeys(c.strip() for c in codes if c and c.strip()))
    if voulus:
        _exiger_encore_au_lot(session, commande)
    bail = demandeurs.bail_en_place(session, commande)
    #  Le bail d'aujourd'hui dit qui paiera, même si le locataire part avant la facturation. Celui
    #  d'une personne sans compte est noté dès la saisie : il la désigne.
    if not commande.sans_compte:
        commande.bail_id = bail.id if bail else None
    session.add(commande)
    locataire = loue_le_lot(session, commande.user_id, commande.lot_id)
    for code in voulus:
        objet = _badge_retenu(session, modele, code)
        if objet is None or not stock.est_en_stock(objet):
            exiger_code_libre(session, type_acces, code)
            objet = modele(code=code)
            session.add(objet)
        etat, ouvrait = etat_avant(objet), objet.perimetre_cible
        objet.lot_id, objet.user_id = commande.lot_id, commande.user_id
        objet.perimetre_cible = _acces_json(
            session, type_acces, None, commande.lot_id, commande.user_id
        )
        try:
            session.flush()
        except IntegrityError as exc:
            #  Un code neuf, enregistré au même instant par un autre geste.
            session.rollback()
            raise HTTPException(
                409, f"{code} vient d'être enregistré : reprenez la demande"
            ) from exc
        if bail is not None:
            remettre(session, type_acces.cle, objet, bail, acteur.id)
        elif locataire:
            objet.chez_locataire = True
        noter_si_modifie(objet, etat, acteur)
        session.add(objet)
        session.flush()
        synchroniser_import(session, type_acces, objet)
        journaliser_acces(acteur, type_acces, objet, ouvrait)


def accepter_d_un_geste(
    session: Session, commande: CommandeAcces, deja: Faites, codes: list[str], acteur: Utilisateur
) -> None:
    """Le ✓ des apps publiées. Le parcours commencé se termine sur le site : ce geste sauterait
    la remise et la facturation, et poserait un second badge."""
    if any(etape in deja for etape in etapes.etapes_de(commande)):
        raise HTTPException(
            409, "Cette demande est en cours de traitement : terminez-la sur le site"
        )
    voulus = [" ".join(c.split()) for c in codes if c.strip()]
    for code in voulus:
        _exiger_prenable(session, commande, code)
    poser_les_badges(session, commande, voulus, acteur)


def affecter(session: Session, commande: CommandeAcces, deja: Faites, acteur: Utilisateur) -> None:
    etapes.exiger(commande, deja, etapes.AFFECTATION)
    poser_les_badges(session, commande, stock.codes_pris(commande), acteur)
    etapes.marquer_faite(session, commande, deja, etapes.AFFECTATION, acteur.id)
    stock.apres_mouvement(session)


def programmer(session: Session, commande: CommandeAcces, deja: Faites, acteur) -> None:
    """« C'est fait » sur le site de gestion ou le lecteur : personne d'autre ne peut le dire."""
    etapes.exiger(commande, deja, etapes.SITE)
    etapes.marquer_faite(session, commande, deja, etapes.SITE, acteur.id)


# ── Remettre ─────────────────────────────────────────────────────────────────

_REMISES = {
    etapes.BAL_DEMANDEUR: "Dans votre boîte aux lettres le {jour}, par {nom}.",
    etapes.BAL_BAILLEUR: "Dans la boîte aux lettres de votre bailleur le {jour}, par {nom}.",
    etapes.MAIN_PROPRE: "En main propre le {jour}, par {nom}.",
}
#: Le nom écrit s'efface un an après (`conservation`), un compte se supprime : le jour et le lieu
#: restent.
_REMISES_SANS_NOM = {
    etapes.BAL_DEMANDEUR: "Dans votre boîte aux lettres le {jour}.",
    etapes.BAL_BAILLEUR: "Dans la boîte aux lettres de votre bailleur le {jour}.",
    etapes.MAIN_PROPRE: "En main propre le {jour}.",
}


def phrase_de_remise(
    session: Session, commande: CommandeAcces, langue: str = LANGUE_PAR_DEFAUT
) -> str:
    """« Dans votre boîte aux lettres le 30/12/2026, par … » — vide tant que rien n'est remis."""
    nom = nom_du_remettant(session, commande)
    gabarit = (_REMISES if nom else _REMISES_SANS_NOM).get(commande.remis_lieu or "")
    if gabarit is None or commande.remis_le is None:
        return ""
    valeurs = {"jour": date_courte(commande.remis_le), **({"nom": nom} if nom else {})}
    return messages_api.formuler(gabarit, langue, "notifications", **valeurs)


def nom_du_remettant(session: Session, commande: CommandeAcces) -> str:
    """Vide : son nom est effacé, ou son compte supprimé."""
    if commande.remis_par_nom:
        return commande.remis_par_nom
    compte = ou_rien(session, Utilisateur, commande.remis_par_id)
    return nom_affiche(compte.prenom, compte.nom) if compte else ""


def valider_la_remise(
    session: Session,
    commande: CommandeAcces,
    deja: Faites,
    acteur: Utilisateur,
    *,
    par_id: Optional[int],
    par_nom: Optional[str],
    le: date,
    lieu: str,
) -> None:
    etapes.exiger(commande, deja, etapes.REMISE)
    par_nom = " ".join((par_nom or "").split()) or None
    if bool(par_id) == bool(par_nom):
        raise HTTPException(422, "Choisissez qui remet le badge")
    if par_id and par_id not in {m.id for m in membres_cs_ou_admin(session)}:
        raise HTTPException(422, "Cette personne n'est pas du conseil syndical")
    if le > horloge.aujourd_hui():
        raise HTTPException(422, "La remise ne peut pas être dans le futur")
    if lieu == etapes.BAL_BAILLEUR and not facturation.payeur(session, commande).locataire:
        raise HTTPException(422, "Le demandeur n'est pas locataire de ce lot")
    avant = (commande.remis_par_id, commande.remis_par_nom, commande.remis_le, commande.remis_lieu)
    commande.remis_par_id, commande.remis_par_nom = par_id, par_nom
    commande.remis_le, commande.remis_lieu = le, lieu
    session.add(commande)
    etapes.marquer_faite(session, commande, deja, etapes.REMISE, acteur.id)
    if avant == (par_id, par_nom, le, lieu):
        return  # enregistré deux fois : le demandeur le sait déjà
    if commande.sans_compte:
        return
    sonner_systeme(
        session,
        "sa_demande",
        destinataire_id=commande.user_id,
        type="vigik",
        titre=f"Votre badge est remis : {libelle_type_acces(commande.type, langue=LANGUE_PAR_DEFAUT)}",
        corps=phrase_de_remise(session, commande, langue=LANGUE_PAR_DEFAUT),
        lien="/mon-lot",
    )


# ── Clore ────────────────────────────────────────────────────────────────────


def _fermer(commande: CommandeAcces, statut: StatutCommande, acteur: Utilisateur) -> None:
    commande.statut = statut
    commande.traite_par_id, commande.traite_le = acteur.id, horloge.maintenant()


def terminer(
    session: Session, commande: CommandeAcces, deja: Faites, montant: Optional[int], acteur
) -> None:
    """La facturation est partie, ou faite autrement : la demande est terminée."""
    etapes.exiger(commande, deja, etapes.FACTURATION)
    commande.montant_centimes = montant
    etapes.marquer_faite(session, commande, deja, etapes.FACTURATION, acteur.id)
    _fermer(commande, StatutCommande.acceptee, acteur)
    session.add(commande)


def exiger_refusable(deja: Faites) -> None:
    if etapes.affectee(deja):
        raise HTTPException(409, "Un badge est déjà posé au nom du demandeur : terminez la demande")


def fermer_la_demande(
    session: Session,
    commande: CommandeAcces,
    statut: StatutCommande,
    motif_refus: Optional[str],
    acteur: Utilisateur,
) -> None:
    """Accepter ou refuser d'un geste : la demande se ferme, et le demandeur l'apprend."""
    commande.motif_refus = motif_refus
    _fermer(commande, statut, acteur)
    session.add(commande)
    if commande.sans_compte:
        return
    sonner_systeme(
        session,
        "sa_demande",
        destinataire_id=commande.user_id,
        type="vigik",
        #  Composé en français, traduit entier pour son destinataire (`cloche.rediger`, #3392).
        titre=f"Commande {libelle_type_acces(commande.type, langue=LANGUE_PAR_DEFAUT)} : "
        f"{libelle_statut_commande(statut, langue=LANGUE_PAR_DEFAUT)}",
        corps=motif_refus or "Votre demande a été traitée.",
        lien="/mon-lot",
    )


def dire_la_decision(session: Session, commande: CommandeAcces, taches: BackgroundTasks) -> None:
    """Le courriel au demandeur, une fois la décision enregistrée.

    Les modèles `vigik_accepte` / `vigik_refuse` existaient depuis l'origine sans qu'aucun code ne
    les envoie : le demandeur ne l'apprenait qu'en ouvrant l'application (01/08/2026).
    """
    from app.utils.email import send_email

    demandeur = demandeurs.compte(session, commande)
    if not demandeur or not demandeur.email:
        return
    accepte = commande.statut == StatutCommande.acceptee
    contexte: dict[str, Any] = {
        "destinataire": {"prenom": demandeur.prenom, "nom": demandeur.nom},
        "type": selon_langue(libelle_type_acces, commande.type),
    }
    if not accepte:
        contexte["motif"] = commande.motif_refus or selon_langue(
            messages_api.texte, "Aucun motif précisé."
        )
    taches.add_task(
        send_email,
        code="vigik_accepte" if accepte else "vigik_refuse",
        to=demandeur.email,
        context=contexte,
        destinataire_id=demandeur.id,
    )


# ── La liste du demandeur, et son bailleur ───────────────────────────────────


#: Avec le nom du demandeur, ce qui fait retrouver sa notification (`conservation.effacer`).
LIEN_DU_BAILLEUR = "/mon-lot"


def prevenir_le_bailleur(session: Session, commande: CommandeAcces) -> None:
    """Son locataire demande un badge qu'il paiera : il l'apprend, sans le commentaire."""
    qui = facturation.payeur(session, commande)
    if qui.bailleur is None:
        return
    nom = demandeurs.nom(session, commande)
    lot = session.get(Lot, commande.lot_id)
    if not nom or lot is None:
        return
    noms = {langue: nom_du_lot(lot, langue) for langue in LANGUES}
    libelle = libelle_type_acces(commande.type, langue=LANGUE_PAR_DEFAUT)
    sonner(
        session,
        destinataire_id=qui.bailleur.id,
        type="vigik",
        titre=f"Votre locataire demande un badge : {libelle}",
        corps=f"{nom} — {noms[langue_des_envois(qui.bailleur)]}. Le syndic vous le facturera.",
        lien=LIEN_DU_BAILLEUR,
    )


def demander_a_verifier(
    session: Session, commande: CommandeAcces, deja: Faites, acteur: Utilisateur
) -> None:
    """Le demandeur est invité à relire ses badges ; renvoyée, la liste attend une réponse neuve."""
    if commande.sans_compte:
        raise HTTPException(409, "Cette personne n'a pas de compte : rien ne lui est envoyé")
    if ancienne := deja.pop(etapes.LISTE_VERIFIEE, None):
        session.delete(ancienne)
    etapes.marquer_faite(session, commande, deja, etapes.LISTE_ENVOYEE, acteur.id)
    sonner_systeme(
        session,
        "sa_demande",
        destinataire_id=commande.user_id,
        type="vigik",
        titre="Vos badges et télécommandes : à vérifier",
        corps="Le conseil syndical vous demande de dire si leur liste est à jour.",
        lien="/mon-lot",
    )


def dire_a_jour(session: Session, commande: CommandeAcces, demandeur: Utilisateur) -> None:
    """« C'est à jour » : qui avait envoyé la liste l'apprend."""
    deja = etapes.verrouiller(session, commande)
    envoi = deja.get(etapes.LISTE_ENVOYEE)
    if envoi is None:
        raise HTTPException(409, "Le conseil ne vous a pas demandé de vérifier vos badges")
    if etapes.LISTE_VERIFIEE in deja:
        return
    etapes.marquer_faite(session, commande, deja, etapes.LISTE_VERIFIEE, demandeur.id)
    if envoi.fait_par_id is not None:
        sonner_systeme(
            session,
            "tache_du_conseil",
            destinataire_id=envoi.fait_par_id,
            type="vigik",
            titre="Badges vérifiés par le demandeur",
            corps=f"{nom_affiche(demandeur.prenom, demandeur.nom)} : sa liste de badges est à jour.",
            lien=lien_demande(commande),
        )


def lien_demande(commande: CommandeAcces) -> str:
    from app.utils.liens import lien_element

    return lien_element("demande-acces", commande.id)


__all__ = [
    "accepter_d_un_geste",
    "affecter",
    "demander_a_verifier",
    "desactiver_ancien",
    "dire_la_decision",
    "dire_a_jour",
    "exiger_refusable",
    "fermer_la_demande",
    "lien_demande",
    "nom_du_remettant",
    "phrase_de_remise",
    "poser_les_badges",
    "prendre",
    "prevenir_le_bailleur",
    "programmer",
    "terminer",
    "valider_la_remise",
]
