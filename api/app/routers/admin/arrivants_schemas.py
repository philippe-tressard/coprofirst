"""Ce que l'accueil d'un arrivant reçoit et rend — extrait de `arrivants.py` (#4342).

Deux corps, exprès : la case du groupe n'existe que sur la route du conseil. L'arrivant qui se
déclare seul ne peut donc pas la poster.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from app.schemas_communs import CorpsRecu, TexteCourt
from app.utils.bienvenue_groupe import IssueGroupe


class AccueilArrivantBody(CorpsRecu):
    batiment: Optional[TexteCourt] = None
    ancien_resident: Optional[TexteCourt] = None
    ancien_resident_inconnu: bool = False
    #: Le nom pour l'interphone et la boîte aux lettres, s'il diffère de celui du compte. Absent :
    #: celui que la personne a déclaré (#4130).
    nom_interphone: Optional[str] = Field(default=None, max_length=120)


class AccueilParLeConseil(AccueilArrivantBody):
    #: Le message de bienvenue part aussi au groupe : le conseil le confirme (#4342). Fermé par
    #: défaut — l'écran coche la case, pas le serveur —, et absent de la démarche de l'arrivant.
    partager_whatsapp: bool = False


class AccueilArrivantResultat(BaseModel):
    """Ce que l'accueil d'un arrivant a déclenché — typé le 05/11/2026 (#2522)."""

    ok: bool = True
    notifications_envoyees: int
    email_syndic: bool
    #: Le NUMÉRO du ticket de suivi, `None` s'il existait déjà.
    ticket_suivi: Optional[str] = None
    annonce_publiee: bool
    #: Les consignes sont sorties de l'application : c'est ce qui coupe la
    #: diffusion du ticket.
    consignes_transmises: bool
    #: Ce qu'il est advenu du message au groupe : la case cochée n'est pas l'envoi.
    groupe: IssueGroupe = "non_demande"
