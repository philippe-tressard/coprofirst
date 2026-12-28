"""Les badges qu'un bail fait passer du bailleur au locataire — écrit une fois (#1194).

## Un seul sens de « chez le locataire »

Jusqu'au 23/09/2026, la même case disait deux choses opposées :

| Chemin | `chez_locataire` | `user_id` (en main) |
|---|---|---|
| l'import du syndic | vrai | le **locataire** |
| la remise par le bail | vrai | le **bailleur** — resté tel quel |

Elle ne dit plus qu'une chose : **le badge est chez le locataire du lot**, et
`user_id` est celui qui l'a en main — le locataire du bail, ou personne de
connu s'il n'a pas de compte. Ses porteurs, eux, se lisent sur le lot
(`utils/porteurs_acces`) : le bailleur ne perd pas de vue ce qu'il a confié.

## 🔴 Ce que ce module remplace

Le retour au bailleur était écrit **deux fois** — à la récupération et à la fin
du bail —, chacune en deux jumeaux vigik/télécommande, et toutes quatre filtraient
sur `user_id == bailleur` : un badge remis par l'import, dont le détenteur était
le locataire, ne revenait jamais.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import object_session
from sqlmodel import Session, select

from app.models.acces import RemiseAcces
from app.models.bailleur import LocationBail, RemiseObjet, StatutBail
from app.utils.bailleur_du_lot import bailleur_du_lot, etranger_au_lot
from app.utils.baux_en_cours import clause_en_attente, clause_en_place, en_attente
from app.utils.types_acces import TYPES_ACCES
from app.utils.ventes import sorti_par_une_vente


def baux_du_locataire(session: Session, locataire_id: int) -> list[LocationBail]:
    """Tous les baux de ce locataire, terminés compris, le plus récent d'abord (#3974) — hors
    celui qui attend le départ du précédent (#4132)."""
    return list(
        session.exec(
            select(LocationBail)
            .where(LocationBail.locataire_id == locataire_id, ~clause_en_attente())
            .order_by(LocationBail.cree_le.desc())  # type: ignore[attr-defined]
        ).all()
    )


def baux_en_cours_du_locataire(session: Session, locataire_id: int) -> list[LocationBail]:
    """Les baux de ce locataire qui ne sont pas terminés (#3432) — hors celui qui attend le
    départ du locataire précédent : il ne donne pas encore le lot (`baux_en_cours`, #4132)."""
    return list(
        session.exec(
            select(LocationBail).where(LocationBail.locataire_id == locataire_id, clause_en_place())
        ).all()
    )


def baux_en_cours_du_bailleur(session: Session, bailleur_id: int) -> list[LocationBail]:
    """Les baux de ce bailleur qui ne sont pas terminés (#3955)."""
    return list(
        session.exec(
            select(LocationBail).where(
                LocationBail.bailleur_id == bailleur_id,
                LocationBail.statut != StatutBail.termine,
            )
        ).all()
    )


def hors_bail_du_lot(objet, bail) -> bool:
    """Ce badge est « chez le locataire » du lot de ce bail en cours, sans qu'un bail l'ait remis ?

    L'import du syndic et la déclaration du locataire (`rattachement_locataire`) le
    posent ainsi. Il était refusé partout — « déjà affecté à un autre bail » —, donc
    ni remis ni repris (#3955). Le badge d'un AUTRE lot reste à son locataire ; celui du lot
    qu'un arrivant attend, au locataire en place (#4132).
    """
    if not objet.chez_locataire or objet.bail_id is not None or objet.lot_id != bail.lot_id:
        return False
    if bail.statut == StatutBail.termine:
        return False
    session = object_session(bail)
    return session is None or not en_attente(session, bail)


def objets_remis(session: Session, bail_id: int) -> list[RemiseObjet]:
    """Les objets que le bailleur a remis au locataire avec CE bail (#3432)."""
    return list(session.exec(select(RemiseObjet).where(RemiseObjet.bail_id == bail_id)).all())


def confies(session: Session, bail_id: int) -> list[tuple[str, object]]:
    """Les badges confiés au locataire par CE bail, avec la clé de leur type."""
    return [
        (t.cle, o)
        for t in TYPES_ACCES.values()
        for o in session.exec(
            select(t.modele).where(
                t.modele.bail_id == bail_id,
                t.modele.chez_locataire == True,  # noqa: E712
            )
        ).all()
    ]


def _tracer(session: Session, cle: str, objet, bail, geste: str, acteur_id) -> None:
    """Le geste, son auteur et son heure (`RemiseAcces`, #3934) — la seule écriture."""
    session.add(
        RemiseAcces(
            type_acces=cle,
            objet_id=objet.id,
            code=objet.code,
            bail_id=bail.id,
            geste=geste,
            acteur_id=acteur_id,
        )
    )


def remettre(session: Session, cle: str, objet, bail, acteur_id: Optional[int]) -> None:
    """Remettre ce badge au locataire du bail — le bailleur, ou le conseil (#3934)."""
    objet.chez_locataire = True
    objet.bail_id = bail.id
    objet.user_id = bail.locataire_id
    _tracer(session, cle, objet, bail, "remis", acteur_id)


def adopter_declares(session: Session, bail) -> None:
    """Le bail adopte les badges que son locataire s'était remis sur ce lot.

    Un locataire dont le propriétaire n'avait pas de compte se déclare lui-même
    (`utils/rattachement_locataire`) : ses badges sont chez lui, sans bail. Quand
    le propriétaire pose ensuite le bail, ces badges deviennent CEUX du bail —
    et sa fin les rendra, comme s'il les avait remis lui-même.
    """
    #  En attente (#4132), il n'a encore rien : il les adoptera au départ du précédent.
    if bail.locataire_id is None or en_attente(session, bail):
        return
    for t in TYPES_ACCES.values():
        for o in session.exec(
            select(t.modele).where(
                t.modele.lot_id == bail.lot_id,
                t.modele.user_id == bail.locataire_id,
                t.modele.chez_locataire == True,  # noqa: E712
                t.modele.bail_id == None,  # noqa: E711
            )
        ).all():
            o.bail_id = bail.id
            session.add(o)


def _bailleur_du_badge(session: Session, objet, bail) -> Optional[int]:
    """À qui revient ce badge : au bailleur du lot qu'il OUVRE, pas à celui qui l'avait remis.

    La télécommande d'un parking se remet par le bail du logement ; le parking vendu, elle
    reviendrait à l'ancien propriétaire (#3968). Sans bailleur connu à ce lot, au bail — sauf si
    le sien n'y est plus : le badge reste alors au lot, sans personne en main (comme
    `resolution_acces.detenteur_actuel`).
    """
    if objet.lot_id in (None, bail.lot_id):
        return bail.bailleur_id
    seul = bailleur_du_lot(session, objet.lot_id)
    if seul or bail.bailleur_id is None:
        return seul
    parti = sorti_par_une_vente(session, bail.bailleur_id, objet.lot_id) or etranger_au_lot(
        session, bail.bailleur_id, objet.lot_id
    )
    return None if parti else bail.bailleur_id


def rendre_au_bailleur(
    session: Session,
    bail,
    choix: Optional[dict[str, list[int]]] = None,
    acteur_id: Optional[int] = None,
) -> list[tuple[str, object]]:
    """Les badges du bail reviennent au bailleur — tous, ou ceux de `choix`.

    `choix` : `{clé du type: identifiants}` ; un type absent n'en rend aucun.
    `acteur_id` : qui les reprend ; vide pour la fin ou la suppression du bail — le
    retour se trace quand même, sinon la remise resterait sans fin (#3934).
    Sans `commit` : l'appelant décide de sa transaction.
    """
    rendus = []
    for t in TYPES_ACCES.values():
        q = select(t.modele).where(t.modele.bail_id == bail.id)
        if choix is not None:
            q = q.where(t.modele.id.in_(choix.get(t.cle) or [-1]))  # type: ignore[attr-defined]
        for o in session.exec(q).all():
            o.chez_locataire = False
            o.bail_id = None
            o.user_id = _bailleur_du_badge(session, o, bail)
            session.add(o)
            _tracer(session, t.cle, o, bail, "rendu", acteur_id)
            rendus.append((t.cle, o))
    return rendus


def historique(session: Session, bail_id: int) -> list[RemiseAcces]:
    """Les remises et retours des badges de ce bail, du plus récent au plus ancien."""
    return list(
        session.exec(
            select(RemiseAcces)
            .where(RemiseAcces.bail_id == bail_id)
            .order_by(RemiseAcces.le.desc(), RemiseAcces.id.desc())  # type: ignore[union-attr]
        ).all()
    )


__all__ = [
    "adopter_declares",
    "baux_en_cours_du_bailleur",
    "confies",
    "historique",
    "hors_bail_du_lot",
    "remettre",
    "rendre_au_bailleur",
]
