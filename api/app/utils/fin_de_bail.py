"""La fin d'un bail — tout de suite, ou à la date de sortie enregistrée (#4132).

## Pourquoi

« Terminer » avec une date à venir éteignait les accès le jour même : un départ enregistré le 5
pour le 31 laissait le locataire trois semaines sans badge, et celui qui le remplaçait les
recevait avant d'être entré.

- **Une date passée, ou celle du jour** : le bail se termine tout de suite.
- **Une date à venir** : elle s'enregistre, et c'est tout. Le bail court encore, `en_cours_sortie`,
  avec sa sortie dans `date_sortie_reelle` ; le locataire garde lot, badges et coordonnées, le
  jour du déménagement COMPRIS. `eteindre_les_baux_echus` le termine la nuit suivante.
- **Avant ce jour, elle s'annule** (`annuler_sortie`) : le bail reprend tel quel.
- `date_sortie_prevue` n'est qu'une indication : elle n'éteint rien.
- Chaque geste qui écrit ou efface une sortie à venir la REND, et la route en prévient le
  locataire (`utils/sortie_avis.prevenir`).

Le remplaçant d'un départ à venir ATTEND son entrée (`utils/baux_en_cours`). Les badges de l'ancien
lui passent au départ s'il est entré ; sinon ils reviennent au bailleur, qui les remettra.
"""

from __future__ import annotations

import logging
from collections.abc import Collection, Iterable
from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, NatureGeste, StatutBail
from app.models.core import Utilisateur
from app.utils import horloge
from app.utils.acces_bail import adopter_declares
from app.utils.acces_passation import (
    laisser_a_son_autre_bail,
    passer_au_suivant,
    rendre_a_la_fin,
)
from app.utils.baux_en_cours import entres_apres_attente
from app.utils.baux_en_cours import suivants as baux_suivants
from app.utils.historique_bail import (
    Parole,
    changement,
    dernier_changement,
    gestes,
    tracer,
)
from app.utils.locataire_du_bail import effacer_contact, meme_locataire
from app.utils.rattachement_locataire import delier_locataire, poser_le_lien
from app.utils.sortie_avis import Sortie

logger = logging.getLogger("hostachy.fin_de_bail")

#: L'identifiant de la tâche permanente (`main.py`, `TACHES_PERMANENTES`).
ID_TACHE = "fin_des_baux_echus"


def _a_venir(jour: Optional[date]) -> bool:
    return jour is not None and jour > horloge.aujourd_hui()


def mettre_fin(
    session: Session,
    bail: LocationBail,
    date_sortie: Optional[date],
    acteur: Utilisateur,
    parole: Optional[Parole] = None,
) -> list[Sortie]:
    """LE geste « Terminer » : enregistre la sortie à venir, ou termine le bail. Ne committe pas.

    `parole` : c'est le LOCATAIRE qui rend le lot, avec son motif (#4055)."""
    if bail.statut == StatutBail.termine:
        _terminer(session, bail, date_sortie, acteur, parole=parole)
    elif _a_venir(date_sortie):
        if any(b.date_entree < date_sortie for b in baux_suivants(session, bail)):
            raise HTTPException(
                409,
                "Un autre locataire entre sur ce lot avant cette date : "
                "corrigez d'abord sa date d'entrée",
            )
        return _ecrire_sortie(session, bail, date_sortie, acteur)
    else:
        suivants = _remplacants_entres(session, [bail])
        _finir(session, [(bail, date_sortie)], suivants, acteur, parole)
        _faire_entrer(session, suivants.values())
    return []


def remplacer(
    session: Session,
    anciens: Iterable[LocationBail],
    nouveaux: Collection[LocationBail],
    date_entree: Optional[date],
    acteur: Utilisateur,
) -> list[Sortie]:
    """Les nouveaux baux, déjà en base, prennent la suite des anciens au jour de l'entrée.

    Entrée à venir : l'ancien part ce jour-là — ou avant, si sa sortie l'était déjà — et le
    nouveau attend. Ne committe pas."""
    if not _a_venir(date_entree):
        par_lot = {b.lot_id: b for b in nouveaux}
        _finir(session, [(b, date_entree) for b in anciens], par_lot, acteur)
        return []
    arrivants = {b.lot_id: b.id for b in nouveaux}
    sorties: list[Sortie] = []
    for bail in anciens:
        if bail.date_sortie_reelle is None or bail.date_sortie_reelle > date_entree:
            sorties += _ecrire_sortie(
                session, bail, date_entree, acteur, arrivants.get(bail.lot_id)
            )
    for bail in nouveaux:
        adopter_declares(session, bail)
    return sorties


