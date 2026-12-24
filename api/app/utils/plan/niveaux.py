"""Un niveau du plan des lots : ce qu'on en montre, et ce que l'éditeur en reçoit (#3931).

Ce module LIT ; `atelier` écrit. La règle d'affichage se calcule ici (spec, règle 4) : le
libellé d'une zone, où le poser, le trait d'une porte, le cadre du dessin. Le site et les apps
tracent ce qui est servi, en mètres.

Seule la SITUATION est servie, comme le schéma en coupe : ni personne ni tantième (règle 3).
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session, or_, select

from app.models.copropriete import Batiment, Lot, NatureLot
from app.models.perimetre import DessertePerimetre
from app.models.plan import (
    NATURES_DE_CAGE,
    NATURES_DE_LOT,
    NatureZone,
    PlanBatiment,
    PlanNiveau,
    PlanZone,
    PlanZoneLot,
)
from app.utils import messages_api
from app.utils.batiments import libelle_batiment
from app.utils.etages import etage_label
from app.utils.libelles_lot import libelle_type_lot, nature_ou_type, nom_du_lot
from app.utils.perimetres import arbre, perimetre_label_un
from app.utils.plan import aires, geo
from app.utils.plan.entrees import EntreePlan, entrees_du_batiment
from app.utils.plan.portions import Portion, portions_du_niveau
from app.utils.plan.signes import (
    SigneChoix,
    SignePlan,
    legende_des_signes,
    lire_signes,
    signes_a_poser,
)
from app.utils.tri_naturel import cle_naturelle

Points = list[tuple[float, float]]

#: La largeur d'une porte sur le dessin, en mètres.
LARGEUR_PORTE = 0.9
#: La marge autour du dessin d'un niveau, en mètres.
MARGE = 1.0

#: Le nom d'une nature de zone. Une zone de lot, elle, porte le numéro de ses lots.
LIBELLES_NATURE = {
    NatureZone.lot: "Lot",
    NatureZone.balcon: "Balcon",
    NatureZone.terrasse: "Terrasse",
    NatureZone.escalier: "Escalier",
    NatureZone.ascenseur: "Ascenseur",
    NatureZone.cage: "Cage",
    NatureZone.couloir: "Couloir",
    NatureZone.hall: "Hall",
    NatureZone.rampe: "Rampe",
    NatureZone.sas: "Sas",
    NatureZone.local_technique: "Local technique",
}
#: Ce qu'on écrit SUR le dessin, où la place manque ; la légende dit le mot entier.
ABREGES = {NatureZone.escalier: "ESC", NatureZone.ascenseur: "ASC"}
LEGENDES_ABREGEES = {
    NatureZone.escalier: "ESC : escalier",
    NatureZone.ascenseur: "ASC : ascenseur",
}


class Orientations(BaseModel):
    """Ce qu'il y a de chaque côté du dessin — « Rue », « Parc »."""

    haut: str = ""
    droite: str = ""
    bas: str = ""
    gauche: str = ""


class NiveauResume(BaseModel):
    id: int
    batiment_id: Optional[int] = None
    #: « Bât. 1 (D) », ou « Commun » pour un sous-sol d'un seul tenant.
    batiment: str
    etage: int
    #: « 2ème étage », « RDC », « SS 1 ».
    libelle: str
    #: Les lots placés sur ce niveau : de quoi ouvrir le bon depuis la fiche d'un lot.
    lots: list[int]


class LotDeZone(BaseModel):
    id: int
    nom_du_lot: str
    #: La porte ou la place quand elle est connue, sinon le numéro de l'acte.
    numero: str
    #: Sa nature (`logement`, `cave`, `parking`…), comme au schéma en coupe : elle teinte sa zone.
    nature: str


class ZoneAuTrait(BaseModel):
    """Une zone telle qu'on la trace : ce que la vue Plan et « Mes lots » (#3990) partagent."""

    id: int
    #: Ce qui la teinte : la nature du lot (`logement`, `commerce`, `cave`, `parking`…), celle
    #: d'un balcon, d'une terrasse ou d'une cage, sinon `commune` — l'entrée de la légende.
    teinte: str
    #: Ce qu'on écrit dessus : les numéros des lots, ou le nom de la partie commune.
    libelle: str
    centre: tuple[float, float]
    points: Points
    #: Le trait de chaque porte, dans l'ordre de `portes`.
    seuils: list[Points]
    lots: list[LotDeZone]
    #: La pièce est aussi à des lots que `lots` tait : l'emplacement exact du mien n'est pas
    #: dessiné, et l'écran le dit (#4022). Toujours faux sur le plan entier, qui les nomme tous.
    partagee: bool = False


