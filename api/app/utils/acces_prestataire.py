"""Le badge d'un PRESTATAIRE — ni lot, ni compte : une fiche du carnet (18/12/2026).

## La demande

> « Certains prestataires, par exemple le ménage et la maintenance des ascenseurs, ont
>   des badges. Je vais les saisir manuellement, ils n'ont pas de lots ni d'accès à
>   l'application. »

Un badge appartient au LOT (#1194), et ses porteurs s'en déduisent. Celui d'un
prestataire n'appartient à aucun lot : il désigne la fiche de l'entreprise
(`Vigik.prestataire_id`), tenue au carnet d'entretien — jamais un nom tapé, qui
divergerait de l'annuaire au premier changement de raison sociale.

## Les règles

| | Badge de lot | Badge de prestataire |
|---|---|---|
| ce qui le rattache | un lot, ou qui l'a en main | la fiche du prestataire, **seule** |
| ce qu'il ouvre | déduit des bâtiments des lots | **choisi par le conseil** — rien ne se déduit |
| accès fixes (portillons) | ajoutés à un Vigik actif qui ouvre un bâtiment | **idem** (`completer_acces`) |
| constat | jugé sur ses lots | non jugé sur des lots ; signalé si le prestataire est archivé |
| porteurs (« Mes lots & accès ») | les copropriétaires du lot | personne : il n'a pas de compte |

🔒 **Exclusif** : un badge de prestataire n'a ni lot ni « en main ». Les mêler ferait
lire au constat les lots d'un résident pour juger le badge d'une entreprise, et
montrerait ce badge dans l'espace de ce résident. La règle vit ici, opposée à la
création ET à la correction.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session

from app.models.prestataires import Prestataire
from app.utils.archivage import est_archivable
from app.utils.recuperer import ou_404


def prestataire_actif(session: Session, prestataire_id: int) -> Prestataire:
    """La fiche désignée — 404 si elle n'existe pas, 422 si elle est archivée.

    Un prestataire archivé a quitté l'annuaire : lui remettre un badge serait une
    saisie à contre-temps, que le conseil corrige en ressortant d'abord la fiche.
    """
    prestataire = ou_404(session, Prestataire, prestataire_id, "Prestataire")
    if est_archivable("prestataire", prestataire):
        raise HTTPException(
            422, "Ce prestataire est archivé : le ressortir avant de lui remettre un badge"
        )
    return prestataire


def exiger_detenteur(
    session: Session,
    lot_id: Optional[int],
    porteur_id: Optional[int],
    prestataire_id: Optional[int],
) -> None:
    """À la création : un lot, un porteur ou un prestataire — et le prestataire SEUL."""
    if prestataire_id:
        if lot_id or porteur_id:
            raise HTTPException(422, "Un badge de prestataire n'a ni lot ni porteur")
        prestataire_actif(session, prestataire_id)
    elif not lot_id and not porteur_id:
        raise HTTPException(422, "Lot, porteur ou prestataire requis")


def corriger_detenteur(
    session: Session,
    objet,
    lot_id: Optional[int],
    porteur_id: Optional[int],
    prestataire_id: Optional[int],
) -> None:
    """À la correction : `None` ne change rien, `0` délie le prestataire.

    Désigner un prestataire DÉTACHE l'objet de son lot et de qui l'avait en main
    (le locataire et le bail compris) : la correction qui fait passer un badge d'un
    ménage au ménage de l'immeuble ne laisse pas l'ancien porteur le voir. À
    appeler AVANT le report des autres champs, qui peuvent rattacher de nouveau ;
    `verifier_exclusif` juge l'objet une fois tout reporté.
    """
    if prestataire_id is None:
        return
    if not prestataire_id:
        objet.prestataire_id = None
        return
    if lot_id or porteur_id:
        raise HTTPException(422, "Un badge de prestataire n'a ni lot ni porteur")
    if prestataire_id != objet.prestataire_id:
        prestataire_actif(session, prestataire_id)
    objet.prestataire_id = prestataire_id
    objet.lot_id = None
    objet.user_id = None
    objet.chez_locataire = False
    objet.bail_id = None


def verifier_exclusif(objet) -> None:
    """L'objet corrigé, tout reporté : un prestataire, ou un lot et un porteur — pas les deux."""
    if objet.prestataire_id and (objet.lot_id or objet.user_id):
        raise HTTPException(422, "Un badge de prestataire n'a ni lot ni porteur")


def noms_des_prestataires(session: Session, objets) -> dict[int, str]:
    """`{id du prestataire: son nom}` pour ces objets — lus une fois pour la liste."""
    from app.utils.recuperer import precharger

    ids = {o.prestataire_id for o in objets if o.prestataire_id}
    if not ids:
        return {}
    return {p.id: p.nom for p in precharger(session, Prestataire, ids)}


def archives_parmi(session: Session, objets) -> set[int]:
    """Les objets dont le prestataire est ARCHIVÉ — un badge à reprendre."""
    from app.utils.recuperer import precharger

    ids = {o.prestataire_id for o in objets if o.prestataire_id}
    archives = {
        p.id for p in precharger(session, Prestataire, ids) if est_archivable("prestataire", p)
    }
    return {o.id for o in objets if o.prestataire_id in archives}
