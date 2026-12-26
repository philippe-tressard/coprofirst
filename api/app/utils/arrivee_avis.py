"""Le conseil apprend qu'une personne a déclaré son arrivée après son inscription (#4130).

À l'inscription, rien à dire de plus : le compte attend déjà sa décision, et les réponses se
lisent avec lui. La notification ne recopie aucune réponse : elles s'effacent, elle non.
"""

from __future__ import annotations

from sqlmodel import Session

from app.models.core import Utilisateur
from app.utils.cloche import sonner_systeme
from app.utils.destinataires import membres_cs_notifiables

TITRE = "Une arrivée à vérifier"


def avertir_le_conseil(session: Session, compte: Utilisateur) -> None:
    """Ne committe pas."""
    batiments = {compte.batiment_id} if compte.batiment_id else None
    for membre_id, _ in membres_cs_notifiables(session, batiments):
        if membre_id == compte.id:
            continue
        sonner_systeme(
            session,
            "tache_du_conseil",
            destinataire_id=membre_id,
            type="system",
            titre=TITRE,
            corps=(
                "Un résident a répondu aux questions sur son arrivée ou son achat. "
                "Ses réponses se lisent sur sa fiche."
            ),
            lien=f"/espace-cs/fiches?personne={compte.id}",
        )


__all__ = ["TITRE", "avertir_le_conseil"]
