"""Un bâtiment a un seul périmètre actif — la règle, et son refus (#4368).

Seule la duplication d'une branche la vérifiait (`patrimoine_branche`) : créer un nœud, le
modifier ou le réactiver posait un second périmètre sur le même bâtiment, et
`arbre.perimetre_du_batiment` choisissait alors l'un des deux.

Un nœud désactivé garde son bâtiment : un autre peut le prendre, et c'est la réactivation qui
est refusée ensuite.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models.perimetre import Perimetre


def exiger_batiment_libre(
    session: Session, batiment_id: Optional[int], *, sauf_id: Optional[int] = None
) -> None:
    """422 si un AUTRE périmètre actif que `sauf_id` est déjà ce bâtiment.

    Lu en base, pas dans l'arbre en mémoire : le geste précédent peut dater de l'instant.
    """
    if batiment_id is None:
        return
    autres = select(Perimetre).where(
        Perimetre.batiment_id == batiment_id,
        Perimetre.actif == True,  # noqa: E712
    )
    if sauf_id is not None:
        autres = autres.where(Perimetre.id != sauf_id)
    pris = session.exec(autres).first()
    if pris:
        raise HTTPException(422, f"Ce bâtiment a déjà son périmètre : « {pris.libelle} ».")