def _ecrire_sortie(
    session: Session,
    bail: LocationBail,
    jour: Optional[date],
    acteur: Utilisateur,
    arrivant_id: Optional[int] = None,
) -> list[Sortie]:
    """Le locataire partira ce jour-là, ou reste (`None`) : la date et sa trace, rien d'autre
    ne bouge. `arrivant_id` : le bail dont l'arrivée écrit cette sortie (`defaire_l_arrivee`)."""
    avant = bail.date_sortie_reelle
    if avant == jour:
        return []
    bail.date_sortie_reelle = jour
    bail.statut = StatutBail.en_cours_sortie if jour else StatutBail.actif
    bail.mis_a_jour_le = horloge.maintenant()
    session.add(bail)
    sortie = changement("date_sortie_reelle", avant, jour)
    if arrivant_id:
        sortie["arrivant"] = arrivant_id
    tracer(session, bail, NatureGeste.corrige, acteur.id, [sortie])
    return [Sortie(bail, jour)]


def annuler_sortie(session: Session, bail: LocationBail, acteur: Utilisateur) -> list[Sortie]:
    """Le locataire reste : la sortie enregistrée s'efface, le bail reprend tel quel — 409 sinon.

    Rien n'avait bougé, il n'y a donc que la date à reprendre. Un arrivant attendu sur ce lot
    attendrait un départ qui n'aura pas lieu : son bail se retire d'abord. Ne committe pas."""
    if bail.statut == StatutBail.termine or not _a_venir(bail.date_sortie_reelle):
        raise HTTPException(409, "Aucune sortie à venir n'est enregistrée sur ce bail")
    if baux_suivants(session, bail):
        raise HTTPException(
            409,
            "Un autre locataire est déjà attendu sur ce lot : "
            "terminez ou supprimez d'abord son bail",
        )
    return _ecrire_sortie(session, bail, None, acteur)


def defaire_l_arrivee(
    session: Session, arrivant: LocationBail, acteur: Utilisateur
) -> list[Sortie]:
    """Ce bail va être supprimé : la sortie que SON arrivée avait écrite se défait.

    L'occupant retrouve ce qu'il avait — aucune sortie, ou celle d'avant. Une sortie écrite
    par quelqu'un, avant l'arrivée ou depuis, reste : c'est une décision. La dernière ligne de
    l'historique qui touche la sortie dit de qui elle vient. Ne committe pas."""
    occupants = session.exec(
        select(LocationBail).where(
            LocationBail.lot_id == arrivant.lot_id,
            LocationBail.id != arrivant.id,
            LocationBail.statut != StatutBail.termine,
            col(LocationBail.date_sortie_reelle).is_not(None),
        )
    ).all()
    traces = gestes(session, [b.id for b in occupants])
    sorties: list[Sortie] = []
    for bail in occupants:
        sortie = dernier_changement(traces[bail.id], "date_sortie_reelle")
        if sortie and sortie.get("arrivant") == arrivant.id:
            avant = sortie["avant"]
            jour = date.fromisoformat(avant) if avant else None
            sorties += _ecrire_sortie(session, bail, jour, acteur)
    return sorties


def _terminer(
    session: Session,
    bail: LocationBail,
    date_sortie: Optional[date],
    acteur: Optional[Utilisateur],
    lots_remplaces: Collection[int] = (),
    parole: Optional[Parole] = None,
) -> list[tuple[str, object]]:
    """Le bail finit : ses badges reviennent au bailleur (`utils/acces_passation`), le courriel
    et le téléphone du locataire s'effacent, son nom reste (`effacer_contact`). Rend les badges
    revenus.

    Le badge d'un AUTRE lot, que ce locataire loue encore, lui reste (#3968) — sauf si ce lot
    est de `lots_remplaces`, loués à un autre au même moment : il suivra leur bail.

    Parti, il n'est plus « locataire du lot » : son lien s'éteint — au remplacement, `_finir`
    en juge. `acteur` vide : la date est venue, personne ne l'a fait à la main."""
    acteur_id = acteur.id if acteur else None
    rendus = rendre_a_la_fin(session, bail, acteur_id)
    effacer_contact(bail)
    bail.statut = StatutBail.termine
    avant, bail.date_sortie_reelle = (
        bail.date_sortie_reelle,
        date_sortie or horloge.aujourd_hui(),
    )
    bail.mis_a_jour_le = horloge.maintenant()
    session.add(bail)
    #  Parti au jour enregistré : la date se dit, elle n'a pas changé.
    avant = None if avant == bail.date_sortie_reelle else avant
    tracer(
        session,
        bail,
        NatureGeste.rendu_par_locataire if parole else NatureGeste.termine,
        acteur_id,
        [changement("date_sortie_reelle", avant, bail.date_sortie_reelle)],
        parole=parole or Parole(),
    )
    if bail.locataire_id and bail.lot_id not in lots_remplaces:
        delier_locataire(session, bail.locataire_id, bail.lot_id)
    ailleurs = [(cle, o) for cle, o in rendus if o.lot_id not in lots_remplaces]
    laisser_a_son_autre_bail(session, ailleurs, bail, acteur)
    return rendus


def _remplacants_entres(
    session: Session, partants: Collection[LocationBail]
) -> dict[int, LocationBail]:
    """`{lot: le bail qui suit ce départ}` — ceux dont le locataire est entré."""
    return {
        suivant.lot_id: suivant
        for partant in partants
        for suivant in reversed(baux_suivants(session, partant))
        if suivant not in partants and not _a_venir(suivant.date_entree)
    }


