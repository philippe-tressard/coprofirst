"""Le locataire d'un bail : un compte, ou des coordonnées saisies — jamais les deux (#3778).

## Pourquoi une seule porte

Le conseil syndical enregistre le locataire qui vient d'emménager, avant qu'il ait un
compte : nom, prénom, courriel, téléphone, date d'arrivée. Quand ce locataire s'inscrit,
**son inscription fait foi** (arbitré le 20/12/2026, choix (a)) : les coordonnées saisies
par un tiers sont EFFACÉES, et c'est le compte qui dit son nom.

Quatre chemins posaient `locataire_id` : le courriel saisi au bail
(`auto_match_service`), le nom du bailleur déclaré à l'inscription
(`rattachement_bailleur`), le choix d'un compte par le bailleur ou le conseil
(`PATCH /bailleur/baux/{id}`, `creer-multi`), et désormais le lot que le locataire
déclare lui-même (`rattachement_locataire`). Chacun aurait effacé — ou oublié
d'effacer — à sa façon. 🔒 `test_locataire_du_bail_source_unique.py` refuse un
`locataire_id` écrit ailleurs qu'ici (le détachement d'un compte supprimé excepté).

## Le nom affiché

`nom_affiche_locataire` : le compte s'il y en a un, sinon le nom saisi. ⚠️ Les baux
rattachés AVANT ce lot gardent encore leurs coordonnées saisies ; leur effacement est
un second temps, une version plus tard (`standards/06` §3) : la version précédente du
code tire le nom de ces champs, et un retour arrière les afficherait vides.
"""

from __future__ import annotations

from typing import Iterable, Optional

from sqlmodel import Session, select

from app.models.core import LocationBail, StatutBail, Utilisateur
from app.utils.noms import nom_affiche
from app.utils.rapprochement_noms import _matches_user, _user_keys
from app.utils.recuperer import precharger

#: Les coordonnées saisies par un tiers, que l'inscription remplace.
COORDONNEES_SAISIES = (
    "locataire_nom",
    "locataire_prenom",
    "locataire_email",
    "locataire_telephone",
)


def rattacher_compte(bail: LocationBail, user_id: Optional[int]) -> None:
    """LA porte : ce compte devient le locataire du bail, et ce qui était saisi s'efface.

    `user_id` vide ne détache rien ici : un bail sans compte garde ce qu'on y a saisi.
    Ne committe pas.
    """
    if user_id is None or bail.locataire_id == user_id:
        return
    bail.locataire_id = user_id
    for champ in COORDONNEES_SAISIES:
        setattr(bail, champ, None)


def detacher_compte(bail: LocationBail) -> None:
    """Le bail n'a plus de compte pour locataire — le bailleur ou le conseil l'a retiré.

    Ce qu'on saisit ensuite redevient le locataire. Ne committe pas.
    """
    bail.locataire_id = None


def noms_affiches(session: Session, baux: Iterable[LocationBail]) -> dict[int, str]:
    """« Prénom NOM » du locataire de chaque bail — le compte d'abord, d'UNE requête (#1838)."""
    baux = list(baux)
    comptes = {
        u.id: u
        for u in precharger(session, Utilisateur, {b.locataire_id for b in baux if b.locataire_id})
    }
    noms = {}
    for bail in baux:
        compte = comptes.get(bail.locataire_id) if bail.locataire_id else None
        if compte is not None:
            noms[bail.id] = nom_affiche(compte.prenom, compte.nom)
        else:
            noms[bail.id] = nom_affiche(bail.locataire_prenom, bail.locataire_nom)
    return noms


def bail_saisi_pour(
    session: Session, user: Utilisateur, lot_ids: list[int]
) -> Optional[LocationBail]:
    """Le bail en cours, sans compte, que le conseil a saisi au nom de ce locataire sur ces lots.

    Le nom saisi doit répondre au sien (`rapprochement_noms`, la règle des imports) ; deux
    baux candidats, et aucun n'est retenu — on ne choisit pas entre deux foyers.
    """
    if not lot_ids:
        return None
    cles = _user_keys(user.nom or "", user.prenom or "")
    candidats = [
        b
        for b in session.exec(
            select(LocationBail).where(
                LocationBail.lot_id.in_(lot_ids),  # type: ignore[union-attr]
                LocationBail.locataire_id.is_(None),  # type: ignore[union-attr]
                LocationBail.statut != StatutBail.termine,
            )
        ).all()
        if b.locataire_nom
        and _matches_user(" ".join(filter(None, (b.locataire_nom, b.locataire_prenom))), cles)
    ]
    return candidats[0] if len(candidats) == 1 else None


def rattacher_au_bail_saisi(
    session: Session, user: Utilisateur, lot_ids: list[int]
) -> Optional[LocationBail]:
    """Le locataire qui déclare ses lots devient le locataire du bail que le conseil a saisi.

    Ses badges, qu'il vient de recevoir hors bail, deviennent ceux du bail : sa fin
    les rendra (`acces_bail.adopter_declares`). Rend le bail, ou `None`. Ne committe pas.
    """
    from app.utils.acces_bail import adopter_declares
    from app.utils.journal_securite import journaliser_securite

    bail = bail_saisi_pour(session, user, lot_ids)
    if bail is None:
        return None
    rattacher_compte(bail, user.id)
    session.add(bail)
    session.flush()
    adopter_declares(session, bail)
    #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
    journaliser_securite(
        "rattachement_bail_saisi", acteur_id=user.id, cible_id=user.id, detail=f"bail {bail.id}"
    )
    return bail


__all__ = [
    "COORDONNEES_SAISIES",
    "bail_saisi_pour",
    "rattacher_au_bail_saisi",
    "noms_affiches",
    "rattacher_compte",
]
