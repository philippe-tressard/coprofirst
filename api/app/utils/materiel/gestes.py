"""Les gestes sur le matériel, les clés et les consommables — les seules écritures de
`detention_objet` (#4362).

Chaque geste VERROUILLE l'objet avant de compter : deux membres du conseil qui prennent la même
clé au même instant ne la sortent pas deux fois.

« Perdu » ne se compte qu'une fois : `ObjetCommun.perdus`. La détention, elle, dit comment elle
a fini (`perdu`) ; `retrouver` défait le compte sans y toucher.

Un consommable n'a pas de détention (#4415) : `consommer` et `reapprovisionner` ne changent que
sa quantité, et les gestes du prêt le refusent.

Aucun geste ne laisse de ligne de journal : l'historique de l'objet dit qui et quand, au conseil
seul.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from app.models.core import Utilisateur
from app.models.materiel import (
    CLE,
    CONSOMMABLE,
    MATERIEL,
    QUANTITE_MAX,
    STOCK_MAX,
    DetentionObjet,
    ObjetCommun,
)
from app.utils import horloge
from app.utils.archivage import est_archivable
from app.utils.cloche import sonner_systeme
from app.utils.dates_fr import date_courte
from app.utils.fichiers_sans_porteur import effacer_apres_validation
from app.utils.materiel.lecture import disponibles
from app.utils.materiel.schemas import ObjetCree, ObjetModifie, Remise, Sortie
from app.utils.perimetres.arbre import arbre
from app.utils.photos import parse_photos
from app.utils.prestataires_affaire import exiger_prestataires
from app.utils.recuperer import ou_404, present_ou_404
from app.utils.retouche_photos import retoucher

#: Sans date dite, on s'attend à revoir l'objet sous sept jours.
RETOUR_PAR_DEFAUT_JOURS = 7

#: « S » pour stock : « C » est aux clés.
_PREFIXES = {CLE: "C", MATERIEL: "M", CONSOMMABLE: "S"}


# ── Lire pour écrire ─────────────────────────────────────────────────────────


def verrouiller(session: Session, objet_id: int) -> ObjetCommun:
    """L'objet, verrouillé et relu : qui attend lit ce que l'autre vient de poser."""
    objet = session.exec(
        select(ObjetCommun)
        .where(ObjetCommun.id == objet_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    return present_ou_404(objet, "Clé ou matériel introuvable")


def _exiger_actif(objet: ObjetCommun) -> None:
    if est_archivable("objet_commun", objet):
        raise HTTPException(409, "Cette fiche est aux Archives : ressortez-la d'abord.")


def _exiger_pret(objet: ObjetCommun) -> None:
    """Un consommable ne se prête pas : sorti « à rendre sous sept jours », il sonnerait."""
    if objet.nature == CONSOMMABLE:
        raise HTTPException(422, "Un consommable ne se rend pas : prenez-le dans le stock.")


def _exiger_qui_tombe_en_panne(objet: ObjetCommun) -> None:
    """« En panne » retirerait « J'en prends » d'un stock ; lever une panne reste permis."""
    if objet.nature == CONSOMMABLE:
        raise HTTPException(422, "Un consommable ne tombe pas en panne : corrigez son stock.")


def _exiger_stock(objet: ObjetCommun) -> None:
    if objet.nature != CONSOMMABLE:
        raise HTTPException(422, "Cette fiche n'est pas un stock de consommables.")


def _exiger_quantite(objet: ObjetCommun) -> None:
    """Zéro ne se dit que d'un stock : une clé sans exemplaire est perdue ou archivée."""
    mini, maxi = (0, STOCK_MAX) if objet.nature == CONSOMMABLE else (1, QUANTITE_MAX)
    if not mini <= objet.quantite <= maxi:
        raise HTTPException(422, f"La quantité va de {mini} à {maxi}.")


def _dehors(session: Session, objet_id: int) -> int:
    return session.exec(
        select(func.count())
        .select_from(DetentionObjet)
        .where(DetentionObjet.objet_id == objet_id, col(DetentionObjet.rendu_le).is_(None))
    ).one()