def _faire_entrer(session: Session, baux: Iterable[LocationBail]) -> None:
    """Inscrit pendant qu'il attendait, il n'avait que son bail (`rattacher_lots_declares`) :
    à son jour d'entrée le lot est à lui, donc ce qui se lit par le lot aussi."""
    for bail in baux:
        if bail.locataire_id:
            poser_le_lien(session, bail.locataire_id, [bail.lot_id])


def _finir(
    session: Session,
    fins: Iterable[tuple[LocationBail, Optional[date]]],
    suivants: dict[int, LocationBail],
    acteur: Optional[Utilisateur],
    parole: Optional[Parole] = None,
) -> None:
    """Terminer ces baux ENSEMBLE, et passer leurs badges aux baux qui les suivent (#3958)."""
    #  Par lot : les baux remplacés ; et les badges rendus, au lot qu'ILS ouvrent. Ceux qui
    #  ouvrent un lot que personne ne reprend, par bail remplacé.
    remplaces: dict[int, list[LocationBail]] = {}
    rendus: dict[int, list[tuple[str, object]]] = {}
    ailleurs: dict[int, list[tuple[str, object]]] = {}
    for ancien, jour in fins:
        for cle, objet in _terminer(session, ancien, jour, acteur, suivants.keys(), parole):
            #  Un badge remis par le bail d'un lot peut ouvrir un AUTRE lot repris ici.
            ouvert = objet.lot_id or ancien.lot_id
            if ouvert in suivants:
                rendus.setdefault(ouvert, []).append((cle, objet))
            else:
                ailleurs.setdefault(ancien.id, []).append((cle, objet))
        remplaces.setdefault(ancien.lot_id, []).append(ancien)
    session.flush()
    for lot_id, bail in suivants.items():
        adopter_declares(session, bail)
        passer_au_suivant(session, rendus.get(lot_id, []), bail, acteur)
        for ancien in remplaces.get(lot_id, []):
            if meme_locataire(session, ancien, bail):
                #  Ressaisie, la personne n'est pas partie : elle garde aussi le badge d'un
                #  autre lot, que son ancien bail lui avait remis (#3968).
                passer_au_suivant(session, ailleurs.get(ancien.id, []), bail, acteur)
            elif ancien.locataire_id:
                #  Parti, il n'est plus « locataire du lot » : sinon il resterait porteur des
                #  badges remis à son successeur (`utils/porteurs_acces`).
                delier_locataire(session, ancien.locataire_id, lot_id)


def eteindre_les_baux_echus(session: Optional[Session] = None) -> int:
    """La tâche permanente : chaque bail dont le jour de sortie est PASSÉ se termine.

    `<` : le jour de la sortie est compris, et un passage manqué se rattrape au suivant. Elle
    donne aussi son lot à l'arrivant dont le jour est venu. Rend le nombre de baux terminés.
    ⚠️ Ne lève jamais — mais l'échec s'écrit en ERREUR : des accès restent ouverts."""
    from app import contexte

    propre = session is None
    session = session or contexte.nouvelle_session()
    try:
        echus = session.exec(
            select(LocationBail)
            .where(
                LocationBail.statut != StatutBail.termine,
                col(LocationBail.date_sortie_reelle) < horloge.aujourd_hui(),
            )
            .order_by(col(LocationBail.id))
            .with_for_update()
        ).all()
        if echus:
            suivants = _remplacants_entres(session, echus)
            _finir(session, [(b, b.date_sortie_reelle) for b in echus], suivants, None)
            #  Sans limite de date : une extinction très en retard fait entrer l'arrivant.
            _faire_entrer(session, suivants.values())
        #  Et celui dont le jour est venu, que l'ancien parte ce soir ou soit parti plus tôt.
        _faire_entrer(session, entres_apres_attente(session))
        ids = ",".join(str(b.id) for b in echus)
        session.commit()
        if echus:
            logger.info("Baux terminés à leur date de sortie : %s", ids)
        return len(echus)
    except Exception:  # la tâche planifiée ne meurt pas
        session.rollback()
        logger.exception("Fin des baux échus non faite : leurs accès restent ouverts")
        return 0
    finally:
        if propre:
            session.close()


def enregistrer(planificateur) -> None:
    """La tâche permanente, à la dixième minute de chaque heure, pour chaque copropriété.

    Celle de minuit fait le travail ; les autres rattrapent un redémarrage à ce moment-là, qui
    laisserait sinon les accès ouverts un jour de plus (`utils/rattrapage`)."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(eteindre_les_baux_echus, "fin_des_baux_echus"),
        "cron",
        minute=10,
        id="fin_des_baux_echus",
    )


__all__ = [
    "ID_TACHE",
    "annuler_sortie",
    "defaire_l_arrivee",
    "enregistrer",
    "eteindre_les_baux_echus",
    "mettre_fin",
    "remplacer",
]
