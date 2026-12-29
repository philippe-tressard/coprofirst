"""Les seconds locataires, tels que le conseil les lit dans « Comptes & accès » (#4323)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session

from app.models.copropriete import Lot
from app.models.core import Utilisateur
from app.utils import horloge
from app.utils.bailleur_du_lot import coproprietaires_des_lots
from app.utils.comptes import est_en_attente
from app.utils.libelles_lot import nom_du_lot
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.noms import nom_affiche, nom_du_fichier_affiche
from app.utils.recuperer import precharger
from app.utils.second_locataire.detection import Cas, Hypothese, detecter
from app.utils.second_locataire.personnes import Personne


class LocataireLu(BaseModel):
    """L'un des deux. `ref` le désigne dans les gestes."""

    ref: str
    nom_affiche: str
    #: Son arrivée, si on la connaît.
    arrive_le: Optional[date] = None
    #: Le jour où il s'est inscrit ; vide sans compte.
    inscrit_le: Optional[date] = None
    #: Son compte attend encore la réponse du conseil : aucun geste avant elle.
    a_valider: bool = False
    #: Les lots qu'il loue au même propriétaire, donc ceux que son départ libère.
    lots: list[str]


class SecondLocataireLu(BaseModel):
    ancien: LocataireLu
    nouveau: LocataireLu
    hypothese: Hypothese
    lots: list[str]
    proprietaire: Optional[str] = None
    #: Le second a-t-il déjà le lot ?
    rattache: bool
    #: Faux : du même foyer, rien n'est attendu du conseil.
    a_decider: bool
    decide_le: Optional[datetime] = None
    decide_par: Optional[str] = None


def _proprietaires(session: Session, cas: list[Cas]) -> dict[int, str]:
    """`{lot: son propriétaire}` : les comptes inscrits, sinon le fichier des lots."""
    lots = {i for c in cas for i in c.lots}
    inscrits = coproprietaires_des_lots(session, lots)
    comptes = {
        c.id: nom_affiche(c.prenom, c.nom)
        for c in precharger(session, Utilisateur, {i for ids in inscrits.values() for i in ids})
    }
    fichier = nom_du_fichier_par_lot(session) if lots else {}
    return {
        lot_id: ", ".join(sorted(comptes[i] for i in inscrits[lot_id]))
        or nom_du_fichier_affiche(fichier.get(lot_id))
        for lot_id in lots
    }


def lister(session: Session, langue: str) -> list[SecondLocataireLu]:
    """Ce qui attend le conseil, puis les foyers reconnus ; le plus récent d'abord."""
    cas = detecter(session)
    proprietaires = _proprietaires(session, cas)
    ids = {i for c in cas for i in c.lots.union(*c.quitterait.values())}
    lots = {
        lot.id: nom_du_lot(lot, langue)
        for lot in sorted(precharger(session, Lot, ids), key=lambda lot: lot.id)
    }
    decideurs = {
        u.id: nom_affiche(u.prenom, u.nom)
        for u in precharger(
            session,
            Utilisateur,
            {c.decision.acteur_id for c in cas if c.decision and c.decision.acteur_id},
        )
    }

    def noms(voulus: Iterable[int]) -> list[str]:
        return [lots[i] for i in sorted(voulus)]

    def personne(c: Cas, p: Personne) -> LocataireLu:
        return LocataireLu(
            ref=p.ref,
            nom_affiche=p.nom,
            arrive_le=p.entree,
            inscrit_le=horloge.jour_civil(p.compte.cree_le) if p.compte else None,
            a_valider=bool(p.compte and est_en_attente(p.compte)),
            lots=noms(c.quitterait[p.ref]),
        )

    servis = [
        SecondLocataireLu(
            ancien=personne(c, c.ancien),
            nouveau=personne(c, c.nouveau),
            hypothese=c.hypothese,
            lots=noms(c.lots),
            proprietaire=proprietaires[min(c.lots)] or None,
            rattache=c.rattache,
            a_decider=c.a_decider,
            decide_le=c.decision.le if c.decision else None,
            decide_par=decideurs.get(c.decision.acteur_id or 0) if c.decision else None,
        )
        for c in cas
    ]
    return sorted(servis, key=lambda s: not s.a_decider)


__all__ = ["LocataireLu", "SecondLocataireLu", "lister"]
