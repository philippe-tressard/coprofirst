"""L'arrivée déclarée : ce qui s'en garde, et la seule porte par où elle s'efface (#4130).

La politique de confidentialité promet QUAND chaque réponse part. Une réponse par ligne :

| Quoi | S'efface |
|---|---|
| nom de l'ancien copropriétaire | vente enregistrée, lot rattaché au compte, compte refusé |
| date, biens, achat à plusieurs | tous les biens traités, compte refusé |
| nom pour l'interphone | démarche d'arrivée envoyée (il reste dans son dossier de suivi) |
| tout | deux ans après la réponse, ou avec le compte |

Le rattachement d'un lot s'écrit en sept endroits, un bail en deux : `_avant_flush` les voit tous,
aucun n'a à y penser. Un bail ou une vente traite le bien qu'il concerne ; un simple rattachement
non : la vente reste à enregistrer. Une vente annulée ou un bail supprimé rouvre ce qu'il avait
réglé ; un changement de profil ne garde que les réponses du nouveau.

La société propriétaire n'est pas ici : elle reste au compte (`utils/societe_du_compte`).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import event, inspect
from sqlalchemy.orm import Session as SessionOrm
from sqlmodel import Session, col, delete, select, update

from app.models.arrivees import ArriveeBien, ArriveeDeclaree
from app.models.bailleur import StatutBail
from app.models.core import LocationBail, Lot, StatutUtilisateur, UserLot, Utilisateur
from app.schemas_arrivee import ArriveeSaisie
from app.utils import horloge
from app.utils.arrivee_faits import faits_du_compte
from app.utils.designation_lot import nature_du_lot
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.rapprochement_noms import _cle_de_nom
from app.utils.valeurs import valeur
from app.utils.vente_liens import COPROPRIETAIRES

#: « au plus tard deux ans après que vous les avez données ».
CONSERVATION_ARRIVEE_JOURS = 2 * 365
#: Une nuit manquée ne fait pas dépasser la durée promise.
MARGE_PURGE_JOURS = 7
#: La remise des clés, la date retenue à la vente : le même achat se dit à quelques semaines près.
MEME_ACHAT_JOURS = 45

COPRO = frozenset(
    {StatutUtilisateur.copropriétaire_résident, StatutUtilisateur.copropriétaire_bailleur}
)
#: Qui peut dire « je viens d'emménager » ; un bailleur achète sans emménager.
RESIDENTS = frozenset({StatutUtilisateur.copropriétaire_résident, StatutUtilisateur.locataire})

#: `Utilisateur.demarche_arrivant` : la démarche est envoyée, le nom d'interphone est au dossier.
DEMARCHE_ENVOYEE = "nouvel_arrivant"

_PREMIERE_ANNEE = 1950
_ANNEES_D_AVANCE = 2
DATE_ABSURDE = "Cette date semble fausse : vérifiez l'année."


def refuser_date_absurde(saisie: Optional[ArriveeSaisie]) -> None:
    """Une date à venir s'accepte (bail ou achat signé), pas une année tapée de travers."""
    le = saisie.date_arrivee if saisie else None
    if le and not _PREMIERE_ANNEE <= le.year <= horloge.aujourd_hui().year + _ANNEES_D_AVANCE:
        raise HTTPException(422, DATE_ABSURDE)


def arrivee_de(session: Session, utilisateur_id: int) -> Optional[ArriveeDeclaree]:
    return session.exec(
        select(ArriveeDeclaree).where(ArriveeDeclaree.utilisateur_id == utilisateur_id)
    ).first()


def biens_de(session: Session, arrivee: ArriveeDeclaree) -> list[ArriveeBien]:
    return list(
        session.exec(
            select(ArriveeBien)
            .where(ArriveeBien.arrivee_id == arrivee.id)
            .order_by(col(ArriveeBien.id))
        ).all()
    )


def a_deja_un_lot(session: Session, utilisateur_id: int) -> bool:
    return any(
        lien.type_lien in COPROPRIETAIRES for lien in liens_actifs_de(session, utilisateur_id)
    )


