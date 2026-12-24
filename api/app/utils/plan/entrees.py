"""La flèche d'entrée d'un bâtiment sur son plan (#3990) : par où l'on arrive, à tout étage.

Rien ne se saisit pour elle : une porte du HALL posée sur le contour du niveau donne dehors,
c'est l'entrée. Elle se montre sur tous les niveaux du bâtiment, à sa place au sol — au
deuxième, elle dit de quel côté on est entré.
"""

from __future__ import annotations

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.plan import NatureZone, PlanNiveau, PlanZone
from app.utils import messages_api
from app.utils.etages import etage_label
from app.utils.plan import aires, geo

#: Une porte plus proche du contour que cela donne dehors, en mètres : un mur a son épaisseur.
TOLERANCE_FACADE = 0.4
#: La longueur de la flèche, en mètres.
LONGUEUR = 1.8


class EntreePlan(BaseModel):
    """Une flèche, de dehors vers la porte, dans le repère du niveau servi."""

    depuis: tuple[float, float]
    vers: tuple[float, float]
    #: « Entrée résidence », et le niveau de la porte quand ce n'est pas celui qu'on regarde.
    libelle: str
    #: La porte est au niveau qu'on regarde. Sinon la flèche s'efface : elle sert de repère, et
    #: ne doit pas laisser croire qu'on lit le rez-de-chaussée (#3999).
    a_ce_niveau: bool


def entrees_du_batiment(session: Session, niveau: PlanNiveau, langue: str) -> list[EntreePlan]:
    """Les entrées du bâtiment de ce niveau. Un sous-sol commun n'est à aucun : il n'en a pas."""
    if niveau.batiment_id is None:
        return []
    lignes = session.exec(
        select(PlanZone, PlanNiveau)
        .join(PlanNiveau, PlanNiveau.id == PlanZone.niveau_id)
        .where(PlanNiveau.batiment_id == niveau.batiment_id)
        .where(PlanZone.nature == NatureZone.hall.value)
        .order_by(PlanZone.id)
    ).all()
    return [
        EntreePlan(
            depuis=depuis,
            vers=vers,
            libelle=_libelle(chez, niveau, langue),
            a_ce_niveau=chez.id == niveau.id,
        )
        for hall, chez in lignes
        for depuis, vers in _fleches(hall, chez, niveau)
    ]


def _fleches(hall: PlanZone, chez: PlanNiveau, niveau: PlanNiveau):
    contours = geo.points_de(chez.contours)
    points = geo.points_de(hall.contour)
    for porte in geo.points_de(hall.portes):
        if not any(aires.distance(porte, c) <= TOLERANCE_FACADE for c in contours):
            continue
        fleche = aires.fleche_vers(porte, points, LONGUEUR)
        if chez.id != niveau.id:
            au_sol = aires.vers_residence(fleche, (chez.origine_x, chez.origine_y), chez.angle)
            fleche = aires.vers_niveau(au_sol, (niveau.origine_x, niveau.origine_y), niveau.angle)
        yield fleche


def _libelle(chez: PlanNiveau, niveau: PlanNiveau, langue: str) -> str:
    libelle = messages_api.texte("Entrée résidence", langue)
    if chez.id == niveau.id:
        return libelle
    return f"{libelle} ({etage_label(chez.etage, suffixe=True, langue=langue)})"
