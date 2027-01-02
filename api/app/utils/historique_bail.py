"""L'historique d'un bail : qui a fait quoi, et quand (#3974).

## La demande (23/12/2026)

« Il doit y avoir un historique des actions en cas de litige. » Seuls les badges remis ou
repris gardaient leur auteur (`remise_acces`, #3934) : une date d'entrée corrigée, une clé
dite perdue, un bail supprimé ne laissaient rien.

## Ce qui s'écrit

`tracer`, la seule écriture : le geste, son auteur, l'heure, et les champs touchés
(`differences`). **Aucune donnée de la personne** : ni son nom, ni son courriel, ni son
téléphone, ni une note — un `commentaire` excepté, écrit pour être lu des deux parties
(décidé le 25/12/2026, #4055). `effacer_contact` et la suppression d'un compte les effacent ; un
historique gardé trois ans les ferait survivre. Une valeur n'est gardée que pour
`VALEURS_GARDEES` : des dates, le libellé d'un objet, sa quantité, sa référence.

## Ce qui se lit

Décidé par Philippe le 23/12/2026 — les droits vivent dans `auth/appartenance` :

- **le bailleur** : ses baux, supprimés compris ;
- **le conseil** : tous ;
- **le locataire** inscrit : son bail à lui (`part_du_locataire`), sans les notes.

Trois ans après la fin du bail, tout s'efface (`utils/purge_historique_bail`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Iterable, Optional

from sqlmodel import Session, select

from app.models.acces import RemiseAcces
from app.models.bailleur import GesteBail, LocationBail, MotifRetour, NatureGeste, RemiseObjet
from app.utils import horloge
from app.utils.valeurs import valeur

#: Les champs d'un bail que sa correction peut toucher, dans l'ordre où on les lit.
CHAMPS_DU_BAIL = ("date_entree", "date_sortie_prevue", "notes")

#: Ce qui DÉSIGNE le locataire : le changer, c'est peut-être changer de personne.
IDENTITE = ("locataire_id", "locataire_nom", "locataire_prenom")
COORDONNEES = ("locataire_email", "locataire_telephone")

CHAMPS_D_UN_OBJET = ("type", "libelle", "quantite", "reference", "remis_le", "notes")

#: Les seuls champs dont la VALEUR entre dans l'historique ; des autres, on dit seulement
#: qu'ils ont changé.
VALEURS_GARDEES = {
    "date_entree",
    "date_sortie_prevue",
    "date_sortie_reelle",
    "type",
    "libelle",
    "quantite",
    "reference",
    "remis_le",
    "rendu_le",
}

#: Ce que le locataire ne lit pas : les notes sont celles du bailleur.
RESERVES_AU_BAILLEUR = {"notes"}


# ── Écrire ───────────────────────────────────────────────────────────────────


def _texte(brut: Any) -> Optional[str]:
    if brut is None or brut == "":
        return None
    return brut.isoformat() if isinstance(brut, date) else str(valeur(brut))


def etat(objet: LocationBail | RemiseObjet) -> dict[str, Any]:
    """Les champs suivis de ce bail, ou de cet objet, avant une correction."""
    champs = (
        CHAMPS_D_UN_OBJET
        if isinstance(objet, RemiseObjet)
        else (*CHAMPS_DU_BAIL, *IDENTITE, *COORDONNEES)
    )
    return {c: getattr(objet, c) for c in champs}


def differences(avant: dict[str, Any], apres: dict[str, Any]) -> list[dict]:
    """Ce qui a changé entre deux `etat` : le champ, et sa valeur si elle se garde.

    Le nom, le prénom et le compte se disent d'un mot, « locataire » ; le courriel et le
    téléphone, « coordonnées » — jamais ce qu'ils contiennent.
    """
    touches = [c for c in avant if _texte(avant[c]) != _texte(apres[c])]
    dits: list[dict] = []
    for champ in touches:
        nom = "locataire" if champ in IDENTITE else "coordonnees" if champ in COORDONNEES else champ
        if any(d["champ"] == nom for d in dits):
            continue
        dits.append(changement(nom, avant[champ], apres[champ]))
    return dits


def changement(champ: str, avant: Any, apres: Any) -> dict:
    if champ not in VALEURS_GARDEES:
        return {"champ": champ}
    return {"champ": champ, "avant": _texte(avant), "apres": _texte(apres)}


@dataclass(frozen=True)
class SansBail:
    """Un lot loué sans bail, vu du traceur : le lot, son bailleur, son locataire (#4055)."""

    lot_id: int
    bailleur_id: Optional[int]
    locataire_id: int
    id: None = None


@dataclass(frozen=True)
class Parole:
    """Ce que l'auteur d'un geste en dit : un motif, un commentaire (#4055)."""

    motif: Optional[MotifRetour] = None
    commentaire: Optional[str] = None


def tracer(
    session: Session,
    bail: LocationBail | SansBail,
    geste: NatureGeste,
    acteur_id: Optional[int],
    changements: Iterable[dict] = (),
    objet: Optional[str] = None,
    parole: Parole = Parole(),
    le: Optional[datetime] = None,
) -> None:
    """Le geste, son auteur et son heure — la seule écriture. Ne committe pas.

    `acteur_id` vide : personne ne l'a fait à la main (le copropriétaire qui s'inscrit
    reprend son bail, un compte supprimé emporte le sien). Le bail doit être en base.
    `le` : l'instant du geste entier quand il écrit ailleurs aussi (`utils/vente_geste`).
    """
    dits = list(changements)
    session.add(
        GesteBail(
            bail_id=bail.id,
            lot_id=bail.lot_id,
            geste=geste.value,
            objet=objet,
            changements=json.dumps(dits, ensure_ascii=False) if dits else None,
            motif=parole.motif.value if parole.motif else None,
            commentaire=parole.commentaire or None,
            acteur_id=acteur_id,
            bailleur_id=bail.bailleur_id,
            locataire_id=bail.locataire_id,
            le=le or horloge.maintenant(),
        )
    )


def tracer_creation(session: Session, bail: LocationBail, acteur_id: Optional[int]) -> None:
    """Le bail vient d'être posé, avec sa date d'entrée. Il doit être en base (`flush`)."""
    entree = [changement("date_entree", None, bail.date_entree)] if bail.date_entree else []
    tracer(session, bail, NatureGeste.cree, acteur_id, entree)


def tracer_correction(
    session: Session, bail: LocationBail, avant: dict[str, Any], acteur_id: Optional[int]
) -> None:
    """Le bail a été corrigé depuis `avant` (`etat`) — rien si rien n'a changé."""
    dits = differences(avant, etat(bail))
    if dits:
        tracer(session, bail, NatureGeste.corrige, acteur_id, dits)


# ── Lire ─────────────────────────────────────────────────────────────────────


@dataclass
class Ligne:
    """Un geste à montrer, qu'il vienne du bail ou de ses badges."""

    geste: str
    le: datetime
    acteur_id: Optional[int]
    objet: Optional[str] = None
    changements: list[dict] = field(default_factory=list)
    #: « vigik » ou « telecommande » pour un badge ; vide sinon.
    type_acces: Optional[str] = None
    motif: Optional[str] = None
    commentaire: Optional[str] = None
    #: Le lot était loué sans bail : sa phrase n'en annonce pas un (`historique_bail_phrases`).
    sans_bail: bool = False


def gestes(session: Session, bail_ids: Iterable[int]) -> dict[int, list[GesteBail]]:
    """Les gestes de ces baux, par bail, du plus récent au plus ancien — une requête."""
    ids = set(bail_ids)
    par_bail: dict[int, list[GesteBail]] = {i: [] for i in ids}
    for g in session.exec(
        select(GesteBail)
        .where(GesteBail.bail_id.in_(ids))  # type: ignore[attr-defined]
        .order_by(GesteBail.le.desc(), GesteBail.id.desc())  # type: ignore[union-attr,attr-defined]
    ).all():
        par_bail[g.bail_id].append(g)
    return par_bail


def dernier_changement(gestes_du_bail: list[GesteBail], champ: str) -> Optional[dict]:
    """La dernière fois que ce champ a changé, dans des gestes rendus par `gestes`."""
    for g in gestes_du_bail:
        for c in json.loads(g.changements or "[]"):
            if c["champ"] == champ:
                return c
    return None


def remises(session: Session, bail_ids: Iterable[int]) -> dict[int, list[RemiseAcces]]:
    """Les badges remis et repris de ces baux, par bail — une requête."""
    ids = set(bail_ids)
    par_bail: dict[int, list[RemiseAcces]] = {i: [] for i in ids}
    for r in session.exec(
        select(RemiseAcces)
        .where(RemiseAcces.bail_id.in_(ids))  # type: ignore[union-attr]
        .order_by(RemiseAcces.le.desc(), RemiseAcces.id.desc())  # type: ignore[union-attr,attr-defined]
    ).all():
        par_bail[r.bail_id].append(r)
    return par_bail


def lignes(gestes_du_bail: list[GesteBail], badges: list[RemiseAcces]) -> list[Ligne]:
    """Les deux tables en une liste, du plus récent au plus ancien."""
    toutes = [
        Ligne(
            g.geste,
            g.le,
            g.acteur_id,
            g.objet,
            json.loads(g.changements or "[]"),
            motif=g.motif,
            commentaire=g.commentaire,
            sans_bail=g.bail_id is None,
        )
        for g in gestes_du_bail
    ] + [
        Ligne(f"badge_{r.geste}", r.le, r.acteur_id, r.code, type_acces=r.type_acces)
        for r in badges
    ]
    return sorted(toutes, key=lambda ligne: ligne.le, reverse=True)


def _change_de_locataire(g: GesteBail) -> bool:
    return g.geste == NatureGeste.corrige and any(
        c["champ"] == "locataire" for c in json.loads(g.changements or "[]")
    )


def part_du_locataire(
    gestes_du_bail: list[GesteBail], badges: list[RemiseAcces], user_id: int
) -> list[Ligne]:
    """Ce que le locataire du bail lit de l'historique : son temps à lui, sans les notes.

    Les gestes d'avant son inscription sont les siens (la remise des clés). Mais un même
    bail peut changer de personne au crayon : on s'arrête à ce changement, badges compris.
    """
    miens: list[GesteBail] = []
    coupe = False
    for g in gestes_du_bail:
        if g.locataire_id not in (None, user_id):
            coupe = True
            break
        miens.append(g)
        if _change_de_locataire(g):
            coupe = True
            break
    if coupe:
        badges = [r for r in badges if miens and r.le >= miens[-1].le]
    lues = []
    for ligne in lignes(miens, badges):
        visibles = [c for c in ligne.changements if c["champ"] not in RESERVES_AU_BAILLEUR]
        #  Une correction qui n'a touché que les notes ne se montre pas.
        if visibles or not ligne.changements:
            ligne.changements = visibles
            lues.append(ligne)
    return lues


def debut_du_bailleur(
    gestes_du_bail: list[GesteBail], user_id: int, ventes: list[datetime]
) -> Optional[datetime]:
    """Depuis quand le bailleur du bail en lit l'historique ; `None` : depuis toujours (#4129).

    Le lot vendu, le même bail continue avec l'acheteur : il ne lit rien de ce qui précède SA
    vente. `ventes` : l'instant où chacune du lot a été enregistrée. La sienne est la dernière
    d'avant son premier geste au bail — chacun nomme le bailleur du moment, et le dit encore
    quand la vente a perdu ses noms. Un copropriétaire resté à la vente d'une part était déjà
    là : il garde tout. Sans aucun geste à son nom, seul ce qui suit la dernière vente.
    """
    premier: Optional[datetime] = None
    annulees = 0
    for g in gestes_du_bail:  # du plus récent au plus ancien
        if g.geste == NatureGeste.vente_annulee.value:
            annulees += 1
        elif g.geste == NatureGeste.vendu.value and annulees:
            annulees -= 1  # cette vente n'a pas eu lieu
            continue
        elif g.geste == NatureGeste.vendu.value:
            #  Le bail changeait de bailleur : ce qui précède est à un autre, même si l'acheteur
            #  n'avait pas de compte (bailleur vide) et que ce lecteur l'avait vendu avant lui.
            premier = g.le if g.bailleur_id == user_id else premier
            break
        if g.bailleur_id == user_id:
            premier = g.le
        elif g.bailleur_id is not None:
            break
    return max((v for v in ventes if premier is None or v <= premier), default=None)


def part_du_bailleur(
    gestes_du_bail: list[GesteBail],
    badges: list[RemiseAcces],
    user_id: int,
    ventes: list[datetime],
) -> list[Ligne]:
    """Ce que le bailleur du bail lit de l'historique : son temps à lui (`debut_du_bailleur`)."""
    depuis = debut_du_bailleur(gestes_du_bail, user_id, ventes)
    if depuis:
        gestes_du_bail = [g for g in gestes_du_bail if g.le >= depuis]
        badges = [r for r in badges if r.le >= depuis]
    return lignes(gestes_du_bail, badges)


def baux_supprimes(
    session: Session,
    *,
    bailleur_id: Optional[int] = None,
    locataire_id: Optional[int] = None,
) -> list[GesteBail]:
    """Le geste « supprimé » des baux qui n'existent plus, le plus récent d'abord.

    Sans filtre, tous (le conseil) ; sinon ceux qui étaient à ce bailleur, ou à ce
    locataire, le jour de la suppression.
    """
    q = select(GesteBail).where(GesteBail.geste == NatureGeste.supprime.value)
    if bailleur_id is not None:
        q = q.where(GesteBail.bailleur_id == bailleur_id)
    if locataire_id is not None:
        q = q.where(GesteBail.locataire_id == locataire_id)
    return list(session.exec(q.order_by(GesteBail.le.desc())).all())  # type: ignore[attr-defined]


__all__ = [
    "Ligne",
    "Parole",
    "SansBail",
    "baux_supprimes",
    "changement",
    "debut_du_bailleur",
    "dernier_changement",
    "differences",
    "etat",
    "gestes",
    "lignes",
    "part_du_bailleur",
    "part_du_locataire",
    "remises",
    "tracer",
    "tracer_correction",
    "tracer_creation",
]