def _retenu(statut: StatutUtilisateur, saisie: ArriveeSaisie) -> dict[str, Any]:
    """Ce que le profil et les réponses précédentes rendent utile ; le reste ne se garde pas."""
    emmenage = saisie.emmenage if statut in RESIDENTS else None
    achat = saisie.achat if statut in COPRO else None
    concerne = bool(achat or (emmenage and statut == StatutUtilisateur.locataire))
    return {
        "emmenage": emmenage,
        "achat": achat,
        "date_arrivee": saisie.date_arrivee if concerne else None,
        "ancien_coproprietaire": saisie.ancien_coproprietaire if achat else None,
        "achat_a_plusieurs": saisie.achat_a_plusieurs if achat else None,
        "nom_interphone": saisie.nom_interphone if emmenage else None,
        "biens": saisie.biens if concerne else [],
    }


def _ecrire_biens(session: Session, arrivee: ArriveeDeclaree, saisis: list) -> None:
    """Un bien déjà traité le reste quand la personne corrige sa réponse."""
    voulus = [(valeur(b.nature), b.numero) for b in saisis]
    for bien in biens_de(session, arrivee):
        if (bien.nature, bien.numero) in voulus:
            voulus.remove((bien.nature, bien.numero))
        else:
            session.delete(bien)
    for nature, numero in voulus:
        session.add(ArriveeBien(arrivee_id=arrivee.id, nature=nature, numero=numero))


def _a_traiter(arrivee: ArriveeDeclaree, retenu: dict[str, Any], biens: list) -> bool:
    """Une déclaration traitée se rouvre pour du neuf, pas pour les mêmes « oui » réenregistrés."""
    suite = ("date_arrivee", "ancien_coproprietaire", "achat_a_plusieurs")
    return (
        bool(biens)
        or any(retenu[c] is not None for c in suite)
        or any(retenu[c] and not getattr(arrivee, c) for c in ("achat", "emmenage"))
    )


def enregistrer(
    session: Session,
    compte: Utilisateur,
    saisie: ArriveeSaisie,
    *,
    par_le_conseil: bool = False,
) -> bool:
    """Remplace les réponses de ce compte. Vrai : le conseil a quelque chose de neuf à traiter.

    « Non » à l'emménagement vaut « déjà résident » : le profil ne repose pas la question.
    « Oui » ne vaut pas la démarche, que quelqu'un doit encore envoyer. Ce que le conseil
    complète ne repousse pas les deux ans : ils courent depuis la réponse de la personne.
    La société se pose par `arrivee_societe.recevoir`. Ne committe pas.
    """
    refuser_date_absurde(saisie)
    #  Deux envois à la fois : le second attend, et corrige la déclaration du premier.
    session.exec(select(Utilisateur.id).where(Utilisateur.id == compte.id).with_for_update())
    retenu = _retenu(compte.statut, saisie)
    if a_deja_un_lot(session, compte.id):
        retenu["ancien_coproprietaire"] = None
    if compte.demarche_arrivant == DEMARCHE_ENVOYEE:
        retenu["nom_interphone"] = None
    if retenu["emmenage"] is False and compte.demarche_arrivant is None:
        compte.demarche_arrivant = "deja_resident"
    elif retenu["emmenage"] and compte.demarche_arrivant == "deja_resident":
        compte.demarche_arrivant = None
    session.add(compte)

    arrivee = arrivee_de(session, compte.id)
    biens = retenu.pop("biens")
    if not biens and all(v is None for v in retenu.values()):
        if arrivee is not None:
            _supprimer(session, arrivee)
        return False
    #  Une déclaration traitée n'a plus que ses « oui » et ses « non » : la suite en ouvre une autre.
    premiere = arrivee is None
    arrivee = arrivee or ArriveeDeclaree(utilisateur_id=compte.id)
    neuve = premiere or bool(arrivee.traitee_le and _a_traiter(arrivee, retenu, biens))
    if neuve:
        arrivee.traitee_le = None
        if premiere or not par_le_conseil:
            arrivee.donnee_le = horloge.maintenant()
    for champ, v in retenu.items():
        setattr(arrivee, champ, v)
    session.add(arrivee)
    session.flush()
    _ecrire_biens(session, arrivee, biens)
    session.flush()
    if retenu["achat"] or retenu["emmenage"]:
        _regler_ce_qui_l_est(session, compte, arrivee)
    _clore_si_tout_est_traite(session, arrivee)
    return neuve and arrivee.traitee_le is None and bool(retenu["achat"] or retenu["emmenage"])


