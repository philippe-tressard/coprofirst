"""Les accès (Vigik, télécommandes) qui suivent un bail, côté bailleur.

Un bailleur TRANSFÈRE ses badges au locataire pour la durée du bail, puis les
RÉCUPÈRE à la sortie. Le pendant côté locataire est dans `vue_locataire`.

Depuis #1194 (23/09/2026), les badges d'un bailleur sont ceux dont il est
PORTEUR — ceux de ses lots (`utils/porteurs_acces`) —, et « remettre » met le
badge dans la main du locataire du bail (`utils/acces_bail`).
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Request
from sqlmodel import Session, select

from app.utils.batiment_du_lot import ids_situants, situation_du_lot
from app.auth.deps import est_moderateur, require_proprietaire
from app.database import get_session
from app.models.core import Lot, Batiment, Utilisateur, StatutAcces
from pydantic import BaseModel
from app.auth.appartenance import exiger_bail_du_bailleur
from app.schemas_communs import CorpsRecu
from app.utils.acces_bail import (
    baux_en_cours_du_bailleur,
    historique,
    hors_bail_du_lot,
    remettre,
    rendre_au_bailleur,
)
from app.utils.acces_passation import (
    exiger_bail_ouvert,
    exiger_transferable,
    motif_non_transferable,
)
from app.utils.acces_gestes import etat_avant, noter_modifie, noter_si_modifie
from app.utils import noms
from app.utils.historique_bail import debut_du_bailleur, gestes
from app.utils.lecture import lire_objet
from app.utils.recuperer import precharger
from app.utils.libelles_lot import libelle_du_type, nom_du_lot
from app.utils.porteurs_acces import acces_de
from app.utils.types_acces import TYPES_ACCES
from app.utils.valeurs import valeur
from app.utils.ventes import ventes_par_lot
from app.utils.langue import langue_de_la_requete
from app.utils.messages_api import texte


router = APIRouter()


def _lot_info(
    lot_map: dict, session: Session, lot_id: Optional[int], *, langue: str
) -> dict[str, Optional[str]]:
    """Le type d'un lot, le même en clair, et son libellé « Bât. A — Parking 50 (lot 490) ».

    Écrite une fois : chaque endpoint en portait sa copie jusqu'au 09/09/2026.

    Elles portaient à elles seules deux des onze écritures de « Bât. {numero} »
    que `utils/batiments` rassemble. Le repli « Sans bâtiment » est propre à cet appelant.
    """
    lot = lot_map.get(lot_id) if lot_id else None
    if not lot:
        return {"lot_type": None, "lot_libelle_type": None, "lot_label": None}
    batiment = situation_du_lot(session, lot, langue) or texte("Sans bâtiment", langue)
    return {
        "lot_type": valeur(lot.type),
        "lot_libelle_type": libelle_du_type(lot, langue),
        "lot_label": f"{batiment} — {nom_du_lot(lot, langue)}",
    }


# ── Accès (Vigik / Télécommandes) liés à un bail ────────────────────────────


class AccesOut(BaseModel):
    id: int
    code: str
    type: str  # vigik | telecommande
    lot_id: Optional[int]
    lot_type: Optional[str] = None
    #: Le type du lot en clair — « Appartement », « Cave » (#2507, `utils/libelles_lot`).
    lot_libelle_type: Optional[str] = None
    lot_label: Optional[str] = None
    statut: StatutAcces
    chez_locataire: bool
    bail_id: Optional[int]
    eligible_transfert: bool = False
    recommande: bool = False
    motif_non_eligible: Optional[str] = None
    cree_le: datetime

    class Config:
        from_attributes = True


class TransfertAccesIn(CorpsRecu):
    vigik_ids: List[int] = []
    tc_ids: List[int] = []


#: Le champ du corps de transfert qui porte les identifiants de chaque type —
#: le contrat du front, qui envoie `vigik_ids` et `tc_ids`.
_CHAMP_IDS = {"vigik": "vigik_ids", "telecommande": "tc_ids"}


def _sortie(session: Session, lot_map: dict, cle: str, o, *, langue: str, **extra) -> AccesOut:
    """Un badge tel que les écrans du bail le lisent — une écriture pour les deux types."""
    return lire_objet(
        AccesOut,
        o,
        type=cle,
        **_lot_info(lot_map, session, o.lot_id, langue=langue),
        **extra,
    )


def _nature_du_lot(o, lot_map: dict) -> Optional[str]:
    """La nature du lot du badge, lue parmi les lots déjà chargés."""
    lot = lot_map.get(o.lot_id) if o.lot_id else None
    return valeur(lot.type) if lot else None


def _nature_du_bail(session: Session, bail) -> str:
    lot = session.get(Lot, bail.lot_id)
    return valeur(lot.type) if lot else ""


@router.get("/mes-acces", response_model=List[AccesOut])
def mes_acces(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : ses badges — ceux de ses lots, confiés ou non (`utils/porteurs_acces`)."""
    langue = langue_de_la_requete(request)
    lot_map = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    return [
        _sortie(session, lot_map, t.cle, o, langue=langue)
        for t in TYPES_ACCES.values()
        for o in acces_de(session, t, user.id)
    ]


