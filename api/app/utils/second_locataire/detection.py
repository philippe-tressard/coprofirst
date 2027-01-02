"""Les seconds locataires d'un même logement, et ce qui les explique (#4323).

Deux formes d'un même cas :

- **les deux ont le lot** — lien `locataire` actif ou bail en place ;
- **le second n'a rien** : il a nommé son propriétaire, dont le logement est déjà loué. Son compte
  attend peut-être encore sa validation : c'est le moment où le conseil a besoin de le savoir.

Un propriétaire de plusieurs logements ne désigne personne, sauf si UN seul de ses locataires porte
le nom du second. On ne devine pas l'appartement.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from itertools import combinations
from typing import Literal, Optional

from sqlmodel import Session, select

from app.models.bailleur import GesteBail, NatureGeste
from app.models.copropriete import Lot, NatureLot
from app.models.core import StatutUtilisateur, Utilisateur
from app.utils.bailleur_du_lot import coproprietaires_des_lots
from app.utils.comptes import comptes_en_attente, comptes_ouverts, est_en_attente
from app.utils.designation_lot import nature_du_lot
from app.utils.lecture_unique import lecture_unique
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.locataire_du_bail import baux_a_son_adresse, baux_saisis_pour
from app.utils.rapprochement_noms import _cle_de_nom, meme_famille
from app.utils.rattachement_bailleur import (
    bailleur_designe,
    deja_rattache,
    lots_du_bailleur,
    proposer,
)
from app.utils.rattachement_locataire import lots_d_office, lots_proposes
from app.utils.recuperer import precharger
from app.utils.retour_lot import lots_ecartes
from app.utils.second_locataire.accord import a_confirmer
from app.utils.second_locataire.personnes import (
    Personne,
    arrivees_de,
    locataires_en_place,
)
from app.utils.valeurs import valeur

Hypothese = Literal["meme_foyer", "remplacement", "a_confirmer"]

#: Deux arrivées à moins de six semaines l'une de l'autre peuvent être la même : un couple ne
#: s'inscrit pas le même jour. Au-delà, le second est arrivé après.
MEME_ARRIVEE_JOURS = 45


@dataclass
class Cas:
    """Deux locataires, du premier arrivé au second, et les lots en cause."""

    ancien: Personne
    nouveau: Personne
    #: Ceux qu'ils ont tous les deux ; ceux du premier, si le second n'a encore rien.
    lots: set[int]
    hypothese: Hypothese
    #: Le second a-t-il déjà le lot ?
    rattache: bool
    #: La validation de son compte, qui attend, le lui donnera-t-elle ?
    rattache_a_la_validation: bool = False
    #: Le conseil l'a déjà dit du même foyer.
    decision: Optional[GesteBail] = None
    #: Ce que chacun quitterait : tous les lots qu'il loue au même propriétaire.
    quitterait: dict[str, set[int]] = field(default_factory=dict)

    @property
    def a_decider(self) -> bool:
        return not (self.rattache and self.hypothese == "meme_foyer")


def hypothese(ancien: Personne, nouveau: Personne) -> Hypothese:
    """PURE. Le même nom l'emporte ; puis l'arrivée du second, si elle ne se confond pas avec
    celle du premier."""
    if meme_famille(ancien.famille, nouveau.famille):
        return "meme_foyer"
    apres = nouveau.arrivee > ancien.arrivee + timedelta(days=MEME_ARRIVEE_JOURS)
    if nouveau.nouvel_arrivant and (apres or not ancien.nouvel_arrivant):
        return "remplacement"
    return "remplacement" if apres and nouveau.entree else "a_confirmer"


def _decisions(session: Session) -> list[tuple[set[str], set[str], GesteBail]]:
    """Les foyers que le conseil a confirmés : qui, avec qui, et sa ligne d'historique."""
    lues = session.exec(
        select(GesteBail).where(GesteBail.geste == NatureGeste.meme_foyer.value)
    ).all()
    dites = []
    for g in lues:
        for c in json.loads(g.changements or "[]"):
            if c["champ"] == "foyer":
                dites.append((set(c["ancien"]), set(c["nouveau"]), g))
    return dites


