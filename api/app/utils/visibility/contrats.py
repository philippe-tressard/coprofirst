"""Qui lit les notes d'un contrat d'entretien — la porte, écrite une fois.

Les notes d'un contrat (`ContratEntretien.notes`) sont le texte de travail du conseil.
Elles se lisent comme le contrat lui-même, que les routes
`/prestataires/contrats` réservent au conseil et à l'administration
(`require_cs_or_admin`) : le prédicat `est_moderateur`, appliqué au lecteur.

Une sortie qui montre un contrat à un autre public (les « Prochaines échéances » du
Fil, `flux/sante`) en garde le libellé, le prestataire et la date, jamais les notes.
🔒 `tests/test_flux_notes_contrat.py` refuse une lecture de `.notes` hors d'ici.
"""

from __future__ import annotations

from typing import Optional

from app.auth.deps import est_moderateur
from app.models.core import Utilisateur
from app.models.prestataires import ContratEntretien


def notes_du_contrat(contrat: ContratEntretien, lecteur: Utilisateur) -> Optional[str]:
    """Les notes de ce contrat si `lecteur` lit le contrat, sinon `None`."""
    return contrat.notes if est_moderateur(lecteur) else None
