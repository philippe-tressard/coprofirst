"""Le plan des lots : le repère de la résidence, ses bâtiments (#3930), ses niveaux et leurs
zones (#3931).

Spec `plan-des-lots.md`, D29. Le contour des bâtiments se lit dans les données ouvertes à
partir de la seule adresse (`utils/plan/sources`) ; la disposition intérieure ne s'y trouve
pas : elle se dessine dans l'éditeur (`utils/plan/niveaux`).

Les géométries sont des listes de points en MÈTRES, dans le repère local de la résidence :
x vers l'est, y vers le nord, à partir de l'origine. Elles se stockent en texte JSON,
sans extension géographique : un plan de résidence tient en quelques centaines de points.
L'angle n'est appliqué qu'à la lecture (`utils/plan/lecture`) : le changer ne réécrit rien.

Un NIVEAU a son propre repère, dans l'axe de ses murs : x vers la droite, y vers le bas, en
mètres, tel qu'on le dessine. Ce que l'éditeur envoie est ce qui se stocke — aucun aller-retour,
donc aucune dérive d'arrondi. `origine_x`, `origine_y` et `angle` le replacent dans celui de la
résidence, pour comparer deux niveaux qui n'ont pas le même (`utils/plan/aires`).

🔴 Ces données sont celles de la copropriété : elles vivent dans sa base, jamais dans le
dépôt, la seed ni un test (spec, règle 1).
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import NaiveDatetime
from sqlalchemy import exists
from sqlalchemy.orm import column_property
from sqlmodel import CheckConstraint, Field, SQLModel, UniqueConstraint

from app.models.copropriete import Lot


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


class NatureZone(str, Enum):
    """Ce qu'est une zone : un lot, ce qui le prolonge dehors, ou une partie commune."""

    lot = "lot"
    #: Le balcon compte à moitié dans la surface comparée aux tantièmes, la terrasse à part.
    balcon = "balcon"
    terrasse = "terrasse"
    escalier = "escalier"
    ascenseur = "ascenseur"
    #: Une cage dessinée avant qu'on distingue les deux (#3990) : lue, plus proposée à neuf.
    cage = "cage"
    couloir = "couloir"
    hall = "hall"
    rampe = "rampe"
    sas = "sas"
    local_technique = "local_technique"


#: Les natures qu'on rattache à des lots ; les autres sont des parties communes.
NATURES_DE_LOT = (NatureZone.lot, NatureZone.balcon, NatureZone.terrasse)
#: Celles qui se superposent d'un niveau à l'autre : une colonne, une circulation.
NATURES_DE_CAGE = (NatureZone.escalier, NatureZone.ascenseur, NatureZone.cage)


class NatureSigne(str, Enum):
    """Ce qu'un point du dessin signale (#3999)."""

    extincteur = "extincteur"
    bac_sable = "bac_sable"
    plan_incendie = "plan_incendie"
    bacs_tri = "bacs_tri"
    sortie_parking = "sortie_parking"


class PlanNiveau(SQLModel, table=True):
    """Un niveau dessiné : l'étage d'un bâtiment, ou un sous-sol commun à plusieurs."""

    __tablename__ = "plan_niveau"
    __table_args__ = (
        UniqueConstraint(
            "batiment_id", "etage", name="uq_plan_niveau", postgresql_nulls_not_distinct=True
        ),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    #: Nul pour un niveau commun à plusieurs bâtiments (un sous-sol d'un seul tenant).
    batiment_id: Optional[int] = Field(
        default=None, foreign_key="batiment.id", index=True, ondelete="CASCADE"
    )
    etage: int
    #: Où est le repère du niveau dans celui de la résidence (mètres), et de combien il tourne.
    origine_x: float = 0.0
    origine_y: float = 0.0
    angle: float = 0.0
    #: Les contours du niveau (JSON `[[[x, y], …], …]`), dans son repère : un étage en retrait
    #: ou un sous-sol qui déborde n'a pas celui du bâtiment.
    contours: str = "[]"
    #: Ce qu'il y a de chaque côté — « Rue », « Parc » (JSON `{haut, droite, bas, gauche}`).
    orientations: str = "{}"
    #: Les signes posés sur le dessin (JSON `[{nature, point, angle}, …]`, `utils/plan/signes`).
    signes: str = "[]"
    #: Compte les enregistrements : un éditeur ouvert sur une version dépassée est refusé.
    revision: int = 1


class PlanZone(SQLModel, table=True):
    """Un polygone sur un niveau : un lot, son balcon, une cage, un couloir…"""

    __tablename__ = "plan_zone"
    id: Optional[int] = Field(default=None, primary_key=True)
    niveau_id: int = Field(foreign_key="plan_niveau.id", index=True, ondelete="CASCADE")
    #: Une valeur de `NatureZone`, en texte : l'enregistrement n'en admet pas d'autre.
    nature: str
    #: Lequel est ce local technique — « Poubelles », « Local vélos ». Jamais une personne.
    nom: str = ""
    #: Le polygone (JSON `[[x, y], …]`), dans le repère du niveau.
    contour: str = "[]"
    #: Les portes, des points posés sur son bord (JSON `[[x, y], …]`).
    portes: str = "[]"
    #: La même cage d'un niveau à l'autre porte le même numéro de colonne.
    colonne: Optional[int] = Field(default=None, index=True)
    #: Le nœud des périmètres que cette cage est — l'ascenseur, l'escalier qui dessert des lots.
    circulation_perimetre_id: Optional[int] = Field(
        default=None, foreign_key="perimetre.id", index=True, ondelete="SET NULL"
    )


class PlanZoneLot(SQLModel, table=True):
    """Une zone et ses lots : deux lots réunis font une zone, un lot peut en avoir plusieurs."""

    __tablename__ = "plan_zone_lot"
    zone_id: int = Field(foreign_key="plan_zone.id", primary_key=True, ondelete="CASCADE")
    lot_id: int = Field(foreign_key="lot.id", primary_key=True, index=True, ondelete="CASCADE")


class PlanPhoto(SQLModel, table=True):
    """Les photos d'un niveau de sous-sol, ou d'un lot de sous-sol (#3856) : une ligne par cible.

    Le sous-sol se désigne par son étage, pas par un `PlanNiveau` : le schéma en coupe existe
    sans qu'aucun niveau soit dessiné. Elles se lisent au conseil et à l'administration seuls
    (`visibility/fichiers.PORTEURS`) : une plaque d'immatriculation peut s'y voir.
    """

    __tablename__ = "plan_photo"
    __table_args__ = (
        CheckConstraint("(etage IS NULL) <> (lot_id IS NULL)", name="ck_plan_photo_cible"),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    etage: Optional[int] = Field(default=None, unique=True)
    lot_id: Optional[int] = Field(
        default=None, foreign_key="lot.id", unique=True, ondelete="CASCADE"
    )
    #: Les adresses des photos (tableau JSON, `utils/photos`).
    photos_urls: str = "[]"


#: `lot.box` : ce lot est dessiné avec une porte (#4019). LU avec le lot, dans la même requête,
#: jamais saisi ni recopié : redessiner la place suffit à la renommer. Il ne dit rien d'autre
#: qu'une porte ; c'est `utils/libelles_lot` qui n'en fait un box que d'un parking.
Lot.__mapper__.add_property(
    "box",
    column_property(
        exists()
        .where(PlanZoneLot.lot_id == Lot.id)
        .where(PlanZone.id == PlanZoneLot.zone_id)
        .where(PlanZone.nature == NatureZone.lot.value)
        .where(PlanZone.portes != "[]")
        .correlate(Lot.__table__)
        .label("box")
    ),
)