def _deja_dit(decisions, un: Personne, autre: Personne) -> Optional[GesteBail]:
    for a, b, geste in decisions:
        if (a & un.refs and b & autre.refs) or (a & autre.refs and b & un.refs):
            return geste
    return None


def _en_place(personnes: list[Personne]) -> list[Cas]:
    par_lot: dict[int, list[Personne]] = defaultdict(list)
    for p in sorted(personnes, key=lambda p: (p.arrivee, p.connue_depuis, p.ref)):
        for lot_id in p.lots:
            par_lot[lot_id].append(p)
    cas: dict[tuple[str, str], Cas] = {}
    for lot_id, ses_locataires in sorted(par_lot.items()):
        for ancien, nouveau in combinations(ses_locataires, 2):
            connu = cas.setdefault(
                (ancien.ref, nouveau.ref),
                Cas(ancien, nouveau, set(), hypothese(ancien, nouveau), rattache=True),
            )
            connu.lots.add(lot_id)
    return list(cas.values())


def lots_designes(session: Session, compte: Utilisateur) -> set[int]:
    """Les lots du propriétaire que ce locataire a nommé : au fichier des lots, sinon ceux du
    copropriétaire inscrit."""
    proposes = {lot.id for lots in lots_proposes(compte, session).values() for lot in lots}
    if proposes:
        return proposes
    bailleur = bailleur_designe(compte, session)
    if bailleur is None:
        return set()
    return lots_du_bailleur(session, bailleur) - lots_ecartes(session, compte.id)


def _logements(session: Session, lot_ids: set[int]) -> set[int]:
    return {
        lot.id
        for lot in precharger(session, Lot, lot_ids)
        if nature_du_lot(lot) == NatureLot.logement
    }


def _donnes_a_la_validation(session: Session, compte: Utilisateur) -> set[int]:
    """Les lots qu'il recevra, dans l'ordre où `auto_match_pour_utilisateur` les cherche."""
    if siens := baux_a_son_adresse(session, compte):
        return {b.lot_id for b in siens}
    if proposition := proposer(compte, session):
        return set() if proposition.attend else {proposition.lot_id}
    return {lot.id for lot in lots_d_office(compte, session)}


def _sans_lot(session: Session, personnes: list[Personne]) -> list[Cas]:
    connus = {p.compte.id for p in personnes if p.compte}
    seuls = [
        c
        for c in [*comptes_ouverts(session), *comptes_en_attente(session)]
        if valeur(c.statut) == StatutUtilisateur.locataire.value
        and c.nom_proprietaire
        and c.id not in connus
        and not deja_rattache(c, session)
    ]
    arrivees = arrivees_de(session, [c.id for c in seuls])
    trouves = []
    for compte in seuls:
        designes = lots_designes(session, compte)
        nouveau = Personne(compte=compte, declaree=arrivees.get(compte.id))
        cibles = _logements(session, designes) or designes
        if len(cibles) > 1:
            cibles = {
                i
                for i in cibles
                if any(i in p.lots and meme_famille(p.famille, nouveau.famille) for p in personnes)
            }
        if len(cibles) != 1:
            continue
        donnes = _donnes_a_la_validation(session, compte) if est_en_attente(compte) else set()
        for ancien in personnes:
            lots = ancien.lots & designes
            if not ancien.lots & cibles:
                continue
            #  Le bail saisi à son nom, ou sans nom, l'attend : la validation le lui donne. Restée
            #  sans lot ensuite, elle se montre, et le conseil le lui donne d'ici.
            if lots & donnes and (ancien.est(compte) or not ancien.famille):
                continue
            trouves.append(
                Cas(
                    ancien,
                    nouveau,
                    lots,
                    hypothese(ancien, nouveau),
                    rattache=False,
                    rattache_a_la_validation=bool(lots & donnes),
                )
            )
    return trouves