def lister_pour_le_bail(
    session: Session, bail, candidats: dict[str, list], *, langue: str
) -> List[AccesOut]:
    """Les badges candidats, avec ce qui les rend transférables à CE bail.

    Les candidats : ceux du bailleur (`acces_de`), ou ceux du lot pour le conseil
    (`acces_conseil`, #3934) — le reste est écrit une fois, pour les deux.
    """
    lot_map = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    return _lister(session, bail, candidats, lot_map, langue=langue)


def _lister(
    session: Session, bail, candidats: dict[str, list], lot_map: dict, *, langue: str
) -> List[AccesOut]:
    """`lister_pour_le_bail`, les lots déjà lus : une liste de baux ne les relit pas."""
    lot_du_bail = lot_map.get(bail.lot_id)
    nature_bail = valeur(lot_du_bail.type) if lot_du_bail else ""
    result = []
    for t in TYPES_ACCES.values():
        #  Bail parking/cave : pas de Vigik affiché (télécommandes seulement).
        if t.cle == "vigik" and nature_bail != "appartement":
            continue
        for o in candidats.get(t.cle, []):
            motif = motif_non_transferable(t.cle, o, bail, nature_bail, _nature_du_lot(o, lot_map))
            recommande = motif is None and not o.chez_locataire and o.lot_id in (None, bail.lot_id)
            result.append(
                _sortie(
                    session,
                    lot_map,
                    t.cle,
                    o,
                    eligible_transfert=motif is None,
                    recommande=recommande,
                    motif_non_eligible=motif,
                    langue=langue,
                )
            )
    return result


class AccesDuBailOut(BaseModel):
    """Les badges à montrer sous un bail : ceux de son lot, et ceux qu'il a déjà reçus."""

    bail_id: int
    acces: List[AccesOut]


def badges_par_bail(
    session: Session, baux: list, objets: dict[str, list], *, langue: str
) -> List[AccesDuBailOut]:
    """Pour chaque bail, ceux des `objets` posés sur son lot ou déjà confiés par lui (#3955).

    `objets` : ce que l'appelant a le droit de voir, lu UNE fois pour tous les baux.
    """
    lot_map = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    #  Gardés le temps de la lecture : la session ne retient ses lignes que faiblement.
    batiments = precharger(session, Batiment, set(ids_situants(lot_map.values()).values()))
    servis = []
    for bail in baux:
        du_bail = {
            cle: [o for o in liste if o.lot_id == bail.lot_id or o.bail_id == bail.id]
            for cle, liste in objets.items()
        }
        servis.append(
            AccesDuBailOut(
                bail_id=bail.id, acces=_lister(session, bail, du_bail, lot_map, langue=langue)
            )
        )
    del batiments
    return servis


def remettre_les_choisis(
    session: Session,
    bail,
    data: TransfertAccesIn,
    candidats: dict[str, list],
    acteur: Utilisateur,
    *,
    langue: str,
) -> List[AccesOut]:
    """Remettre au locataire ceux des candidats que le corps désigne — puis `commit`."""
    exiger_bail_ouvert(session, bail)
    nature_bail = _nature_du_bail(session, bail)
    lot_map = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    updated = []
    for t in TYPES_ACCES.values():
        #  🔒 Seuls les CANDIDATS : un identifiant quelconque glissé dans le corps est ignoré.
        les_siens = {o.id: o for o in candidats.get(t.cle, [])}
        for oid in getattr(data, _CHAMP_IDS[t.cle]):
            o = les_siens.get(oid)
            if o is None:
                continue
            exiger_transferable(t.cle, o, bail, nature_bail, _nature_du_lot(o, lot_map))
            etat = etat_avant(o)
            remettre(session, t.cle, o, bail, acteur.id)
            noter_si_modifie(o, etat, acteur)
            session.add(o)
            updated.append(_sortie(session, lot_map, t.cle, o, langue=langue))
    session.commit()
    return updated


