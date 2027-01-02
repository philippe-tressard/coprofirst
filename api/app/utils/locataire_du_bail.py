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

`nom_affiche_locataire` : le compte s'il y en a un, sinon le nom saisi. Aucun bail
rattaché avant la v4.9.0 ne gardait de saisie en production (compté le 20/12/2026).

## La fin du bail

`effacer_contact` : le courriel et le téléphone saisis partent à la fin du bail ; le nom
et le prénom restent, pour l'historique du lot et la passation des badges (arbitré le
21/12/2026, option 2, minimisation). La fin de bail l'appelle (`routers/bailleur/baux.
terminer`) ; la 0383 a rattrapé les baux terminés avant.
"""

from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy.orm import object_session
from sqlmodel import Session, select

from app.models.bailleur import NatureGeste
from app.models.core import LocationBail, StatutBail, Utilisateur
from app.utils.historique_bail import tracer
from app.utils.noms import cle_de_personne, nom_affiche
from app.utils.nom_du_bail import dit_nom_et_prenom, dit_un_autre_prenom, est_son_bail
from app.utils.recuperer import precharger

#: Les coordonnées saisies par un tiers, que l'inscription remplace.
COORDONNEES_SAISIES = (
    "locataire_nom",
    "locataire_prenom",
    "locataire_email",
    "locataire_telephone",
)

#: Ce qui sert à JOINDRE le locataire : rien après son départ (#3778, 21/12/2026).
COORDONNEES_DE_CONTACT = ("locataire_email", "locataire_telephone")


def rattacher_compte(
    bail: LocationBail,
    user_id: Optional[int],
    *,
    inscription: bool = False,
    conseil_id: Optional[int] = None,
) -> None:
    """LA porte : ce compte devient le locataire du bail, et ce qui était saisi s'efface.

    `user_id` vide ne détache rien ici : un bail sans compte garde ce qu'on y a saisi.
    `inscription` : c'est la personne qui, en s'inscrivant, rejoint son bail — l'historique
    le dit (`utils/historique_bail`) ; une correction s'y inscrit, elle, chez qui la fait.
    `conseil_id` : le membre du conseil qui l'y a mise (« Même foyer »), auteur de ce geste.
    Ne committe pas.
    """
    if user_id is None or bail.locataire_id == user_id:
        return
    bail.locataire_id = user_id
    for champ in COORDONNEES_SAISIES:
        setattr(bail, champ, None)
    _badges_suivent(bail)
    session = object_session(bail)
    if session is None or bail.id is None:
        return
    from app.utils.demandes_acces.demandeurs import rejoindre_le_compte

    rejoindre_le_compte(session, bail)
    if inscription:
        tracer(session, bail, NatureGeste.locataire_inscrit, conseil_id or user_id)


def detacher_compte(bail: LocationBail) -> None:
    """Le bail n'a plus de compte pour locataire — le bailleur ou le conseil l'a retiré.

    Ce qu'on saisit ensuite redevient le locataire. Ne committe pas.
    """
    bail.locataire_id = None
    _badges_suivent(bail)


def _badges_suivent(bail: LocationBail) -> None:
    """Les badges que CE bail a confiés sont en main de son locataire, quel qu'il devienne (#3958).

    Un compte corrigé au crayon laissait les badges au nom de l'ancien ; un locataire qui
    s'inscrit après la remise n'en était pas le détenteur. Rien à faire pour un bail qui
    n'est pas encore en base : il n'a rien confié.
    """
    from app.utils.acces_bail import confies

    session = object_session(bail)
    if session is None or bail.id is None:
        return
    for _, objet in confies(session, bail.id):
        objet.user_id = bail.locataire_id
        session.add(objet)


def effacer_contact(bail: LocationBail) -> None:
    """Le bail se termine : on ne joint plus son locataire, on garde son nom. Ne committe pas."""
    for champ in COORDONNEES_DE_CONTACT:
        setattr(bail, champ, None)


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


def champs_du_locataire(session: Session, baux: Iterable[LocationBail]) -> dict[int, dict]:
    """Ce qu'un bail servi dit de son locataire, par bail : son nom et sa clé de PERSONNE.

    `locataire_cle` réunit les baux d'une même personne en un bloc, sur le site comme dans
    les apps — la règle se calcule ici, jamais chez un client. Un compte est une personne
    (`compte:<id>`) ; sans compte, le même nom complet l'est (`nom:…`, `cle_de_personne`,
    la règle des fiches, #3921) : l'arrivant que le conseil saisit sur son appartement, sa
    cave et son parking a trois baux et un seul bloc. Sans nom, le bail reste seul.
    """
    baux = list(baux)
    noms = noms_affiches(session, baux)
    return {
        b.id: {"locataire_nom_affiche": noms[b.id], "locataire_cle": _cle(b, noms[b.id])}
        for b in baux
    }


def meme_locataire(session: Session, un: LocationBail, autre: LocationBail) -> bool:
    """Ces deux baux ont-ils la même personne pour locataire — un compte, ou le même nom complet ?"""
    if un.locataire_id and autre.locataire_id:
        return un.locataire_id == autre.locataire_id
    noms = noms_affiches(session, [un, autre])
    cle = cle_de_personne(noms[un.id])
    #  Deux baux sans nom ne sont pas la même personne : on n'en sait rien (`_cle`).
    return bool(cle) and cle == cle_de_personne(noms[autre.id])


def _cle(bail: LocationBail, nom: str) -> str:
    if bail.locataire_id:
        return f"compte:{bail.locataire_id}"
    return f"nom:{cle_de_personne(nom)}" if nom else f"bail:{bail.id}"


def saisis_au_nom_de(user: Utilisateur, baux: Iterable[LocationBail]) -> list[LocationBail]:
    """Parmi ces baux sans compte, ceux dont le nom saisi répond au sien (`nom_du_bail`)."""
    return [b for b in baux if est_son_bail(b, user)]


def baux_a_son_adresse(session: Session, user: Utilisateur) -> list[LocationBail]:
    """Les baux en cours, sans compte, que l'on a saisis avec le courriel de cette personne."""
    from app.auth.adresse_compte import normaliser_adresse

    if not user.email:
        return []
    return list(
        session.exec(
            select(LocationBail).where(
                LocationBail.locataire_email == normaliser_adresse(user.email),
                LocationBail.locataire_id.is_(None),  # type: ignore[union-attr]
                LocationBail.statut != StatutBail.termine,
            )
        ).all()
    )


def baux_saisis_pour(
    session: Session, user: Utilisateur, lot_ids: list[int], *, elle_repond: bool = False
) -> list[LocationBail]:
    """Les baux en cours, sans compte, que le conseil a saisis au nom de ce locataire sur ces lots.

    Le nom saisi doit répondre au sien (`nom_du_bail`). Un arrivant saisi sur plusieurs lots
    (logement, cave, parking) a un bail par lot, de même identité et de même entrée : c'est UN
    foyer, et tous ses baux sont rendus. Plusieurs identités, ou plusieurs entrées, et seuls la
    désignent ceux qui disent ses nom ET prénom, tous, quelle que soit leur date (#4482) —
    sauf là où vit déjà quelqu'un de son nom : elle y est chez elle, et son lot n'attend pas
    le jour de ce bail (`second_locataire/accord.lots_d_un_parent`).

    Celui d'un parent reste à ce parent (#4496, `_a_un_parent`). Une exception, `elle_repond` : dans
    « Mes lots », c'est elle qui dit louer ces lots, et leur nom de famille commun suffit tant
    qu'elle n'a ni lot ni bail.

    La réponse dépend des autres baux trouvés. À la validation et par « Même foyer », elle se demande
    pour TOUS les lots où elle peut avoir un bail ; dans « Mes lots », pour ceux qu'elle dit louer,
    d'une seule fois.
    """
    if not lot_ids:
        return []
    candidats = saisis_au_nom_de(
        user,
        session.exec(
            select(LocationBail).where(
                LocationBail.lot_id.in_(lot_ids),  # type: ignore[union-attr]
                LocationBail.locataire_id.is_(None),  # type: ignore[union-attr]
                LocationBail.statut != StatutBail.termine,
            )
        ).all(),
    )
    #  Une entrée que personne ne connaît (#3956) ne fait pas un second foyer.
    entrees = {b.date_entree for b in candidats} - {None}
    un_seul = len({_identite(b) for b in candidats}) == 1 and len(entrees) <= 1
    if not un_seul:
        from app.utils.second_locataire.accord import lots_d_un_parent

        candidats = [b for b in candidats if dit_nom_et_prenom(b, user)]
        parent = lots_d_un_parent(session, user, {b.lot_id for b in candidats})
        candidats = [b for b in candidats if b.lot_id not in parent]
    from app.utils.rattachement_bailleur import deja_rattache

    if not elle_repond or deja_rattache(user, session):
        candidats = [b for b in candidats if not _a_un_parent(session, user, b)]
    return sorted(candidats, key=lambda b: b.id)


def _a_un_parent(session: Session, user: Utilisateur, bail: LocationBail) -> bool:
    """Ce bail à leur nom de famille est-il à un parent, ou peut-être ? Il dit un autre prénom que le
    sien ; ou il n'en dit pas, et on y a noté un autre courriel que le sien, ou un parent loue ce
    lot, ou y est attendu."""
    if bail.locataire_prenom or dit_nom_et_prenom(bail, user):
        return dit_un_autre_prenom(bail, user)
    from app.auth.adresse_compte import normaliser_adresse
    from app.utils.second_locataire.accord import un_parent_y_est

    note = normaliser_adresse(bail.locataire_email)
    if note and note != normaliser_adresse(user.email):
        return True
    return un_parent_y_est(session, user, bail)


def _identite(bail: LocationBail) -> tuple:
    """L'identité saisie d'un arrivant ; avec son entrée, elle fait un même foyer."""
    return (
        *((v or "").strip().casefold() for v in (bail.locataire_nom, bail.locataire_prenom)),
        (bail.locataire_email or "").strip().casefold(),
    )


def rattacher_aux_baux_saisis(
    session: Session,
    user: Utilisateur,
    baux: list[LocationBail],
    *,
    conseil_id: Optional[int] = None,
) -> None:
    """Le locataire qui entre dans ses lots devient celui des baux que le conseil y a saisis pour
    lui (`baux_saisis_pour`).

    Ses badges, qu'il vient de recevoir hors bail, deviennent ceux du bail de leur lot : sa
    fin les rendra (`acces_bail.adopter_declares`). Ne committe pas.
    """
    from app.utils.acces_bail import adopter_declares
    from app.utils.journal_securite import journaliser_securite

    for bail in baux:
        rattacher_compte(bail, user.id, inscription=True, conseil_id=conseil_id)
        session.add(bail)
    if not baux:
        return
    session.flush()
    for bail in baux:
        adopter_declares(session, bail)
    #  Des IDENTIFIANTS, jamais un nom (`test_journal_securite.py`).
    journaliser_securite(
        "rattachement_bail_saisi",
        acteur_id=conseil_id or user.id,
        cible_id=user.id,
        detail="baux " + ", ".join(str(b.id) for b in baux),
    )


__all__ = [
    "COORDONNEES_DE_CONTACT",
    "COORDONNEES_SAISIES",
    "baux_a_son_adresse",
    "baux_saisis_pour",
    "champs_du_locataire",
    "effacer_contact",
    "meme_locataire",
    "rattacher_aux_baux_saisis",
    "saisis_au_nom_de",
    "noms_affiches",
    "rattacher_compte",
]
