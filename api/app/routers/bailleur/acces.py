"""Les accès (Vigik, télécommandes) qui suivent un bail — et la vue du locataire.

Un bailleur TRANSFÈRE ses badges au locataire pour la durée du bail, puis les
RÉCUPÈRE à la sortie. `mon-bail` est le pendant côté locataire : ce qu'il voit de
son propre bail, y compris les accès qui lui ont été confiés.

Depuis #1194 (23/09/2026), les badges d'un bailleur sont ceux dont il est
PORTEUR — ceux de ses lots (`utils/porteurs_acces`) —, et « remettre » met le
badge dans la main du locataire du bail (`utils/acces_bail`). Les jumeaux
vigik/télécommande qui doublaient chaque route sont fondus sur `TYPES_ACCES`.
"""

from datetime import date, datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session, select

from app.utils.batiments import libelle_batiment_ou
from app.auth.deps import get_current_user, require_proprietaire
from app.database import get_session
from app.models.core import Lot, Batiment, StatutBail, Utilisateur, StatutAcces
from pydantic import BaseModel, computed_field
from app.auth.appartenance import exiger_bail_du_bailleur
from app.utils.acces_bail import (
    baux_en_cours_du_locataire,
    baux_en_cours_du_bailleur,
    confies,
    historique,
    hors_bail_du_lot,
    remettre,
    rendre_au_bailleur,
)
from app.utils.acces_gestes import etat_avant, noter_modifie, noter_si_modifie
from app.utils.entree_bail import entree_servie
from app.utils.etages import etage_label
from app.utils import noms
from app.utils.lecture import lire_objet
from app.utils.recuperer import precharger
from app.utils.libelles_lot import libelle_type_complet, libelle_type_lot
from app.utils.porteurs_acces import acces_de
from app.utils.types_acces import TYPES_ACCES
from app.utils.valeurs import valeur
from app.utils.langue import langue_de_la_requete
from app.utils.messages_api import texte


router = APIRouter()


def _lot_info(
    lot_map: dict, session: Session, lot_id: Optional[int], *, langue: str
) -> tuple[Optional[str], Optional[str]]:
    """Le type d'un lot et son libellé « Bât. A — Lot 12 ».

    🔴 Cette fonction était écrite DEUX FOIS, à l'identique, dans ce fichier —
    une fermeture par endpoint (09/09/2026). Deux copies dans le même fichier ne
    se voient pas : elles sont à cinquante lignes l'une de l'autre, chacune sous
    son endpoint, et la relecture d'un endpoint ne montre jamais l'autre.

    Elles portaient à elles seules deux des onze écritures de « Bât. {numero} »
    que `utils/batiments` rassemble.

    ⚠️ Le repli « Sans bâtiment » reste ICI : c'est le seul des onze appelants à
    l'employer, et `libelle_batiment` ne l'impose à personne.
    """
    lot = lot_map.get(lot_id) if lot_id else None
    if not lot:
        return None, None
    lot_type = valeur(lot.type)
    bat = session.get(Batiment, lot.batiment_id) if lot.batiment_id else None
    batiment = libelle_batiment_ou(bat, texte("Sans bâtiment", langue), langue=langue)
    return lot_type, f"{batiment} — {texte('Lot', langue)} {lot.numero}"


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


class TransfertAccesIn(BaseModel):
    vigik_ids: List[int] = []
    tc_ids: List[int] = []


#: Le champ du corps de transfert qui porte les identifiants de chaque type —
#: le contrat du front, qui envoie `vigik_ids` et `tc_ids`.
_CHAMP_IDS = {"vigik": "vigik_ids", "telecommande": "tc_ids"}


def _sortie(session: Session, lot_map: dict, cle: str, o, *, langue: str, **extra) -> AccesOut:
    """Un badge tel que les écrans du bail le lisent — une écriture pour les deux types."""
    lot_type, lot_label = _lot_info(lot_map, session, o.lot_id, langue=langue)
    return lire_objet(
        AccesOut,
        o,
        type=cle,
        lot_type=lot_type,
        lot_libelle_type=libelle_type_lot(lot_type, langue) if lot_type else None,
        lot_label=lot_label,
        **extra,
    )


