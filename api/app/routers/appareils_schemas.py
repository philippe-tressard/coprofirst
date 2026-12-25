"""Les schémas des téléphones : l'enregistrement, le jeton de lecture, l'alerte (#2493, #4053)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.utils.badges_fil import EtiquetteFil
from app.utils.push.envoi import MOTIF_ABONNEMENT, Environnement, JetonDePlateforme


class AppareilEnregistre(JetonDePlateforme):
    """Ce que l'application envoie — rien d'autre n'est admis. La plateforme et le jeton
    se jugent ensemble (`JetonDePlateforme`, #2789)."""

    model_config = ConfigDict(extra="forbid")

    #: L'APNs à viser ; sans objet pour FCM.
    environnement: Environnement = "production"
    abonnement: str = Field(pattern=MOTIF_ABONNEMENT)


class JetonLectureEmis(BaseModel):
    """Le jeton de lecture d'un téléphone, en clair — rendu UNE fois."""

    jeton: str
    expire_le: datetime


class AvertissementLu(BaseModel):
    """La dernière alerte ⚡ du compte, telle qu'une bannière la montre."""

    notification_id: int
    titre: str
    etiquettes: list[EtiquetteFil]
    #: Le corps de la notification : du texte simple, coupé pour une bannière.
    extrait: str
    urgente: bool
    lien: Optional[str] = None
