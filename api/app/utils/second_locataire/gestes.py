"""Ce que le conseil décide de deux locataires d'un même logement (#4323).

- **Même foyer** : le second reçoit le lot s'il ne l'avait pas, et la décision s'écrit à
  l'historique du lot — c'est elle qui fait taire l'alerte.
- **Départ de l'un des deux** : LE geste de fin de bail (`utils/fin_de_bail.remplacer`). Celui qui
  louait sans bail en reçoit un, terminé aussitôt : sans lui, son passage ne laisserait aucune
  trace et son compte resterait « sans départ enregistré » (`depart_compte/regles.departs`). Ce
  bail-là porte sa marque (`NatureGeste.parti_sans_bail`) et s'efface trois ans après, comme tout
  ce qui touche un lot loué sans bail (`utils/purge_historique_bail`).

Le cas est recalculé avant d'agir : entre l'écran et le clic, quelqu'un a pu le régler.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail, NatureGeste
from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils import horloge
from app.utils.acces_bail import adopter_declares
from app.utils.bailleur_du_lot import bailleur_du_lot, lot_sans_bail
from app.utils.comptes import est_en_attente
from app.utils.fin_de_bail import remplacer
from app.utils.historique_bail import changement, tracer
from app.utils.journal_securite import journaliser_securite
from app.utils.locataire_du_bail import baux_saisis_pour, rattacher_compte
from app.utils.lots_rattaches import liens_actifs_de
from app.utils.rattachement_locataire import lier_locataire, rejoindre
from app.utils.recuperer import precharger
from app.utils.retour_lot import lots_ecartes
from app.utils.second_locataire.detection import Cas, detecter, lots_designes
from app.utils.second_locataire.personnes import Personne

CAS_CHANGE = "Cette situation a changé depuis : relisez la liste"
COMPTE_A_VALIDER = "Validez d'abord le compte de cette personne"
DEPART_A_VENIR = "Un départ à venir s'enregistre sur le bail, dans l'onglet Baux"
DEPART_AVANT_L_ARRIVEE = "Le départ ne peut pas être avant l'arrivée de cette personne"
RIEN_A_QUITTER = "Cette personne ne loue aucun de ces lots"


def _trouver(session: Session, ancien: str, nouveau: str) -> Optional[Cas]:
    return next(
        (c for c in detecter(session) if (c.ancien.ref, c.nouveau.ref) == (ancien, nouveau)), None
    )


def _le_cas(session: Session, ancien: str, nouveau: str) -> Cas:
    """Le cas tel qu'il est maintenant, ses lots verrouillés : deux membres du conseil qui
    répondent ensemble passent l'un après l'autre — 409 pour le second."""
    vu = _trouver(session, ancien, nouveau)
    if vu:
        session.exec(select(Lot.id).where(col(Lot.id).in_(vu.lots)).with_for_update()).all()
        vu = _trouver(session, ancien, nouveau)
    if vu is None:
        raise HTTPException(409, CAS_CHANGE)
    if vu.nouveau.compte and est_en_attente(vu.nouveau.compte):
        raise HTTPException(409, COMPTE_A_VALIDER)
    return vu


def _donner_les_lots(session: Session, qui: Personne, lots: set[int]) -> None:
    """Son lien et les badges de ces lots — sauf sous un bail à son nom, qui remet les siens."""
    sans_bail = {i for i in lots if not qui.baux_sur(i)}
    if qui.compte and sans_bail:
        lier_locataire(session, qui.compte.id, precharger(session, Lot, sans_bail))


def _faire_entrer(session: Session, compte: Utilisateur, lots: set[int], conseil_id: int) -> None:
    """Il n'avait rien : ces lots, et les baux saisis à son nom s'il y en a — celui d'un autre de
    sa famille reste à cet autre.

    La trace dit, sur chaque bail et sur chaque lot sans bail, que c'est le conseil qui l'y a mis :
    ses autres questions restent ouvertes (`rattachement_locataire.lots_proposes`)."""
    #  Cherchés sur tous ceux qu'il désigne, et pas sur les seuls lots du cas (`baux_saisis_pour`).
    partout = lots | lots_designes(session, compte)
    saisis = baux_saisis_pour(session, compte, sorted(partout))
    donnes = precharger(session, Lot, lots)
    rejoindre(session, compte, donnes, saisis=saisis, conseil_id=conseil_id)
    session.flush()
    sans_bail = lots - {bail.lot_id for bail in saisis}
    for lot_id in sorted(sans_bail & {li.lot_id for li in liens_actifs_de(session, compte.id)}):
        donne = lot_sans_bail(session, lot_id, compte.id)
        tracer(session, donne, NatureGeste.locataire_inscrit, conseil_id)


def meme_foyer(session: Session, ancien: str, nouveau: str, conseil: Utilisateur) -> None:
    """Ces deux locataires vivent ensemble. Ne committe pas."""
    cas = _le_cas(session, ancien, nouveau)
    if not cas.a_decider:
        raise HTTPException(409, CAS_CHANGE)
    if not cas.rattache:
        _faire_entrer(session, cas.nouveau.compte, cas.lots, conseil.id)
    lot_id = min(cas.lots)
    bail = next((b for p in (cas.ancien, cas.nouveau) for b in p.baux_sur(lot_id)), None)
    comptes = [p.compte.id for p in (cas.nouveau, cas.ancien) if p.compte]
    tracer(
        session,
        #  Sans bail à ce lot, les deux y sont par leur compte.
        bail or lot_sans_bail(session, lot_id, comptes[0]),
        NatureGeste.meme_foyer,
        conseil.id,
        #  Des numéros, jamais un nom : ce que `detection` relit.
        [
            {
                "champ": "foyer",
                "ancien": sorted(cas.ancien.refs),
                "nouveau": sorted(cas.nouveau.refs),
            }
        ],
    )
    journaliser_securite(
        "meme_foyer_confirme",
        acteur_id=conseil.id,
        cible_id=cas.nouveau.compte.id if cas.nouveau.compte else None,
        detail="lots " + ",".join(str(i) for i in sorted(cas.lots)),
    )


def _arrivee_sur(parti: Personne, lots: set[int], jour: date) -> Optional[date]:
    """Son arrivée sur CES lots — un bail ailleurs n'en dit rien. 422 si elle suit le départ."""
    ici = replace(parti, baux=[b for b in parti.baux if b.lot_id in lots])
    if any(d and d > jour for d in (ici.entree, *(b.date_entree for b in ici.baux))):
        raise HTTPException(422, DEPART_AVANT_L_ARRIVEE)
    return ici.entree