def _foyers_de_proche_en_proche(cas: list[Cas]) -> None:
    """Du même foyer que quelqu'un, on l'est de tout son foyer : l'enfant et le conjoint d'un
    couple dont le nom diffère ne se redemandent pas deux à deux."""
    foyer: dict[str, str] = {}

    def tete(ref: str) -> str:
        while foyer.get(ref, ref) != ref:
            ref = foyer[ref]
        return ref

    for c in cas:
        if not c.a_decider:
            foyer[tete(c.nouveau.ref)] = tete(c.ancien.ref)
    for c in cas:
        if c.rattache and tete(c.nouveau.ref) == tete(c.ancien.ref):
            c.hypothese = "meme_foyer"


def _ce_que_chacun_quitterait(session: Session, cas: list[Cas]) -> None:
    lots = {i for c in cas for p in (c.ancien, c.nouveau) for i in p.lots}
    if not lots:
        return
    inscrits, fichier = coproprietaires_des_lots(session, lots), nom_du_fichier_par_lot(session)

    def meme_proprietaire(un: int, autre: int) -> bool:
        nom = _cle_de_nom(fichier.get(un))
        return bool(inscrits[un] & inscrits[autre]) or bool(
            nom and nom == _cle_de_nom(fichier.get(autre))
        )

    for c in cas:
        for p in (c.ancien, c.nouveau):
            c.quitterait[p.ref] = {
                i for i in p.lots if i in c.lots or any(meme_proprietaire(i, j) for j in c.lots)
            }


def detecter(session: Session) -> list[Cas]:
    """Chaque paire de locataires d'un même logement, du plus récent second au plus ancien."""
    with lecture_unique():
        personnes = locataires_en_place(session)
        cas = [*_en_place(personnes), *_sans_lot(session, personnes)]
    decisions = _decisions(session) if cas else []
    for c in cas:
        c.decision = _deja_dit(decisions, c.ancien, c.nouveau)
        if c.decision:
            c.hypothese = "meme_foyer"
    _foyers_de_proche_en_proche(cas)
    _ce_que_chacun_quitterait(session, cas)
    return sorted(cas, key=lambda c: (c.nouveau.arrivee, c.nouveau.connue_depuis), reverse=True)


def _cas_de(session: Session, user: Utilisateur) -> list[Cas]:
    """Ce que le conseil a à décider de ce locataire sans lot."""
    if valeur(user.statut) != StatutUtilisateur.locataire.value:
        return []
    return [
        c
        for c in detecter(session)
        if not c.rattache and c.nouveau.compte and c.nouveau.compte.id == user.id
    ]


def occupation_du_logement(session: Session, user: Utilisateur) -> dict[str, list[str]]:
    """Pourquoi ce locataire reste sans lot (`annonce_compte`) : qui loue déjà le logement qu'il
    désigne (`deja_loue`), sinon qui y est attendu (`promis_a`) — l'écran du conseil ne montre pas
    celui-là."""
    dit: dict[str, list[str]] = {"deja_loue": [], "promis_a": []}
    if valeur(user.statut) != StatutUtilisateur.locataire.value or deja_rattache(user, session):
        return dit
    dit["deja_loue"] = [c.ancien.nom for c in _cas_de(session, user) if not c.ancien.est(user)]
    designes = lots_designes(session, user)
    logements = _logements(session, designes)
    if not dit["deja_loue"] and len(logements) == 1:
        #  Ce que « Mes lots » lui répondrait : ses baux s'y cherchent sur tous ces lots.
        siens = baux_saisis_pour(session, user, sorted(designes), elle_repond=True)
        attendus = a_confirmer(session, user, logements, siens)
        dit["promis_a"] = list(dict.fromkeys(p.nom for p in attendus))
    return dit


def se_decide_a_l_ecran(session: Session, user: Utilisateur, demandes: set[int]) -> bool:
    """« Même foyer », avec n'importe lequel d'entre eux, lui donnerait-il TOUS ces lots ? Une fois
    répondu, elle a un lot et quitte la liste : le reste ne s'y donnerait plus."""
    cas = _cas_de(session, user)
    return bool(cas) and all(demandes <= c.lots for c in cas)


__all__ = [
    "MEME_ARRIVEE_JOURS",
    "Cas",
    "Hypothese",
    "detecter",
    "hypothese",
    "lots_designes",
    "occupation_du_logement",
    "se_decide_a_l_ecran",
]