class ZonePlan(ZoneAuTrait):
    nature: NatureZone
    portes: Points
    #: Le nom saisi d'un local technique ; vide, il se dit « Local technique ».
    nom: str = ""
    colonne: Optional[int] = None
    circulation_perimetre_id: Optional[int] = None


class EntreeLegende(BaseModel):
    teinte: str
    libelle: str


class DessinNiveau(BaseModel):
    """Le fond du dessin d'un niveau, sans ses zones."""

    contours: list[Points]
    orientations: Orientations
    #: Le cadre du dessin : `[x, y, largeur, hauteur]`, en mètres. Le même pour tous les
    #: niveaux d'un bâtiment : on passe d'un étage à l'autre sans que rien ne saute. Un sous-sol
    #: commun, lui, se cadre sur ce qui en est dessiné (#3999).
    cadre: tuple[float, float, float, float]
    #: Les teintes présentes sur le niveau, une fois chacune : les lots d'abord.
    legende: list[EntreeLegende]
    #: Par où l'on entre dans le bâtiment (`utils/plan/entrees`) : une flèche par porte du hall.
    entrees: list[EntreePlan] = []
    #: Les pictogrammes posés sur le dessin, et leur nom, une fois chacun.
    signes: list[SignePlan] = []
    legende_signes: list[SigneChoix] = []
    #: Un niveau commun, bâtiment par bâtiment : ce qu'on montre pour situer un lot (#4019).
    #: Vide pour l'étage d'un seul bâtiment, dont `cadre` est déjà le sien.
    portions: list[Portion] = []


class NiveauPlan(NiveauResume, DessinNiveau):
    revision: int
    #: Où l'on dessine : les bâtiments entiers, même quand un seul l'est déjà.
    cadre_atelier: tuple[float, float, float, float]
    zones: list[ZonePlan]


class LotAPlacer(LotDeZone):
    #: Le lot est à cet étage dans la base ; les autres servent aux lots réunis et aux duplex.
    au_niveau: bool
    #: Déjà dessiné, sur ce niveau ou un autre.
    place: bool


class CirculationDuNiveau(BaseModel):
    id: int
    libelle: str


class NatureChoix(BaseModel):
    code: NatureZone
    libelle: str
    #: Ce qu'on écrit sur le dessin : « ESC » pour un escalier.
    sur_le_dessin: str = ""


class AtelierNiveau(BaseModel):
    """Ce que l'éditeur propose pour un niveau."""

    niveau: NiveauPlan
    lots: list[LotAPlacer]
    #: Les ascenseurs et escaliers de l'arbre des périmètres, pour dire laquelle est une cage.
    circulations: list[CirculationDuNiveau]
    natures: list[NatureChoix]
    #: Les pictogrammes qu'on peut poser.
    signes: list[SigneChoix]


def polygone(texte: str) -> Points:
    return [(float(x), float(y)) for x, y in geo.points_de(texte)]


def anneaux(texte: str) -> list[Points]:
    return [[(float(x), float(y)) for x, y in anneau] for anneau in geo.points_de(texte)]


def libelle_nature_zone(nature: str, langue: str) -> str:
    return messages_api.texte(LIBELLES_NATURE[NatureZone(nature)], langue)


def _sur_le_dessin(nature: NatureZone, langue: str) -> str:
    """Le mot posé sur une partie commune : abrégé là où la place manque."""
    if nature in ABREGES:
        return messages_api.texte(ABREGES[nature], langue)
    return libelle_nature_zone(nature, langue)


def contours_du_batiment(session: Session, batiment_id: Optional[int]) -> list[Points]:
    """Les contours lus à l'IGN, dans le repère de la résidence — tous ceux qui sont rattachés
    quand le niveau n'est à aucun bâtiment."""
    requete = select(PlanBatiment).where(PlanBatiment.batiment_id != None)  # noqa: E711
    if batiment_id is not None:
        requete = select(PlanBatiment).where(PlanBatiment.batiment_id == batiment_id)
    lignes = session.exec(requete.order_by(PlanBatiment.id)).all()
    #  Le GeoJSON ferme ses anneaux ; une zone, elle, ne répète pas son premier sommet.
    formes = [geo.sans_fermeture(polygone(ligne.contour)) for ligne in lignes]
    return [f for f in formes if len(f) >= 3]


def zones_des_niveaux(
    session: Session, niveau_ids: list[int]
) -> tuple[dict[int, list[PlanZone]], dict[int, list[Lot]]]:
    """Les zones par niveau et les lots par zone, en deux requêtes."""
    par_niveau: dict[int, list[PlanZone]] = defaultdict(list)
    par_zone: dict[int, list[Lot]] = defaultdict(list)
    if niveau_ids:
        zones = session.exec(
            select(PlanZone).where(PlanZone.niveau_id.in_(niveau_ids)).order_by(PlanZone.id)
        ).all()
        for zone in zones:
            par_niveau[zone.niveau_id].append(zone)
        liens = session.exec(
            select(PlanZoneLot.zone_id, Lot)
            .join(Lot, Lot.id == PlanZoneLot.lot_id)
            .join(PlanZone, PlanZone.id == PlanZoneLot.zone_id)
            .where(PlanZone.niveau_id.in_(niveau_ids))
        ).all()
        for zone_id, lot in liens:
            par_zone[zone_id].append(lot)
        for lots in par_zone.values():
            lots.sort(key=cle_du_numero)
    return par_niveau, par_zone