def _detention_ouverte(session: Session, objet: ObjetCommun, detention_id: int) -> DetentionObjet:
    """L'exemplaire dehors que le geste nomme. Rendu entre-temps par un autre : on le dit."""
    detention = ou_404(
        session, DetentionObjet, detention_id, "Exemplaire sorti", sous={"objet_id": objet.id}
    )
    session.refresh(detention)
    if detention.rendu_le is not None:
        raise HTTPException(409, "Cet exemplaire est déjà rendu : rafraîchissez la page.")
    return detention


def objet_de_la_detention(session: Session, detention_id: int) -> ObjetCommun:
    """L'objet, verrouillé, d'un geste qui ne nomme que l'exemplaire."""
    detention = ou_404(session, DetentionObjet, detention_id, "Exemplaire sorti")
    return verrouiller(session, detention.objet_id)


# ── La fiche ─────────────────────────────────────────────────────────────────


def _codes_json(codes: Optional[list[str]]) -> Optional[str]:
    """Ce que la clé ouvre, ou le périmètre du rangement, sous sa forme stockée. Vide : on ne
    sait pas, et on ne dit pas « toute la copropriété » à la place."""
    if not codes:
        return None
    connus = arbre()
    inconnus = [c for c in codes if c.strip().lower() not in connus]
    if connus and inconnus:
        raise HTTPException(422, f"Lieu inconnu : {', '.join(inconnus)}")
    return json.dumps(codes, ensure_ascii=False)


def _prochain_repere(session: Session, nature: str) -> str:
    """« C-04 » après « C-03 » : le plus grand numéro de la série, plus un."""
    prefixe = _PREFIXES[nature]
    pris = session.exec(
        select(ObjetCommun.repere).where(col(ObjetCommun.repere).like(f"{prefixe}-%"))
    ).all()
    numeros = [int(n) for r in pris if (n := r.split("-", 1)[1]).isdecimal()]
    return f"{prefixe}-{max(numeros, default=0) + 1:02d}"


def _enregistrer(session: Session, objet: ObjetCommun) -> None:
    """Valide la fiche ; le repère est unique, c'est la base qui le tient."""
    session.add(objet)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(409, "Ce repère est déjà pris : choisissez-en un autre.") from exc


#: Les champs qui portent des codes de périmètre, stockés en JSON.
_PERIMETRES = ("perimetre_cible", "rangement_perimetre")


def creer(session: Session, saisie: ObjetCree) -> ObjetCommun:
    champs = saisie.model_dump(exclude={"repere", "photos", *_PERIMETRES})
    objet = ObjetCommun(
        **champs,
        repere=saisie.repere or _prochain_repere(session, saisie.nature),
        **{champ: _codes_json(getattr(saisie, champ)) for champ in _PERIMETRES},
    )
    _exiger_quantite(objet)
    _enregistrer(session, objet)
    if saisie.photos:
        retoucher(session, objet, saisie.photos, [])
    return objet


def modifier(session: Session, objet_id: int, saisie: ObjetModifie) -> ObjetCommun:
    objet = verrouiller(session, objet_id)
    if saisie.en_panne:
        _exiger_qui_tombe_en_panne(objet)
    #  Compté AVANT de toucher la fiche : la requête enverrait un repère déjà pris à la base
    #  hors de `_enregistrer`, qui sait le dire.
    hors_de_place = objet.perdus + _dehors(session, objet_id)
    envoyes = saisie.model_dump(exclude_unset=True)
    for champ in _PERIMETRES:
        if champ in envoyes:
            setattr(objet, champ, _codes_json(envoyes.pop(champ)))
    #  Un champ obligatoire envoyé vide ne s'efface pas ; la note, si.
    for champ, valeur in envoyes.items():
        if valeur is not None or champ == "note":
            setattr(objet, champ, valeur)
    _exiger_quantite(objet)
    if objet.quantite < hors_de_place:
        raise HTTPException(
            422, "Des exemplaires sont sortis ou perdus : la quantité ne peut pas être plus petite."
        )
    objet.modifie_le = horloge.maintenant()
    _enregistrer(session, objet)
    return objet


def archiver(session: Session, objet_id: int, archivee: bool) -> None:
    objet = verrouiller(session, objet_id)
    if archivee and _dehors(session, objet_id):
        raise HTTPException(
            409,
            "Un exemplaire est encore dehors : enregistrez son retour ou sa perte avant d'archiver.",
        )
    objet.archive_manuel = archivee
    session.add(objet)
    session.commit()