def _regler_ce_qui_l_est(session: Session, compte: Utilisateur, arrivee: ArriveeDeclaree) -> None:
    """Le bail ou la vente était enregistré AVANT la réponse : le conseil n'a pas à le refaire.

    À la même date, il règle la déclaration comme s'il la suivait. Sinon, seulement le bien dont le
    numéro désigne ce lot : on ne prend pas à bail un lot qu'on loue déjà, mais on peut y racheter
    une part — un achat dit bien plus tard que la vente connue reste à faire. Une réponse sans date ni
    numéro ne règle rien : c'est peut-être un déménagement dans la résidence.
    """
    dite = arrivee.date_arrivee
    for lot_id, le in faits_du_compte(session, compte):
        lot = session.get(Lot, lot_id)
        nomme = lot is not None and any(designe(b, lot) for b in biens_de(session, arrivee))
        deja_fait = compte.statut not in COPRO or dite is None
        deja_fait = deja_fait or (le is not None and dite - le <= timedelta(days=MEME_ACHAT_JOURS))
        if (dite is not None and dite == le) or (nomme and deja_fait):
            lot_regle(session, compte.id, lot_id)


# ── Ce qui efface ─────────────────────────────────────────────────────────────


def _supprimer(session: Session, arrivee: ArriveeDeclaree) -> None:
    #  En instructions : appelable pendant un `flush`, où `session.flush()` est interdit.
    session.execute(delete(ArriveeBien).where(col(ArriveeBien.arrivee_id) == arrivee.id))
    session.execute(delete(ArriveeDeclaree).where(col(ArriveeDeclaree.id) == arrivee.id))


def effacer_tout(session: Session, utilisateur_id: int) -> None:
    """Le compte est refusé. Ne committe pas."""
    if arrivee := arrivee_de(session, utilisateur_id):
        _supprimer(session, arrivee)


def _clore(session: Session, arrivee: ArriveeDeclaree, biens: list[ArriveeBien]) -> None:
    for bien in biens:
        session.delete(bien)
    arrivee.date_arrivee = None
    arrivee.achat_a_plusieurs = None
    arrivee.ancien_coproprietaire = None
    arrivee.traitee_le = horloge.maintenant()
    session.add(arrivee)


def _clore_si_tout_est_traite(session: Session, arrivee: ArriveeDeclaree) -> None:
    biens = biens_de(session, arrivee)
    if biens and all(b.traite_le for b in biens):
        _clore(session, arrivee, biens)


def traiter(session: Session, arrivee: ArriveeDeclaree, bien_id: Optional[int] = None) -> None:
    """Le conseil dit ce bien traité ; sans bien, toute la déclaration. Ne committe pas."""
    for bien in biens_de(session, arrivee):
        if bien.traite_le is None and bien_id in (None, bien.id):
            bien.traite_le = horloge.maintenant()
            session.add(bien)
    session.flush()
    if bien_id is None:
        _clore(session, arrivee, biens_de(session, arrivee))
    else:
        _clore_si_tout_est_traite(session, arrivee)


def _cle(numero: Optional[str]) -> str:
    return (numero or "").strip().casefold()


def designe(bien: ArriveeBien, lot: Lot) -> bool:
    """Ce bien, tel qu'il est numéroté, est-il ce lot ?"""
    return valeur(nature_du_lot(lot)) == bien.nature and _cle(bien.numero) in {
        _cle(n) for n in (lot.numero, lot.numero_usage) if n
    }


def _bien_du_lot(biens: list[ArriveeBien], lot: Lot) -> Optional[ArriveeBien]:
    return _bien_de_ce_lot([b for b in biens if b.traite_le is None], lot)


def _bien_de_ce_lot(biens: list[ArriveeBien], lot: Lot) -> Optional[ArriveeBien]:
    """Celui que son numéro désigne, sinon le premier de cette nature, sans numéro."""
    nature = valeur(nature_du_lot(lot))
    return next(
        (b for b in biens if designe(b, lot)),
        next((b for b in biens if b.nature == nature and not b.numero), None),
    )


def lot_regle(session: Session, utilisateur_id: Optional[int], lot_id: int) -> None:
    """Un bail ou une vente vient de régler ce lot pour ce compte. Ne committe pas."""
    if utilisateur_id is None or (arrivee := arrivee_de(session, utilisateur_id)) is None:
        return
    if arrivee.traitee_le is not None:
        return
    biens, lot = biens_de(session, arrivee), session.get(Lot, lot_id)
    if not biens:
        _clore(session, arrivee, biens)
    elif lot is not None and (bien := _bien_du_lot(biens, lot)) is not None:
        bien.traite_le = horloge.maintenant()
        session.add(bien)
        if all(b.traite_le for b in biens):
            _clore(session, arrivee, biens)