def _baux_a_terminer(
    session: Session,
    parti: Personne,
    lots: set[int],
    entree: Optional[date],
    conseil: Utilisateur,
) -> list[LocationBail]:
    """Le bail de chacun de ces lots, au nom de celui qui part — écrit s'il louait sans bail."""
    baux: list[LocationBail] = []
    for lot_id in sorted(lots):
        siens = parti.baux_sur(lot_id)
        for bail in siens:
            if parti.compte and bail.locataire_id is None:
                #  Saisi à son nom, jamais lié à son compte : son départ doit fermer les deux.
                rattacher_compte(bail, parti.compte.id)
                tracer(session, bail, NatureGeste.locataire_inscrit, conseil.id)
        if not siens:
            bail = LocationBail(
                lot_id=lot_id, bailleur_id=bailleur_du_lot(session, lot_id), date_entree=entree
            )
            rattacher_compte(bail, parti.compte.id)
            session.add(bail)
            session.flush()
            #  Sa marque : ce bail ne vit que le temps de son historique, trois ans.
            dite = [changement("date_entree", None, entree)] if entree else []
            tracer(session, bail, NatureGeste.parti_sans_bail, conseil.id, dite)
            siens = [bail]
        baux += siens
    for bail in baux:
        adopter_declares(session, bail)
    return baux


def depart(
    session: Session,
    ancien: str,
    nouveau: str,
    parti: str,
    jour: Optional[date],
    conseil: Utilisateur,
) -> None:
    """L'un des deux est parti, `parti` dit lequel : ses baux se terminent, l'autre a la suite.
    Ne committe pas."""
    jour = jour or horloge.aujourd_hui()
    if jour > horloge.aujourd_hui():
        raise HTTPException(422, DEPART_A_VENIR)
    cas = _le_cas(session, ancien, nouveau)
    if parti not in (ancien, nouveau):
        raise HTTPException(409, CAS_CHANGE)
    sort, reste = (cas.ancien, cas.nouveau) if parti == ancien else (cas.nouveau, cas.ancien)
    lots = cas.quitterait[sort.ref]
    if not lots:
        raise HTTPException(409, RIEN_A_QUITTER)
    finis = _baux_a_terminer(session, sort, lots, _arrivee_sur(sort, lots, jour), conseil)
    suivants = [b for i in sorted(lots) for b in reste.baux_sur(i)[-1:]]
    remplacer(session, finis, suivants, jour, conseil)
    session.flush()
    if cas.rattache:
        _donner_les_lots(session, reste, cas.lots)
    elif reste.compte:
        _faire_entrer(
            session, reste.compte, lots - lots_ecartes(session, reste.compte.id), conseil.id
        )
    journaliser_securite(
        "depart_de_locataire",
        acteur_id=conseil.id,
        cible_id=sort.compte.id if sort.compte else None,
        detail="baux " + ",".join(str(b.id) for b in finis),
    )


__all__ = ["depart", "meme_foyer"]