def _numero(lot: Lot) -> str:
    return lot.numero_usage or lot.numero


def cle_du_numero(lot: Lot):
    """L'ordre des lots tel qu'on les lit : la porte ou la place, sinon le numéro de l'acte."""
    return cle_naturelle(_numero(lot))


def noms_des_lots(lots: list[Lot], langue: str) -> str:
    """« Logement 1 (lot 901) + Logement 2 (lot 902) » : ce qu'une zone réunit."""
    return " + ".join(nom_du_lot(lot, langue) for lot in lots)


def _lot_de_zone(lot: Lot, langue: str) -> LotDeZone:
    return LotDeZone(
        id=lot.id,
        nom_du_lot=nom_du_lot(lot, langue),
        numero=_numero(lot),
        nature=nature_ou_type(lot),
    )


def liste_des_niveaux(session: Session, langue: str) -> list[NiveauResume]:
    """Les niveaux dessinés : bâtiment par bâtiment, du plus bas au plus haut, les communs après."""
    niveaux = list(session.exec(select(PlanNiveau)).all())
    batiments = {b.id: b for b in session.exec(select(Batiment)).all()}
    zones, lots = zones_des_niveaux(session, [n.id for n in niveaux])
    niveaux.sort(
        key=lambda n: (
            n.batiment_id is None,
            cle_naturelle(batiments[n.batiment_id].numero) if n.batiment_id else (),
            n.etage,
        )
    )
    return [_resume(n, batiments.get(n.batiment_id), zones[n.id], lots, langue) for n in niveaux]


def _resume(niveau, batiment, zones, lots, langue: str) -> NiveauResume:
    return NiveauResume(
        id=niveau.id,
        batiment_id=niveau.batiment_id,
        batiment=libelle_batiment(batiment, langue=langue)
        if batiment
        else messages_api.texte("Commun", langue),
        etage=niveau.etage,
        libelle=etage_label(niveau.etage, suffixe=True, langue=langue),
        lots=sorted({lot.id for zone in zones for lot in lots.get(zone.id, [])}),
    )


def lire_niveau(session: Session, niveau: PlanNiveau, langue: str) -> NiveauPlan:
    """Le niveau servi, prêt à tracer dans son propre repère."""
    zones, lots = zones_des_niveaux(session, [niveau.id])
    batiment = session.get(Batiment, niveau.batiment_id) if niveau.batiment_id else None
    resume = _resume(niveau, batiment, zones[niveau.id], lots, langue)
    contours = anneaux(niveau.contours)
    servies = [_zone(z, lots.get(z.id, []), langue) for z in zones[niveau.id]]
    entrees = entrees_du_batiment(session, niveau, langue)
    signes = lire_signes(niveau.signes, langue)
    traces = [z.points for z in servies] + [[e.depuis, e.vers] for e in entrees]
    formes = contours + traces + [[s.point] for s in signes]
    origine = (niveau.origine_x, niveau.origine_y)
    batis = contours_du_batiment(session, niveau.batiment_id)
    entier = aires.cadre_de(
        [aires.vers_niveau(c, origine, niveau.angle) for c in batis] + formes, MARGE
    )
    dessertes = {x.id: x.circulation_perimetre_id for membres in lots.values() for x in membres}
    #  Le sous-sol d'un seul bâtiment, ouvert dans le cadre des quatre, serait illisible (#3999).
    commun_dessine = niveau.batiment_id is None and bool(formes)
    return NiveauPlan(
        **resume.model_dump(),
        revision=niveau.revision,
        contours=contours,
        orientations=Orientations(**json.loads(niveau.orientations or "{}")),
        cadre=aires.cadre_de(formes, MARGE) if commun_dessine else entier,
        portions=portions_du_niveau(session, servies, dessertes, MARGE, langue)
        if commun_dessine
        else [],
        cadre_atelier=entier,
        zones=servies,
        entrees=entrees,
        legende=legende_des_teintes([z.teinte for z in servies], langue),
        signes=signes,
        legende_signes=legende_des_signes(signes, langue),
    )


