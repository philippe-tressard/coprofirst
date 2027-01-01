"""Un logement a déjà un locataire : le conseil confirme-t-il celui qui s'ajoute (#4456) ?

Deux questions, l'une dans l'autre :

- `deja_loue` : quelqu'un d'autre tient-il l'un de ces lots, par un lien ou par un bail que rien n'a
  terminé ? Le fichier des lots, qui ne dit rien de la personne, ne donne d'office qu'un logement où
  la réponse est non (`rattachement_locataire.lots_d_office`) ;
- `a_confirmer` : parmi eux, qui fait attendre le nouveau ? Les autres chemins la lisent — le bail ou
  le logement de son bailleur (`rattachement_bailleur`), sa réponse dans « Mes lots »
  (`rattachement_locataire.attend_le_conseil`). Quelqu'un de son nom de famille est de son foyer.

« Est-ce son bail ? » se demande à `nom_du_bail`. Ce qui attend se décide dans « Deux locataires sur
un même lot » quand le cas y est (`detection.se_decide_a_l_ecran`) ; sinon l'alerte nomme un autre
geste.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlmodel import Session

from app.models.core import Utilisateur
from app.utils.locataire_du_bail import baux_saisis_pour
from app.utils.nom_du_bail import du_meme_nom, est_son_bail
from app.utils.rattachement_locataire import _deja_loue
from app.utils.second_locataire.personnes import Personne, locataires_en_place


def deja_loue(session: Session, user: Utilisateur, lot_ids: Iterable[int]) -> bool:
    """Un AUTRE que lui tient-il l'un de ces lots ? Le bail saisi à son nom est le sien (#3778) ;
    celui d'un partant, ou sans nom, compte."""
    ids = list(lot_ids)
    siens = [b.id for b in baux_saisis_pour(session, user, ids)]
    return _deja_loue(session, ids, user.id, sauf_baux=siens)


def _de_son_foyer(user: Utilisateur, personne: Personne) -> bool:
    if personne.compte:
        return personne.est(user) or du_meme_nom(user, personne.famille)
    return any(est_son_bail(b, user) for b in personne.baux)


def a_confirmer(session: Session, user: Utilisateur, lot_ids: Iterable[int]) -> list[Personne]:
    """Les locataires en place qui font attendre celui-ci ; vide : rien ne s'y oppose.

    Un lot n'attend pas quand un seul de ceux qui y vivent est de son foyer. Un bail dont personne
    n'a saisi le nom ne désigne personne ; un partant n'est plus en place (`personnes`).
    """
    ids = set(lot_ids)
    if not deja_loue(session, user, ids):
        return []
    ici = [p for p in locataires_en_place(session) if p.lots & ids and p.famille]
    attendus: dict[str, Personne] = {}
    for lot_id in ids:
        presents = [p for p in ici if lot_id in p.lots]
        if not any(_de_son_foyer(user, p) for p in presents):
            attendus |= {p.ref: p for p in presents}
    return [attendus[ref] for ref in sorted(attendus)]


__all__ = ["a_confirmer", "deja_loue"]
