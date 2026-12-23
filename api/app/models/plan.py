"""Le plan des lots : le repère de la résidence et le contour de ses bâtiments (#3930).

Première étape du plan à l'échelle (spec `plan-des-lots.md`, D29) : le contour des
bâtiments se lit dans les données ouvertes à partir de la seule adresse
(`utils/plan/sources`). La disposition intérieure (niveaux, zones, portes) viendra avec
l'éditeur (#3931) — ses tables naîtront avec lui, quand leur forme sera connue.

Les géométries sont des listes de points en MÈTRES, dans le repère local de la résidence :
x vers l'est, y vers le nord, à partir de l'origine. Elles se stockent en texte JSON,
sans extension géographique : un plan de résidence tient en quelques centaines de points.
L'angle n'est appliqué qu'à la lecture (`utils/plan/lecture`) : le changer ne réécrit rien.

🔴 Ces données sont celles de la copropriété : elles vivent dans sa base, jamais dans le
dépôt, la seed ni un test (spec, règle 1).
"""

from __future__ import annotations

from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class PlanRepere(SQLModel, table=True):
    """Où est la résidence, et comment on la tourne pour la montrer. Une ligne au plus."""

    __tablename__ = "plan_repere"
    id: Optional[int] = Field(default=None, primary_key=True)
    #: L'origine du repère local, en degrés (WGS 84).
    longitude: float
    latitude: float
    #: L'angle, en degrés, dont on tourne le plan pour le montrer — proposé pour que la rue
    #: soit horizontale, réglable par le gestionnaire du site.
    angle: float = 0.0
    #: L'adresse que le géocodage a reconnue : on voit ce qu'il a compris.
    adresse_lue: str = ""
    #: Les contours des parcelles choisies, en mètres (JSON `[[[x, y], …], …]`).
    parcelles: str = "[]"
    lu_le: NaiveDatetime


class PlanBatiment(SQLModel, table=True):
    """Le contour d'un bâtiment lu dans la BD TOPO, rattaché ou non à un bâtiment de la base.

    Un bâtiment de la base peut réunir plusieurs contours : plusieurs lignes le désignent.
    """

    __tablename__ = "plan_batiment"
    id: Optional[int] = Field(default=None, primary_key=True)
    batiment_id: Optional[int] = Field(
        default=None, foreign_key="batiment.id", index=True, ondelete="SET NULL"
    )
    #: L'identifiant de l'objet chez l'IGN (`cleabs`) : relire la source garde le rattachement.
    reference: str = ""
    #: Le contour, en mètres (JSON `[[x, y], …]`).
    contour: str = "[]"
