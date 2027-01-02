"""Un logement a déjà un locataire : le conseil confirme-t-il celui qui s'ajoute (#4456) ?

Deux questions, l'une dans l'autre :

- `deja_loue` : quelqu'un d'autre tient-il l'un de ces lots, par un lien ou par un bail que rien n'a
  terminé ? Le fichier des lots, qui ne dit rien de la personne, ne donne d'office qu'un logement où
  la réponse est non (`rattachement_locataire.lots_d_office`) ;
- `qui_fait_attendre` : lot par lot, qui fait attendre le nouveau ? Les autres chemins la lisent — le
  bail ou le logement de son bailleur (`rattachement_bailleur`), sa réponse dans « Mes lots »
  (`second_locataire/reponse`). Quelqu'un de son nom de famille est de son foyer. Le foyer se juge
  sur ceux qui habitent là ; un locataire attendu ne compte que si personne n'y est.

« Est-ce son bail ? » se demande à `nom_du_bail`. Ce qui attend se décide dans « Deux locataires sur
un même lot » quand le cas y est (`detection.se_decide_a_l_ecran`) ; sinon l'alerte nomme un autre
geste.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Optional

from sqlmodel import Session

from app.models.core import LocationBail, Utilisateur
from app.utils.locataire_du_bail import baux_saisis_pour
from app.utils.nom_du_bail import dit_nom_et_prenom, du_meme_nom, est_son_bail, porte_ce_nom
from app.utils.rattachement_locataire import _deja_loue
from app.utils.second_locataire.personnes import (
    Personne,
    habitants,
    locataires_attendus,
    locataires_en_place,
)


def deja_loue(session: Session, user: Utilisateur, lot_ids: Iterable[int]) -> bool:
    """Un AUTRE que lui tient-il l'un de ces lots ? Là où un bail répond pour elle, la question ne
    se pose pas (#3778) ; celui d'un partant, ou sans nom, compte.

    Répond pour elle un bail qui dit ses nom ET prénom. Seul, son nom de famille répond si personne
    d'autre ne loue ce lot ni n'y est attendu. Celui d'un parent, qui reste à lui, répond à la même
    condition (#4496), et si aucune sortie n'y est écrite : un lot donné d'office ne finit pas avec
    le bail d'un autre. « Personne d'autre » : aucun autre foyer en place ; attendu, un parent compte
    aussi, car le locataire d'avant est encore là."""
    ids = list(lot_ids)
    siens, du_foyer = (baux_saisis_pour(session, user, ids, elle_repond=r) for r in (False, True))
    a_elle = {b.id for b in siens}
    en_place = [p for p in locataires_en_place(session) if not _de_son_foyer(user, p)]
    attendus = [p for p in locataires_attendus(session, ids) if not a_elle & {b.id for b in p.baux}]
    a_d_autres = {i for p in [*en_place, *attendus] for i in p.lots}

    def repond(bail: LocationBail) -> bool:
        if dit_nom_et_prenom(bail, user):
            return True
        finit = bail.id not in a_elle and bail.date_sortie_reelle is not None
        return bail.lot_id not in a_d_autres and not finit

    saisis = [b for b in du_foyer if repond(b)]
    return _deja_loue(session, _sans_bail_a_son_nom(session, user, ids, saisis), user.id)


def _sans_bail_a_son_nom(
    session: Session, user: Utilisateur, lot_ids: Iterable[int], saisis: list[LocationBail]
) -> list[int]:
    """Ceux de ces lots où aucun de ces baux, `saisis` à son nom, ne répond pour elle — même un bail
    qui attend son jour : il la rejoint, et le lot suit à sa date
    (`rattachement_locataire.rejoindre`). Un bail qui finit et ne dit que son nom de famille ne
    répond pas si quelqu'un d'autre est là, ou attendu."""
    ids = list(lot_ids)
    finissent = {
        b.lot_id for b in saisis if b.date_sortie_reelle is not None and not porte_ce_nom(b, user)
    }
    if finissent:
        finissent &= {i for p in _locataires(session, ids) if not p.est(user) for i in p.lots}
    siens = {b.lot_id for b in saisis} - finissent
    return [i for i in ids if i not in siens]


def _locataires(session: Session, lot_ids: Iterable[int]) -> list[Personne]:
    """Ceux qui louent, et ceux qui attendent le départ du précédent ; un partant n'en est plus."""
    return [*locataires_en_place(session), *locataires_attendus(session, lot_ids)]


def _de_son_foyer(user: Utilisateur, personne: Personne) -> bool:
    if personne.compte:
        return personne.est(user) or du_meme_nom(user, personne.famille)
    return any(est_son_bail(b, user) for b in personne.baux)


def lots_d_un_parent(session: Session, user: Utilisateur, lot_ids: Iterable[int]) -> set[int]:
    """Ceux de ces lots où vit déjà quelqu'un d'autre de son nom de famille — ou peut-être : un
    bail qui n'y dit pas de prénom, ou pas de nom, compte aussi."""

    def elle(p: Personne) -> bool:
        return p.est(user) if p.compte else all(dit_nom_et_prenom(b, user) for b in p.baux)

    def parent(p: Personne) -> bool:
        return not p.famille or (not elle(p) and _de_son_foyer(user, p))

    return {i for p in habitants(session, lot_ids) if parent(p) for i in p.lots}


def un_parent_y_est(session: Session, user: Utilisateur, bail: LocationBail) -> bool:
    """Quelqu'un d'autre de son nom de famille loue-t-il le lot de ce bail, ou y est-il attendu ? Ce
    bail-là ne se compte pas lui-même ; un partant n'y est plus."""
    return any(
        bail.lot_id in p.lots and not p.est(user) and _de_son_foyer(user, p)
        for p in _locataires(session, [bail.lot_id])
        if p.compte or bail.id not in {b.id for b in p.baux}
    )


def qui_fait_attendre(
    session: Session, user: Utilisateur, lot_ids: Iterable[int], saisis: list[LocationBail]
) -> dict[int, list[Personne]]:
    """Par lot, les locataires qui font attendre celui-ci ; un lot absent est libre pour lui.

    `saisis` : ses baux, ceux-là mêmes qui la rejoindront (`baux_saisis_pour`). Un lot
    n'attend pas quand un seul de ceux qui y vivent est de son foyer — ou, si personne n'y vit, un
    seul de ceux qui y sont attendus —, ni quand un bail y est saisi à son nom
    (`_sans_bail_a_son_nom`). Un bail dont personne n'a saisi le nom ne désigne personne ; un partant
    n'est plus en place (`personnes`).
    """
    ids = set(_sans_bail_a_son_nom(session, user, lot_ids, saisis))
    if not _deja_loue(session, list(ids), user.id):
        return {}
    en_place = [p for p in locataires_en_place(session) if p.famille]
    attendus = [p for p in locataires_attendus(session, ids) if p.famille]
    attendent: dict[int, list[Personne]] = {}
    for lot_id in sorted(ids):
        presents = [p for p in en_place if lot_id in p.lots] or [
            p for p in attendus if lot_id in p.lots
        ]
        if presents and not any(_de_son_foyer(user, p) for p in presents):
            attendent[lot_id] = presents
    return attendent


def reunir(attendent: dict[int, list[Personne]]) -> list[Personne]:
    """Ces personnes, chacune une fois, toujours dans le même ordre."""
    par_ref = {p.ref: p for presents in attendent.values() for p in presents}
    return [par_ref[ref] for ref in sorted(par_ref)]


def a_confirmer(
    session: Session,
    user: Utilisateur,
    lot_ids: Iterable[int],
    saisis: Optional[list[LocationBail]] = None,
) -> list[Personne]:
    """Tous ceux qui le font attendre sur ces lots ; vide : rien ne s'y oppose. `saisis` : ses baux,
    s'ils se cherchent sur plus que ces lots."""
    ids = list(lot_ids)
    saisis = baux_saisis_pour(session, user, ids) if saisis is None else saisis
    return reunir(qui_fait_attendre(session, user, ids, saisis))


__all__ = [
    "a_confirmer",
    "deja_loue",
    "lots_d_un_parent",
    "qui_fait_attendre",
    "reunir",
    "un_parent_y_est",
]
