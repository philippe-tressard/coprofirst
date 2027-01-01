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
from app.utils.comptes import est_en_attente
from app.utils.libelles_lot import nom_du_lot
from app.utils.messages_api import texte
from app.utils.noms import nom_affiche
from app.utils.proprietaires_du_lot import noms_des_proprietaires
from app.utils.recuperer import precharger
from app.utils.second_locataire.detection import Cas, Hypothese, detecter
from app.utils.second_locataire.personnes import SANS_NOM, Personne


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
    #: Son compte attend : le valider lui donne-t-il le logement ? Sinon, la réponse se fait ici.
    rattache_a_la_validation: bool
    #: Faux : du même foyer, rien n'est attendu du conseil.
    a_decider: bool
    decide_le: Optional[datetime] = None
    decide_par: Optional[str] = None


def lister(session: Session, langue: str) -> list[SecondLocataireLu]:
    """Ce qui attend le conseil, puis les foyers reconnus ; le plus récent d'abord."""
    cas = detecter(session)
    proprietaires = noms_des_proprietaires(session, {i for c in cas for i in c.lots})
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
            nom_affiche=p.nom if p.nom != SANS_NOM else texte(SANS_NOM, langue),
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
            rattache_a_la_validation=c.rattache_a_la_validation,
            a_decider=c.a_decider,
            decide_le=c.decision.le if c.decision else None,
            decide_par=decideurs.get(c.decision.acteur_id or 0) if c.decision else None,
        )
        for c in cas
    ]
    return sorted(servis, key=lambda s: not s.a_decider)


__all__ = ["LocataireLu", "SecondLocataireLu", "lister"]