def lot_a_refaire(
    session: Session,
    utilisateur_id: Optional[int],
    lot_id: int,
    le: Optional[date],
    *,
    bail: Optional[LocationBail] = None,
) -> None:
    """La vente du `le` est annulée, ou `bail` supprimé : ce qu'il réglait redevient à traiter.

    Sauf s'il ne réglait rien — un bail terminé, l'ancien bail d'un locataire devenu acheteur — ou
    si un autre bail, une autre vente, le règle encore : du même jour ou d'après, car un parking
    loué depuis des années ne règle pas l'arrivée d'aujourd'hui. Ce qui s'est effacé ne revient
    pas : une déclaration close se rouvre avec ses seuls « oui ». Ne committe pas.
    """
    if utilisateur_id is None or (arrivee := arrivee_de(session, utilisateur_id)) is None:
        return
    if (compte := session.get(Utilisateur, utilisateur_id)) is None:
        return
    locataire = compte.statut == StatutUtilisateur.locataire
    if bail and (not locataire or bail.statut == StatutBail.termine):
        return
    defaits = {o.id for o in [*session.deleted, bail] if isinstance(o, LocationBail)}
    faits = faits_du_compte(session, compte, sauf_baux=defaits)
    #  L'achat annulé d'un locataire : son bail règle son arrivée, de quelque date qu'il soit.
    if bail or not locataire:
        faits = [f for f in faits if None in (f.le, le) or f.le >= le]
    if arrivee.traitee_le is not None:
        if not faits and (arrivee.achat or arrivee.emmenage):
            arrivee.traitee_le = None
            session.add(arrivee)
        return
    lot = session.get(Lot, lot_id)
    traites = [b for b in biens_de(session, arrivee) if b.traite_le is not None]
    if lot is None or (bien := _bien_de_ce_lot(traites, lot)) is None:
        return
    autres = [session.get(Lot, fait.lot_id) for fait in faits]
    if not any(autre and _bien_de_ce_lot([bien], autre) for autre in autres):
        bien.traite_le = None
        session.add(bien)


def vente_enregistree(session: Session, utilisateur_id: int, lot_id: int) -> None:
    """L'acheteur a son lot par une vente. Ne committe pas."""
    oublier_l_ancien(session, {utilisateur_id})
    lot_regle(session, utilisateur_id, lot_id)


def oublier_l_ancien(session: Session, utilisateur_ids: set[int]) -> None:
    lignes = select(ArriveeDeclaree).where(
        col(ArriveeDeclaree.utilisateur_id).in_(utilisateur_ids),
        col(ArriveeDeclaree.ancien_coproprietaire).is_not(None),
    )
    for arrivee in session.scalars(lignes).all():
        arrivee.ancien_coproprietaire = None
        session.add(arrivee)


def oublier_l_ancien_de(session: Session, nom: Optional[str], prenom: Optional[str]) -> None:
    """L'acheteur est écrit en toutes lettres, pas désigné par son compte : la vente est tout de
    même enregistrée, et ce nom promis à l'effacement avec elle. Sans prénom écrit, le nom
    suffit, ou celui de sa société. Ne committe pas."""
    lui = (_cle_de_nom(nom), _cle_de_nom(prenom))
    comptes = session.exec(
        select(Utilisateur)
        .join(ArriveeDeclaree, col(ArriveeDeclaree.utilisateur_id) == Utilisateur.id)
        .where(col(ArriveeDeclaree.ancien_coproprietaire).is_not(None))
    ).all()
    oublier_l_ancien(
        session,
        {
            c.id
            for c in comptes
            if lui == (_cle_de_nom(c.nom), _cle_de_nom(c.prenom))
            or not lui[1]
            and lui[0] in (_cle_de_nom(c.nom), _cle_de_nom(c.societe))
        },
    )


def nom_a_inscrire(session: Session, utilisateur_id: int) -> Optional[str]:
    arrivee = arrivee_de(session, utilisateur_id)
    return arrivee.nom_interphone if arrivee else None


def demarche_envoyee(session: Session, utilisateur_id: int) -> None:
    """Le nom pour l'interphone est parti avec la démarche d'arrivée. Ne committe pas."""
    if arrivee := arrivee_de(session, utilisateur_id):
        arrivee.nom_interphone = None
        session.add(arrivee)