def supprimer(session: Session, objet_id: int) -> None:
    """Définitif, et aux Archives seulement : l'historique et les photos partent avec."""
    objet = verrouiller(session, objet_id)
    if not est_archivable("objet_commun", objet):
        raise HTTPException(
            409, "Archivez d'abord cette fiche : la suppression se fait aux Archives."
        )
    effacer_apres_validation(session, parse_photos(objet.photos_urls))
    session.delete(objet)
    session.commit()


# ── Prendre, confier, rendre ─────────────────────────────────────────────────


def _retour_prevu(sortie: Sortie) -> Optional[date]:
    if sortie.sans_retour:
        return None
    aujourd_hui = horloge.aujourd_hui()
    if sortie.retour_prevu is None:
        return aujourd_hui + timedelta(days=RETOUR_PAR_DEFAUT_JOURS)
    exiger_a_venir(sortie.retour_prevu)
    return sortie.retour_prevu


def exiger_a_venir(jour: date) -> None:
    if jour < horloge.aujourd_hui():
        raise HTTPException(422, "La date de retour est déjà passée.")


def _vu(objet: ObjetCommun, acteur: Utilisateur) -> None:
    objet.vu_le = horloge.maintenant()
    objet.vu_par_id = acteur.id


def _terminer(detention: DetentionObjet, acteur: Utilisateur, *, perdu: bool = False) -> None:
    """La détention finit. Les coordonnées d'une personne extérieure ne servaient qu'à la
    joindre : elles partent tout de suite, son nom selon `conservation`."""
    detention.rendu_le = horloge.maintenant()
    detention.rendu_par_id = acteur.id
    detention.perdu = perdu
    detention.telephone = None
    detention.courriel = None


def _sortir(
    session: Session, objet_id: int, acteur: Utilisateur, sortie: Sortie, **detenteur
) -> ObjetCommun:
    """Un exemplaire quitte sa place, ou passe de main en main."""
    objet = verrouiller(session, objet_id)
    _exiger_actif(objet)
    _exiger_pret(objet)
    retour = _retour_prevu(sortie)
    if sortie.detention_id is not None:
        precedente = _detention_ouverte(session, objet, sortie.detention_id)
        _terminer(precedente, acteur)
        _vu(objet, acteur)
        session.add(precedente)
    elif not disponibles(objet, _dehors(session, objet_id)):
        raise HTTPException(409, "Plus aucun exemplaire à sa place : rafraîchissez la page.")
    session.add(
        DetentionObjet(objet_id=objet_id, saisi_par_id=acteur.id, retour_prevu=retour, **detenteur)
    )
    session.add(objet)
    _prevenir_detenteur(session, objet, acteur, detenteur.get("detenteur_id"), retour)
    session.commit()
    return objet


def _prevenir_detenteur(
    session: Session,
    objet: ObjetCommun,
    acteur: Utilisateur,
    compte_id: Optional[int],
    retour: Optional[date],
) -> None:
    """Qui reçoit un objet l'apprend ; qui se l'attribue lui-même le sait déjà.

    🔒 La cloche ne dit que le repère : ni ce que la clé ouvre, ni où elle se range. Sans lien :
    le détenteur n'est pas forcément du conseil, à qui l'écran est réservé."""
    if not compte_id or compte_id == acteur.id:
        return
    attendu = date_courte(retour) if retour else None
    sonner_systeme(
        session,
        "objet_commun",
        destinataire_id=compte_id,
        type="system",
        titre=f"{objet.repere} vous est confié",
        corps=(
            f"Le conseil syndical attend son retour le {attendu}."
            if attendu
            else "Le conseil syndical vous en laisse la garde, sans date de retour."
        ),
    )


def prendre(session: Session, objet_id: int, acteur: Utilisateur, sortie: Sortie) -> ObjetCommun:
    return _sortir(session, objet_id, acteur, sortie, detenteur_id=acteur.id)


