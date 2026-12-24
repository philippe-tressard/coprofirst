"""Les niveaux où se trouvent MES lots, les voisins muets (#3990).

Le plan entier reste au conseil et à l'administration (spec `plan-des-lots.md`, règle 3) : un
résident, lui, situe ses propres lots sur leur palier. Ce module dit donc deux choses — quels
lots sont les miens, et ce qu'on tait des autres.

🔴 Le masquage se fait ICI et pas à l'écran : ce qui part dans la réponse se lit dans le
navigateur. D'un voisin, il ne part que la forme — ni identifiant, ni numéro, ni nature, ni
porte. La nature d'une partie commune ne part pas non plus, seul le nom de celles qui aident à
s'orienter : un local technique reste une partie commune parmi d'autres, sans son nom ni sa
teinte. Une pièce que je partage dit seulement qu'elle l'est (`partagee`), jamais avec qui.
Les signes (extincteur, bacs de tri, sortie) servent à tous : ils se montrent (#3999).
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.plan import (
    NATURES_DE_CAGE,
    NATURES_DE_LOT,
    NatureZone,
    PlanNiveau,
    PlanZone,
    PlanZoneLot,
)
from app.utils import messages_api
from app.utils.acces_bail import baux_en_cours_du_locataire
from app.utils.lecture import lire_objet
from app.utils.lots_rattaches import lots_du_compte
from app.utils.plan import aires
from app.utils.plan.niveaux import (
    COMMUNE,
    DessinNiveau,
    EntreeLegende,
    NiveauPlan,
    NiveauResume,
    ZoneAuTrait,
    ZonePlan,
    legende_des_teintes,
    lire_niveau,
)

MON_LOT = "mon_lot"
AUTRE_LOT = "autre_lot"

#: Les parties communes que tout le monde emprunte : les seules qu'on nomme.
_REPERES = {
    *NATURES_DE_CAGE,
    NatureZone.couloir,
    NatureZone.hall,
    NatureZone.rampe,
    NatureZone.sas,
}
_LIBELLES = {MON_LOT: "Mon lot", AUTRE_LOT: "Autres lots"}


class NiveauDeMesLots(NiveauResume, DessinNiveau):
    """Un niveau où j'ai un lot. `lots` ne porte que les miens."""

    zones: list[ZoneAuTrait]


def mes_lots(session: Session, user_id: int) -> set[int]:
    """Les lots rattachés à ce compte par un lien actif, et ceux qu'il loue par un bail en cours.

    Les deux : un bail ne crée pas de lien, et un locataire peut s'être rattaché sans bail.
    """
    rattaches = {lot.id for lot in lots_du_compte(session, user_id)}
    return rattaches | {bail.lot_id for bail in baux_en_cours_du_locataire(session, user_id)}


def niveaux_de_mes_lots(session: Session, user_id: int, langue: str) -> list[NiveauDeMesLots]:
    """Les niveaux dessinés où ce compte a un lot, du plus haut au plus bas."""
    miens = mes_lots(session, user_id)
    if not miens:
        return []
    ou = select(PlanZone.niveau_id).join(PlanZoneLot).where(PlanZoneLot.lot_id.in_(miens))
    niveaux = session.exec(
        select(PlanNiveau).where(PlanNiveau.id.in_(ou)).order_by(PlanNiveau.etage.desc())
    ).all()
    return [_taire(lire_niveau(session, n, langue), miens, langue) for n in niveaux]


def _taire(niveau: NiveauPlan, mes: set[int], langue: str) -> NiveauDeMesLots:
    zones = [_zone(z, mes) for z in niveau.zones]
    teintes = {z.teinte for z in zones}
    legende = [
        EntreeLegende(teinte=t, libelle=messages_api.texte(libelle, langue))
        for t, libelle in _LIBELLES.items()
        if t in teintes
    ]
    return lire_objet(
        NiveauDeMesLots,
        niveau,
        lots=[i for i in niveau.lots if i in mes],
        legende=legende + legende_des_teintes(sorted(teintes - set(_LIBELLES)), langue),
        zones=zones,
        #  La portion d'un voisin ne part pas, ni ses lots dans la mienne (#4019).
        portions=[
            p.model_copy(update={"lots": [i for i in p.lots if i in mes]})
            for p in niveau.portions
            if mes.intersection(p.lots)
        ],
    )


def _zone(zone: ZonePlan, mes: set[int]) -> ZoneAuTrait:
    miens = [lot for lot in zone.lots if lot.id in mes]
    commune = zone.nature not in NATURES_DE_LOT
    if miens:
        teinte = MON_LOT
        #  Le numéro seul, écrit gros ; le nom complet se lit au survol (`lots[].nom_du_lot`).
        #  Une zone partagée avec un voisin tait le numéro du voisin.
        lot = zone.nature == NatureZone.lot
        libelle = " · ".join(x.numero for x in miens) if lot else zone.libelle
    else:
        teinte = zone.teinte if commune else AUTRE_LOT
        if zone.nature == NatureZone.local_technique:
            teinte = COMMUNE
        libelle = zone.libelle if zone.nature in _REPERES else ""
    return ZoneAuTrait(
        id=zone.id,
        teinte=teinte,
        libelle=libelle,
        centre=aires.point_interieur(zone.points, libelle),
        points=zone.points,
        seuils=zone.seuils if miens else [],
        lots=miens,
        partagee=0 < len(miens) < len(zone.lots),
    )