def purger(session: Session, maintenant: datetime) -> int:
    """Avant deux ans révolus, il ne reste rien. Rend le nombre de déclarations effacées.

    Le compte est alors un résident établi : le profil ne lui propose plus la démarche.
    Ne committe pas."""
    limite = maintenant - timedelta(days=CONSERVATION_ARRIVEE_JOURS - MARGE_PURGE_JOURS)
    echues = select(ArriveeDeclaree.id).where(col(ArriveeDeclaree.donnee_le) < limite)
    comptes = select(ArriveeDeclaree.utilisateur_id).where(col(ArriveeDeclaree.donnee_le) < limite)
    session.execute(
        update(Utilisateur)
        .where(col(Utilisateur.id).in_(comptes), col(Utilisateur.demarche_arrivant).is_(None))
        .values(demarche_arrivant="deja_resident")
        .execution_options(synchronize_session=False)
    )
    session.execute(delete(ArriveeBien).where(col(ArriveeBien.arrivee_id).in_(echues)))
    return session.execute(
        delete(ArriveeDeclaree).where(col(ArriveeDeclaree.donnee_le) < limite)
    ).rowcount


def _suivre_le_profil(session: Session, compte: Utilisateur) -> None:
    """Le profil change : une date de bail n'est pas une date d'achat, et un syndic n'a plus rien
    à dire de son arrivée. Seules restent les réponses que le nouveau profil donnerait."""
    if (arrivee := arrivee_de(session, compte.id)) is None:
        return
    statut = compte.statut
    d_un_achat = arrivee.achat is not None
    if statut in COPRO and not d_un_achat or statut not in COPRO and d_un_achat:
        arrivee.date_arrivee = arrivee.ancien_coproprietaire = None
        arrivee.achat = arrivee.achat_a_plusieurs = None
        session.execute(delete(ArriveeBien).where(col(ArriveeBien.arrivee_id) == arrivee.id))
    if statut not in RESIDENTS:
        arrivee.emmenage = arrivee.nom_interphone = None
    if arrivee.achat is None and arrivee.emmenage is None:
        _supprimer(session, arrivee)
    else:
        session.add(arrivee)


# ── Tous les chemins qui rattachent un lot, posent un bail ou changent un profil ──


def _a_bouge(objet, *champs: str) -> bool:
    etat = inspect(objet)
    return not etat.persistent or any(etat.attrs[c].history.has_changes() for c in champs)


def _avant_flush(session, _contexte_flush, _instances) -> None:
    objets = [*session.new, *session.dirty]
    rattaches = {
        o.user_id
        for o in objets
        if isinstance(o, UserLot)
        and o.actif
        and o.user_id
        and o.type_lien in COPROPRIETAIRES
        and _a_bouge(o, "type_lien", "actif", "user_id", "lot_id")
    }
    baux = [o for o in objets if isinstance(o, LocationBail) and _a_bouge(o, "locataire_id")]
    supprimes = [o for o in session.deleted if isinstance(o, LocationBail) and o.locataire_id]
    profils = [
        o
        for o in session.dirty
        if isinstance(o, Utilisateur) and inspect(o).attrs["statut"].history.has_changes()
    ]
    if not (rattaches or baux or supprimes or profils):
        return
    with session.no_autoflush:
        for compte in profils:
            _suivre_le_profil(session, compte)
        for bail in supprimes:
            lot_a_refaire(session, bail.locataire_id, bail.lot_id, bail.date_entree, bail=bail)
        for bail in baux:
            #  Corrigé vers un autre compte : celui du premier n'a plus de bail.
            for ancien in inspect(bail).attrs["locataire_id"].history.deleted or ():
                lot_a_refaire(session, ancien, bail.lot_id, bail.date_entree, bail=bail)
        if rattaches:
            oublier_l_ancien(session, rattaches)
        for bail in baux:
            lot_regle(session, bail.locataire_id, bail.lot_id)


if not event.contains(SessionOrm, "before_flush", _avant_flush):
    event.listen(SessionOrm, "before_flush", _avant_flush)


__all__ = [
    "CONSERVATION_ARRIVEE_JOURS",
    "DATE_ABSURDE",
    "a_deja_un_lot",
    "arrivee_de",
    "biens_de",
    "demarche_envoyee",
    "designe",
    "DEMARCHE_ENVOYEE",
    "effacer_tout",
    "enregistrer",
    "lot_a_refaire",
    "lot_regle",
    "nom_a_inscrire",
    "oublier_l_ancien_de",
    "purger",
    "refuser_date_absurde",
    "traiter",
    "vente_enregistree",
]