def rendre_les_choisis(
    session: Session,
    bail,
    data: TransfertAccesIn,
    candidats: dict[str, list],
    acteur: Utilisateur,
    *,
    langue: str,
) -> List[AccesOut]:
    """Les badges du bail reviennent — ceux que le corps désigne, ou tous ; puis `commit`.

    Un badge « chez le locataire » du lot, sans bail, revient aussi (#3955), désigné ou
    par « tout » : l'écran le montre chez ce locataire (#3962, `seRend` côté front).
    🔒 Il doit être parmi les `candidats` : l'identifiant d'un badge d'un autre est
    ignoré.
    """
    lot_map = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    choix = None
    if data.vigik_ids or data.tc_ids:
        choix = {cle: getattr(data, champ) for cle, champ in _CHAMP_IDS.items()}
    for cle, objets in candidats.items():
        for o in objets:
            if hors_bail_du_lot(o, bail) and (choix is None or o.id in choix[cle]):
                o.bail_id = bail.id
                session.add(o)
    session.flush()
    rendus = rendre_au_bailleur(session, bail, choix, acteur.id)
    for _, o in rendus:
        noter_modifie(o, acteur)
    session.commit()
    return [_sortie(session, lot_map, cle, o, langue=langue) for cle, o in rendus]


class RemiseAccesOut(BaseModel):
    """Une remise ou un retour d'un badge du bail, et son auteur (#3934)."""

    type: str  # vigik | telecommande
    code: str
    geste: str  # remis | rendu
    #: L'auteur en clair (« Ancien résident » si son compte est effacé) ; vide pour un
    #: retour sans auteur — la fin ou la suppression du bail.
    auteur: Optional[str] = None
    le: datetime


def historique_du_bail(
    session: Session, bail, depuis: Optional[datetime] = None
) -> List[RemiseAccesOut]:
    """Les remises et retours des badges de ce bail, le plus récent d'abord — `depuis` la vente
    du lot, pour qui l'a acheté occupé."""
    lignes = [r for r in historique(session, bail.id) if depuis is None or r.le >= depuis]
    ids = {r.acteur_id for r in lignes if r.acteur_id}
    acteurs = {u.id: u for u in precharger(session, Utilisateur, ids)}
    return [
        RemiseAccesOut(
            type=r.type_acces,
            code=r.code,
            geste=r.geste,
            auteur=(
                noms.nom_auteur(acteurs.get(r.acteur_id))
                if r.acteur_id or r.geste == "remis"
                else None
            ),
            le=r.le,
        )
        for r in lignes
    ]


def _candidats_du_bailleur(session: Session, user: Utilisateur) -> dict[str, list]:
    return {t.cle: acces_de(session, t, user.id) for t in TYPES_ACCES.values()}


@router.get("/acces-des-baux", response_model=List[AccesDuBailOut])
def acces_des_baux(
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Bailleur : sous chacun de ses baux en cours, les badges de son lot (#3955)."""
    return badges_par_bail(
        session,
        baux_en_cours_du_bailleur(session, user.id),
        _candidats_du_bailleur(session, user),
        langue=langue_de_la_requete(request),
    )


@router.get("/baux/{bail_id}/acces", response_model=List[AccesOut])
def acces_du_bail(
    bail_id: int,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les badges du bailleur, avec ce qui les rend transférables à CE bail."""
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    return lister_pour_le_bail(
        session, bail, _candidats_du_bailleur(session, user), langue=langue_de_la_requete(request)
    )


@router.post("/baux/{bail_id}/transferer-acces", response_model=List[AccesOut])
def transferer_acces(
    bail_id: int,
    data: TransfertAccesIn,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Remettre des badges au locataire du bail — il les a désormais en main."""
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    candidats = _candidats_du_bailleur(session, user)
    return remettre_les_choisis(
        session, bail, data, candidats, user, langue=langue_de_la_requete(request)
    )


@router.post("/baux/{bail_id}/recuperer-acces", response_model=List[AccesOut])
def recuperer_acces(
    bail_id: int,
    data: TransfertAccesIn = TransfertAccesIn(),
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Les badges du bail reviennent au bailleur — ceux désignés, ou tous.

    Si ``data.vigik_ids`` ou ``data.tc_ids`` sont fournis, seuls ces accès sont
    récupérés. Sinon tous les accès du bail le sont (comportement historique).
    """
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    candidats = _candidats_du_bailleur(session, user)
    return rendre_les_choisis(
        session, bail, data, candidats, user, langue=langue_de_la_requete(request)
    )


@router.get("/baux/{bail_id}/acces/historique", response_model=List[RemiseAccesOut])
def historique_des_acces(
    bail_id: int,
    user: Utilisateur = Depends(require_proprietaire),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Qui a remis ou repris les badges de ce bail, et quand — le conseil compris (#3934).
    L'acheteur d'un lot loué n'y lit rien d'avant sa vente (#4129)."""
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    if est_moderateur(user):
        return historique_du_bail(session, bail)
    ventes = ventes_par_lot(session, [bail.lot_id])[bail.lot_id]
    depuis = debut_du_bailleur(gestes(session, [bail.id])[bail.id], user.id, ventes)
    return historique_du_bail(session, bail, depuis)


# ── Vue locataire : voir les accès reçus de son bailleur ──────────────────────