def confier(session: Session, objet_id: int, acteur: Utilisateur, remise: Remise) -> ObjetCommun:
    designes = [remise.utilisateur_id, remise.prestataire_id, remise.personne_exterieure]
    if sum(d is not None for d in designes) != 1:
        raise HTTPException(422, "Désignez une personne ou une entreprise, et une seule.")
    if remise.utilisateur_id is not None:
        if not ou_404(session, Utilisateur, remise.utilisateur_id, "Compte").actif:
            raise HTTPException(422, "Ce compte est déjà fermé")
        detenteur = {"detenteur_id": remise.utilisateur_id}
    elif remise.prestataire_id is not None:
        exiger_prestataires(session, [remise.prestataire_id], [])
        detenteur = {"prestataire_id": remise.prestataire_id}
    else:
        detenteur = remise.personne_exterieure.model_dump()
    return _sortir(session, objet_id, acteur, remise, **detenteur)


def rendre(session: Session, detention_id: int, acteur: Utilisateur) -> ObjetCommun:
    objet = objet_de_la_detention(session, detention_id)
    detention = _detention_ouverte(session, objet, detention_id)
    _terminer(detention, acteur)
    _vu(objet, acteur)
    session.add_all([detention, objet])
    session.commit()
    return objet


def changer_retour(session: Session, detention_id: int, retour: Optional[date]) -> ObjetCommun:
    """Une nouvelle date relance le rappel ; sans date, la garde est permanente."""
    if retour is not None:
        exiger_a_venir(retour)
    objet = objet_de_la_detention(session, detention_id)
    detention = _detention_ouverte(session, objet, detention_id)
    detention.retour_prevu = retour
    detention.rappele_le = None
    session.add(detention)
    session.commit()
    return objet


# ── Le stock d'un consommable ────────────────────────────────────────────────


def consommer(session: Session, objet_id: int, acteur: Utilisateur) -> ObjetCommun:
    """« J'en prends » : un de moins. Qui l'a pris ne se note pas, il ne le rendra pas :
    la fiche dit quand on a vu le stock, sans nom (#4420)."""
    objet = verrouiller(session, objet_id)
    _exiger_actif(objet)
    _exiger_stock(objet)
    if not objet.quantite:
        raise HTTPException(409, "Le stock est épuisé : rafraîchissez la page.")
    objet.quantite -= 1
    objet.vu_le = horloge.maintenant()
    objet.vu_par_id = None
    session.add(objet)
    session.commit()
    return objet


def reapprovisionner(
    session: Session, objet_id: int, acteur: Utilisateur, nombre: int
) -> ObjetCommun:
    objet = verrouiller(session, objet_id)
    _exiger_actif(objet)
    _exiger_stock(objet)
    objet.quantite += nombre
    _exiger_quantite(objet)
    _vu(objet, acteur)
    session.add(objet)
    session.commit()
    return objet


# ── La tournée ───────────────────────────────────────────────────────────────


def marquer_vu(session: Session, objet_id: int, acteur: Utilisateur) -> ObjetCommun:
    objet = verrouiller(session, objet_id)
    _exiger_actif(objet)
    _vu(objet, acteur)
    session.add(objet)
    session.commit()
    return objet


def perdre(
    session: Session, objet_id: int, acteur: Utilisateur, detention_id: Optional[int]
) -> ObjetCommun:
    """Un exemplaire introuvable : celui que quelqu'un avait, ou un qui n'est plus à sa place."""
    objet = verrouiller(session, objet_id)
    _exiger_actif(objet)
    _exiger_pret(objet)
    if detention_id is not None:
        detention = _detention_ouverte(session, objet, detention_id)
        _terminer(detention, acteur, perdu=True)
        session.add(detention)
    elif not disponibles(objet, _dehors(session, objet_id)):
        raise HTTPException(409, "Plus aucun exemplaire à sa place : rafraîchissez la page.")
    objet.perdus += 1
    session.add(objet)
    session.commit()
    return objet


def retrouver(session: Session, objet_id: int, acteur: Utilisateur) -> ObjetCommun:
    objet = verrouiller(session, objet_id)
    _exiger_actif(objet)
    if not objet.perdus:
        raise HTTPException(409, "Aucun exemplaire n'est perdu : rafraîchissez la page.")
    objet.perdus -= 1
    _vu(objet, acteur)
    session.add(objet)
    session.commit()
    return objet


__all__ = [
    "RETOUR_PAR_DEFAUT_JOURS",
    "archiver",
    "changer_retour",
    "confier",
    "consommer",
    "creer",
    "marquer_vu",
    "modifier",
    "perdre",
    "prendre",
    "reapprovisionner",
    "rendre",
    "retrouver",
    "supprimer",
    "verrouiller",
]
