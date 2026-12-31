"""Un logement a déjà un locataire : le conseil confirme-t-il celui qui s'ajoute (#4456) ?

La seule règle, lue par les chemins qui rattachent un locataire : le bail ou le logement de son
bailleur (`rattachement_bailleur`), et sa réponse dans « Mes lots »
(`rattachement_locataire.attend_le_conseil`). Celui du fichier des lots, plus strict, ne donne
d'office qu'un logement libre (`rattachement_locataire._deja_loue`).

Qui est là se lit comme l'écran « Deux locataires sur un même lot » le lit (`personnes`) : ce qui
attend le conseil est ce qu'il y voit.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Optional

from sqlmodel import Session

from app.models.bailleur import LocationBail
from app.models.core import Utilisateur
from app.utils.nom_valide import nom_de
from app.utils.rapprochement_noms import meme_famille
from app.utils.second_locataire.personnes import Personne, locataires_en_place, porte_ce_nom

#: Le même nom de famille dispense-t-il de la confirmation ? À `False`, le conseil confirme toujours.
MEME_NOM_SUFFIT = True


def _du_meme_nom(user: Utilisateur, famille: Optional[str]) -> bool:
    return MEME_NOM_SUFFIT and meme_famille(nom_de(user)[0], famille)


def bail_d_un_autre(user: Utilisateur, bail: LocationBail) -> bool:
    """Ce bail sans compte porte-t-il un autre nom que le sien ? Sans nom saisi, non."""
    return (
        bool(bail.locataire_nom)
        and not porte_ce_nom(bail, user)
        and not _du_meme_nom(user, bail.locataire_nom)
    )


def a_confirmer(session: Session, user: Utilisateur, lot_ids: Iterable[int]) -> list[Personne]:
    """Les locataires en place qui font attendre celui-ci ; vide : rien ne s'y oppose.

    Un lot n'attend pas quand un bail le nomme déjà, ni quand l'un de ceux qui y vivent porte son
    nom : c'est son foyer. Un bail dont personne n'a saisi le nom ne désigne personne.
    """
    ids = set(lot_ids)
    ici = [p for p in locataires_en_place(session) if p.lots & ids and p.famille]
    attendus: dict[str, Personne] = {}
    for lot_id in ids:
        presents = [p for p in ici if lot_id in p.lots]
        connu = any(
            p.compte.id == user.id if p.compte else any(porte_ce_nom(b, user) for b in p.baux)
            for p in presents
        )
        if not connu and not any(_du_meme_nom(user, p.famille) for p in presents):
            attendus |= {p.ref: p for p in presents}
    return [attendus[ref] for ref in sorted(attendus)]


__all__ = ["MEME_NOM_SUFFIT", "a_confirmer", "bail_d_un_autre"]
