"""L'objet tel que le conseil le lit : qui l'a, ce qu'il reste, ce qui est en retard (#4362).

Trois requêtes pour toute la liste, quel que soit le nombre d'objets (#1838) : les détentions
utiles, les comptes cités, les prestataires cités.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Optional

from sqlmodel import Session, col, or_, select

from app.models.core import Prestataire, Utilisateur
from app.models.materiel import CONSOMMABLE, DetentionObjet, ObjetCommun
from app.utils import horloge
from app.utils.archivage import est_archivable
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.lecture import lire_objet
from app.utils.materiel.schemas import DetentionRead, Etat, ObjetRead
from app.utils.messages_api import texte
from app.utils.noms import nom_affiche, nom_auteur
from app.utils.recuperer import precharger

#: Au-delà, l'objet revient à la tournée : « Vu » ou « Introuvable ».
A_VERIFIER_JOURS = 365


def disponibles(objet: ObjetCommun, sorties: int) -> int:
    """PURE. Les exemplaires à leur place : ni dehors, ni perdus."""
    return max(objet.quantite - objet.perdus - sorties, 0)


def etat(objet: ObjetCommun, sorties: int) -> Etat:
    """PURE. Un seul mot pour la carte, dans l'ordre où il importe."""
    if objet.nature == CONSOMMABLE and not objet.quantite:
        return "epuise"
    if objet.perdus >= objet.quantite:
        return "introuvable"
    if objet.en_panne:
        return "en_panne"
    return "disponible" if disponibles(objet, sorties) else "sorti"


def a_verifier(objet: ObjetCommun, sorties: int, maintenant: datetime) -> bool:
    """PURE. À sa place, et personne ne l'a vu depuis un an. Ce qui est sorti a déjà son suivi."""
    if not disponibles(objet, sorties):
        return False
    return (objet.vu_le or objet.cree_le) < maintenant - timedelta(days=A_VERIFIER_JOURS)


def dernieres_par_objet():
    """Les identifiants des dernières détentions finies, une par objet — ce que la liste montre
    et ce que la purge garde plus longtemps (`conservation`)."""
    return (
        select(DetentionObjet.id)
        .where(col(DetentionObjet.rendu_le).is_not(None))
        .distinct(DetentionObjet.objet_id)  # type: ignore[arg-type]
        .order_by(
            col(DetentionObjet.objet_id),
            col(DetentionObjet.rendu_le).desc(),
            col(DetentionObjet.id).desc(),
        )
    )


class Personnes:
    """Les noms que citent des détentions, lus une fois."""

    def __init__(
        self,
        session: Session,
        detentions: Sequence[DetentionObjet],
        lecteur: Utilisateur,
        langue: str = LANGUE_PAR_DEFAUT,
        comptes: Sequence[Optional[int]] = (),
    ) -> None:
        cites = {i for d in detentions for i in (d.detenteur_id, d.saisi_par_id, d.rendu_par_id)}
        ids = {i for i in (*cites, *comptes) if i}
        self._comptes = {u.id: u for u in precharger(session, Utilisateur, ids)} if ids else {}
        entreprises = {d.prestataire_id for d in detentions if d.prestataire_id}
        self._prestataires = (
            {p.id: p.nom for p in precharger(session, Prestataire, entreprises)}
            if entreprises
            else {}
        )
        self._lecteur_id = lecteur.id
        self._langue = langue
        self._aujourd_hui = horloge.aujourd_hui()

    def nom(self, compte_id: Optional[int]) -> Optional[str]:
        compte = self._comptes.get(compte_id)
        return nom_affiche(compte.prenom, compte.nom) if compte else None

    def _detenteur(self, d: DetentionObjet) -> tuple[str, str]:
        if d.detenteur_id:
            return "compte", nom_auteur(self._comptes.get(d.detenteur_id))
        if d.prestataire_id:
            return "prestataire", self._prestataires.get(d.prestataire_id, "")
        if d.nom:
            return "exterieur", d.nom
        return "inconnu", texte(nom_auteur(None), self._langue)

    def lire(self, d: DetentionObjet) -> DetentionRead:
        genre, nom = self._detenteur(d)
        return lire_objet(
            DetentionRead,
            d,
            genre=genre,
            nom=nom,
            moi=d.detenteur_id == self._lecteur_id and d.rendu_le is None,
            en_retard=(
                d.rendu_le is None
                and d.retour_prevu is not None
                and d.retour_prevu < self._aujourd_hui
            ),
            saisi_par_nom=self.nom(d.saisi_par_id),
            rendu_par_nom=self.nom(d.rendu_par_id),
        )


def lire(
    session: Session,
    objets: Sequence[ObjetCommun],
    lecteur: Utilisateur,
    langue: str = LANGUE_PAR_DEFAUT,
) -> list[ObjetRead]:
    ids = [o.id for o in objets]
    if not ids:
        return []
    detentions = session.exec(
        select(DetentionObjet)
        .where(
            col(DetentionObjet.objet_id).in_(ids),
            or_(
                col(DetentionObjet.rendu_le).is_(None),
                col(DetentionObjet.id).in_(dernieres_par_objet()),
            ),
        )
        .order_by(col(DetentionObjet.pris_le), col(DetentionObjet.id))
    ).all()
    personnes = Personnes(session, detentions, lecteur, langue, [o.vu_par_id for o in objets])
    dehors: dict[int, list[DetentionRead]] = defaultdict(list)
    dernieres: dict[int, DetentionRead] = {}
    for d in detentions:
        lue = personnes.lire(d)
        if d.rendu_le is None:
            dehors[d.objet_id].append(lue)
        else:
            dernieres[d.objet_id] = lue
    maintenant = horloge.maintenant()
    return [
        lire_objet(
            ObjetRead,
            o,
            disponibles=disponibles(o, len(dehors[o.id])),
            etat=etat(o, len(dehors[o.id])),
            a_verifier=a_verifier(o, len(dehors[o.id]), maintenant),
            vu_par_nom=personnes.nom(o.vu_par_id),
            archivee=est_archivable("objet_commun", o),
            sorties=dehors[o.id],
            derniere=dernieres.get(o.id),
        ).dans_la_langue(langue)
        for o in objets
    ]


def historique(
    session: Session, objet_id: int, lecteur: Utilisateur, langue: str = LANGUE_PAR_DEFAUT
) -> list[DetentionRead]:
    """Les détentions finies que la conservation garde encore, la plus récente d'abord."""
    detentions = session.exec(
        select(DetentionObjet)
        .where(DetentionObjet.objet_id == objet_id, col(DetentionObjet.rendu_le).is_not(None))
        .order_by(col(DetentionObjet.rendu_le).desc(), col(DetentionObjet.id).desc())
    ).all()
    personnes = Personnes(session, detentions, lecteur, langue)
    return [personnes.lire(d) for d in detentions]


__all__ = [
    "A_VERIFIER_JOURS",
    "Personnes",
    "a_verifier",
    "dernieres_par_objet",
    "disponibles",
    "etat",
    "historique",
    "lire",
]