#: Les parties communes qui ont leur teinte ; les autres (couloir, hall, sas…) la partagent.
_TEINTES_PROPRES = NATURES_DE_LOT + NATURES_DE_CAGE + (NatureZone.local_technique,)
COMMUNE = "commune"
#: Une place de parking dessinée avec une porte est un box : rien de plus à saisir (#3992).
_BOX = "box"


def legende_des_teintes(teintes: list[str], langue: str) -> list[EntreeLegende]:
    propres = [n.value for n in _TEINTES_PROPRES]
    presentes = sorted(
        set(teintes), key=lambda t: (t == COMMUNE, propres.index(t) + 1 if t in propres else 0, t)
    )
    return [EntreeLegende(teinte=t, libelle=_libelle_teinte(t, langue)) for t in presentes]


def _libelle_teinte(teinte: str, langue: str) -> str:
    if teinte == COMMUNE:
        return messages_api.texte("Partie commune", langue)
    if teinte == _BOX:
        return messages_api.texte("Box", langue)
    if teinte in {n.value for n in _TEINTES_PROPRES}:
        abregee = LEGENDES_ABREGEES.get(NatureZone(teinte))
        return (
            messages_api.texte(abregee, langue) if abregee else libelle_nature_zone(teinte, langue)
        )
    return libelle_type_lot(teinte, langue)


def _teinte(nature: NatureZone, lots: list[Lot], ferme: bool) -> str:
    if nature == NatureZone.lot and lots:
        teinte = nature_ou_type(lots[0])
        return _BOX if ferme and teinte == NatureLot.parking.value else teinte
    return nature.value if nature in _TEINTES_PROPRES else COMMUNE


def _zone(zone: PlanZone, lots: list[Lot], langue: str) -> ZonePlan:
    points = polygone(zone.contour)
    portes = polygone(zone.portes)
    nature = NatureZone(zone.nature)
    if nature == NatureZone.lot:
        libelle = " · ".join(_numero(lot) for lot in lots)
    else:
        libelle = zone.nom or _sur_le_dessin(nature, langue)
    return ZonePlan(
        id=zone.id,
        nom=zone.nom,
        nature=nature,
        teinte=_teinte(nature, lots, bool(portes)),
        libelle=libelle,
        centre=aires.point_interieur(points, libelle),
        points=points,
        portes=portes,
        seuils=[aires.seuil_de_porte(p, points, LARGEUR_PORTE) for p in portes],
        colonne=zone.colonne,
        circulation_perimetre_id=zone.circulation_perimetre_id,
        lots=[_lot_de_zone(lot, langue) for lot in lots],
    )


def lots_a_portee(session: Session, niveau: PlanNiveau) -> list[Lot]:
    """Les lots qu'on peut dessiner sur un niveau, ceux des autres étages compris (duplex)."""
    #  Un sous-sol commun : tous les lots sous le sol, quel que soit leur bâtiment.
    chez_lui = (
        Lot.etage < 0 if niveau.batiment_id is None else Lot.batiment_id == niveau.batiment_id
    )
    #  Un lot dessiné ici puis changé de bâtiment reste proposé : on doit pouvoir l'en détacher.
    ici = select(PlanZoneLot.lot_id).join(PlanZone).where(PlanZone.niveau_id == niveau.id)
    return list(session.exec(select(Lot).where(or_(chez_lui, Lot.id.in_(ici)))).all())


def atelier_du_niveau(session: Session, niveau: PlanNiveau, langue: str) -> AtelierNiveau:
    """Le niveau et ce que l'éditeur propose : les lots à placer, les circulations, les natures."""
    places = set(session.exec(select(PlanZoneLot.lot_id)).all())
    lots = [
        LotAPlacer(
            **_lot_de_zone(lot, langue).model_dump(),
            au_niveau=lot.etage == niveau.etage,
            place=lot.id in places,
        )
        for lot in lots_a_portee(session, niveau)
    ]
    circulations = [
        CirculationDuNiveau(id=n.id, libelle=perimetre_label_un(n.code, langue))
        for n in arbre().values()
        if n.id is not None and n.desserte == DessertePerimetre.circulation.value
    ]
    servi = lire_niveau(session, niveau, langue)
    #  Une cage à préciser garde sa nature dans la liste tant qu'il en reste une ici.
    natures = [
        n
        for n in NatureZone
        if n != NatureZone.cage or any(z.nature == NatureZone.cage for z in servi.zones)
    ]
    return AtelierNiveau(
        niveau=servi,
        lots=sorted(lots, key=lambda x: (not x.au_niveau, x.place, cle_naturelle(x.numero))),
        circulations=sorted(circulations, key=lambda c: cle_naturelle(c.libelle)),
        natures=[
            NatureChoix(
                code=n,
                libelle=libelle_nature_zone(n, langue),
                sur_le_dessin=_sur_le_dessin(n, langue),
            )
            for n in natures
        ],
        signes=signes_a_poser(langue),
    )