def _motif_non_transferable(cle: str, o, bail, nature_bail: str, lot_map: dict) -> Optional[str]:
    """Pourquoi ce badge ne peut pas partir avec ce bail — `None` s'il le peut.

    🔴 Écrite DEUX fois jusqu'au 23/09/2026 (#1194) — la liste et le transfert —,
    et elles divergeaient : la liste acceptait un Vigik posé sur un lot qui n'est
    ni un parking ni une cave, que le transfert refusait ensuite. La plus stricte
    prévaut.
    """
    if o.statut != StatutAcces.actif:
        return "Accès inactif"
    #  « Chez le locataire » SANS bail, sur le lot de ce bail : remis avant que le bail
    #  existe (l'import, la déclaration du locataire). Il se remet et se reprend ici (#3955).
    if o.chez_locataire and o.bail_id != bail.id and not hors_bail_du_lot(o, bail):
        return "Déjà affecté à un autre bail"
    if cle == "vigik":
        if nature_bail != "appartement":
            return "Vigik non autorisé pour un bail parking/cave"
        lot = lot_map.get(o.lot_id) if o.lot_id else None
        if lot is not None and valeur(lot.type) != "appartement":
            return "Vigik uniquement issu d'un lot appartement"
    return None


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
            motif = _motif_non_transferable(t.cle, o, bail, nature_bail, lot_map)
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
    batiments = precharger(
        session, Batiment, {lot.batiment_id for lot in lot_map.values()} - {None}
    )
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
    if bail.statut == StatutBail.termine:
        raise HTTPException(400, "Bail terminé — impossible de transférer des accès")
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
            motif = _motif_non_transferable(t.cle, o, bail, nature_bail, lot_map)
            if motif:
                raise HTTPException(400, motif)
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

    Un badge « chez le locataire » du lot, sans bail, revient aussi s'il est DÉSIGNÉ
    (#3955) — jamais par « tout » : il n'a pas été confié par ce bail. 🔒 Il doit être
    parmi les `candidats` : l'identifiant d'un badge d'un autre est ignoré.
    """
    lot_map = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    choix = None
    if data.vigik_ids or data.tc_ids:
        choix = {cle: getattr(data, champ) for cle, champ in _CHAMP_IDS.items()}
        for cle, ids in choix.items():
            for o in candidats.get(cle, []):
                if o.id in ids and hors_bail_du_lot(o, bail):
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


def historique_du_bail(session: Session, bail) -> List[RemiseAccesOut]:
    """Les remises et retours des badges de ce bail, le plus récent d'abord."""
    lignes = historique(session, bail.id)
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
    """Qui a remis ou repris les badges de ce bail, et quand — le conseil compris (#3934)."""
    bail = exiger_bail_du_bailleur(session, bail_id, user)
    return historique_du_bail(session, bail)


# ── Vue locataire : voir les accès reçus de son bailleur ──────────────────────


@router.get("/mes-acces-recus", response_model=List[AccesOut])
def mes_acces_recus(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire : voir les Vigik/TC qui lui ont été confiés par son bailleur."""
    langue = langue_de_la_requete(request)
    baux = baux_en_cours_du_locataire(session, user.id)
    return [
        _sortie(session, {}, cle, o, langue=langue)
        for b in baux
        for cle, o in confies(session, b.id)
    ]


# ── Vue locataire : son bail actif ────────────────────────────────────────────


class BailLocataireOut(BaseModel):
    id: int
    lot_id: int
    lot_numero: Optional[str] = None
    lot_type: Optional[str] = None
    lot_type_appartement: Optional[str] = None
    #: Le type du lot et sa précision en clair — « Appartement – T3 » (#2507).
    lot_libelle_type_complet: Optional[str] = None
    lot_etage: Optional[int] = None
    #: L'étage en clair — « RDC », « 2ème », « SS 1 » ; vide sans étage (#2633).
    lot_etage_libelle: str = ""
    lot_superficie: Optional[float] = None
    lot_batiment_nom: Optional[str] = None
    bailleur_nom: str
    bailleur_prenom: str
    bailleur_email: Optional[str]
    bailleur_telephone: Optional[str]
    date_entree: date
    #: Faux : personne ne connaît la date ; `date_entree` est le jour de la saisie (#3956).
    date_entree_connue: bool = True
    date_sortie_prevue: Optional[date]
    statut: StatutBail
    acces: List[AccesOut] = []

    class Config:
        from_attributes = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bailleur_nom_affiche(self) -> str:
        """« Prénom NOM » du bailleur (`utils/noms.nom_affiche`), servi au locataire (#2633)."""
        return noms.nom_affiche(self.bailleur_prenom, self.bailleur_nom)


@router.get("/mon-bail", response_model=Optional[BailLocataireOut])
def mon_bail(
    user: Utilisateur = Depends(get_current_user),
    session: Session = Depends(get_session),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    """Locataire inscrit : voir son bail actif et les accès confiés par le bailleur."""
    langue = langue_de_la_requete(request)
    bail = next(iter(baux_en_cours_du_locataire(session, user.id)), None)
    if not bail:
        return None
    #  Un bail sans bailleur inscrit (#3778) : les champs du bailleur restent vides.
    bailleur = session.get(Utilisateur, bail.bailleur_id) if bail.bailleur_id else None
    bail_lot = session.get(Lot, bail.lot_id)
    bail_bat = (
        session.get(Batiment, bail_lot.batiment_id) if (bail_lot and bail_lot.batiment_id) else None
    )
    acces_list = [
        _sortie(session, {}, cle, o, langue=langue) for cle, o in confies(session, bail.id)
    ]
    return lire_objet(
        BailLocataireOut,
        bail,
        lot_numero=bail_lot.numero if bail_lot else None,
        lot_type=valeur(bail_lot.type) if bail_lot else None,
        lot_type_appartement=bail_lot.type_appartement if bail_lot else None,
        lot_libelle_type_complet=(
            libelle_type_complet(bail_lot.type, bail_lot.type_appartement, langue)
            if bail_lot
            else None
        ),
        lot_etage=bail_lot.etage if bail_lot else None,
        lot_etage_libelle=etage_label(bail_lot.etage, langue=langue) if bail_lot else "",
        lot_superficie=bail_lot.superficie if bail_lot else None,
        #  🔴 `bail_bat.nom` jusqu'au 02/10/2026 (#1563) : `Batiment` n'a pas de
        #  `nom`, et la route levait dès que le lot du bail avait un bâtiment —
        #  le locataire lisait « Impossible de charger votre bail ».
        lot_batiment_nom=libelle_batiment_ou(bail_bat, None, langue=langue),
        **entree_servie(bail),
        bailleur_nom=bailleur.nom if bailleur else "",
        bailleur_prenom=bailleur.prenom if bailleur else "",
        bailleur_email=bailleur.email if bailleur else None,
        bailleur_telephone=bailleur.telephone if bailleur else None,
        acces=acces_list,
    )
