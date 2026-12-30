"""Le constat des badges : ce qu'un badge ouvre, confronté à ce que ses lots justifient (#2217).

Des écarts, jamais bloquants — un badge se règle à la main, par le conseil.

## Ce que le badge ouvre (règles du 18/12/2026, #3682)

- **manque** : la porte de SON lot (le bâtiment du logement, la circulation de la place
  ou de la cave sur laquelle il est posé) s'exige de CHAQUE badge. Les portes des AUTRES
  lots du ménage — une place, une cave, un second logement, souvent dans un autre
  bâtiment — s'exigent du ménage : un seul de ses badges suffit. Cinq badges d'un lot ne
  sortent plus cinq fois parce qu'aucun n'ouvre la cage de la place du voisin d'en face ;
- **excès** : un bâtiment qu'aucun de ses lots ne justifie. « Tous les bâtiments » (ou la
  copropriété entière) n'est plus une exception : *« sauf s'il a un profil de conseil
  syndical »*. Le profil se lit au LOT — tous les badges du lot d'un conseiller,
  *« on n'entre pas dans cette finesse »* —, et en direct : un ancien conseiller qui
  ouvre encore tout ressort en excès ;
- **sans portillon** : un Vigik actif qui ouvre un bâtiment reçoit d'office les accès fixes
  des badges, réglés par copropriété dans Admin › Copropriété › Périmètres (à 5Hostachy, les
  portillons ; `acces_choix.completer_acces`) ; celui qui ne les a pas est une dérive.

## Les exceptions du conseil (18/12/2026)

Deux, qui se cumulent : le **profil** du porteur (un lot du conseil syndical peut ouvrir
plus — l'« excès » ne se dit pas), et la **décision** posée sur l'objet
(`exception_cs`) : ce que l'objet ouvre n'est plus jugé, il est rangé parmi les
exceptions, que le conseil voit. Elle ne couvre que l'OUVERTURE : un badge d'un lot vendu
ressort toujours. Le commentaire du conseil n'apparaît jamais ici.

## Les badges de prestataires (18/12/2026)

Le badge du ménage ou de l'ascensoriste n'a pas de lot (`acces_prestataire`) : il ne se
juge pas sur des lots — ni « manque » ni « excès », que le conseil a choisis —, il est
compté. Les accès fixes s'y exigent comme ailleurs (« sans portillon »), et un badge
actif dont le prestataire est archivé ressort, comme celui d'un lot vendu.

Les télécommandes ont leur constat, bâti sur les mêmes aides :
`acces_constats_telecommandes`.

## Ce que le badge est devenu

- **lot sans copropriétaire inscrit** : un lot vendu dont le badge n'a pas été repris, OU un
  lot dont le propriétaire n'a pas encore de compte (seul son locataire est inscrit) — le
  constat ne sait pas lequel, la phrase dit les deux (« n'a plus » accusait à tort une vente) ;
- **locataire parti** : un badge remis au locataire, alors que le lot n'a plus ce locataire
  (ni lien actif ni bail en cours) ;
- **lot très doté** : plus de `SEUIL_BADGES_PAR_LOT` badges actifs sur un lot — à vérifier,
  pas une faute.

Un même code de badge deux fois ne se constate pas : la base le refuse (`code` unique).

Un badge **en stock** (`demandes_acces.stock.est_en_stock`) n'est à personne : il n'est pas
lu ici (`hors_stock`, #4370).

Ce qui ne se juge pas le dit (`standards/04` §1) : un badge dont le porteur n'a aucun lot,
ou dont les lots n'ont ni bâtiment ni circulation (l'état descriptif n'est pas encore
appliqué), rend INCONNU — jamais « rien à signaler ». Un badge sans accès enregistré
(« on ne sait pas », #953) n'est pas un écart : il est compté.

Un lot cité plusieurs fois se dit une fois, avec son nombre de badges. Les phrases sont au
catalogue (`messages_api`, section `patrimoine`), servies dans la langue de la requête.
🔴 Aucune donnée personnelle : des numéros de lots et des codes de badges.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import NamedTuple

from sqlmodel import Session, select

from app.models.acces import StatutAcces, Vigik
from app.models.copropriete import Lot
from app.models.core import RoleUtilisateur, Utilisateur
from app.utils.acces_choix import codes_batiments, codes_fixes
from app.utils.acces_prestataire import archives_parmi
from app.utils.acces_portes import lots_du_badge, portes_de_lot
from app.utils.constats import AVERTISSEMENT, INCONNU, INFORMATION, Constat, constat
from app.utils.demandes_acces.stock import est_en_stock
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler, formuler_selon_nombre
from app.utils.perimetres import code_par_defaut, perimetre_label
from app.utils.porteurs_acces import copros_par_lot, locataires_par_lot, porteurs_par_acces
from app.utils.types_acces import VIGIK

#: Au-delà, un lot « très doté » se signale — une information, pas une faute.
SEUIL_BADGES_PAR_LOT = 4

#: Les écarts, dans l'ordre où l'écran les montre, avec leur gravité et leur phrase.
_ECARTS: dict[str, tuple[str, str]] = {
    "badge_manque": (
        AVERTISSEMENT,
        "Badge qui n'ouvre pas une circulation de ses lots : la porte de son propre lot, "
        "ou celle d'un autre lot du ménage (place, cave, second logement) qu'aucun de ses "
        "badges n'ouvre.",
    ),
    "badge_exces": (
        AVERTISSEMENT,
        "Badge qui ouvre un bâtiment qu'aucun de ses lots ne justifie (tous les bâtiments "
        "compris, sauf pour un lot du conseil syndical).",
    ),
    "badge_sans_portillon": (
        AVERTISSEMENT,
        "Badge actif qui ouvre un bâtiment mais pas tous les accès fixes des badges "
        "(réglés dans Admin › Copropriété › Périmètres).",
    ),
    "badge_lot_sans_proprietaire": (
        AVERTISSEMENT,
        "Badge actif sur un lot qui n'a aucun copropriétaire inscrit : lot vendu (badge à "
        "reprendre) ou propriétaire pas encore inscrit ?",
    ),
    "badge_prestataire_archive": (
        AVERTISSEMENT,
        "Badge actif d'un prestataire archivé au carnet d'entretien : badge à reprendre ?",
    ),
    "badge_locataire_parti": (
        AVERTISSEMENT,
        "Badge remis au locataire, alors que le lot n'a plus ce locataire (ni lien actif "
        "ni bail en cours) : badge à reprendre ?",
    ),
    "badge_non_juge": (
        INCONNU,
        "Badge qu'on ne peut pas juger : aucun lot actif, ou des lots sans "
        "bâtiment ni circulation (état descriptif non appliqué).",
    ),
    "badge_exception": (
        INFORMATION,
        "Badge en exception décidée par le conseil syndical : ce qu'il ouvre n'est pas jugé.",
    ),
}


def cle_de_lot(repere: str) -> tuple:
    """Les numéros dans l'ordre des nombres : 15 avant 109, et 109 avant 110."""
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", repere))


def _regrouper(reperes: Iterable[str], gabarit_nombre: str, langue: str) -> list[str]:
    """Un lot une fois, avec son nombre d'objets : « 110 (5 badges) », jamais « 110, 110… »."""
    comptes = Counter(reperes)
    return [
        r if n == 1 else formuler(gabarit_nombre, langue, "patrimoine", lot=r, n=str(n))
        for r, n in sorted(comptes.items(), key=lambda rn: cle_de_lot(rn[0]))
    ]


class Repere(NamedTuple):
    """Ce que le conseil retrouve dans le parc : le numéro du lot, sinon le code de l'objet."""

    texte: str
    est_un_lot: bool


def hors_stock(objets: Iterable) -> list:
    """Les objets que quelqu'un détient : un badge en réserve n'a ni lot ni accès, et c'est
    normal (#4370) — il ne se juge pas, et ne se compte pas parmi ceux à compléter."""
    return [o for o in objets if not est_en_stock(o)]


def du_conseil(session: Session, porteurs: dict[int, set[int]]) -> set[int]:
    """Parmi tous ces porteurs, ceux qui ont le profil du conseil syndical — lu en direct."""
    ids = set().union(*porteurs.values()) if porteurs else set()
    return {
        u.id
        for u in (session.get(Utilisateur, i) for i in ids)
        if u and u.has_role(RoleUtilisateur.conseil_syndical)
    }


def repere(session: Session, objet, gabarit_code: str, langue: str) -> Repere:
    """Le lot de l'objet, sinon son code — ce que le conseil retrouve dans le parc."""
    lot = session.get(Lot, objet.lot_id) if objet.lot_id else None
    if lot:
        return Repere(lot.numero, True)
    return Repere(formuler(gabarit_code, langue, "patrimoine", code=objet.code), False)


def rediger(
    ecarts: dict[str, tuple[str, str]], reperes: dict, gabarit_nombre: str, langue: str
) -> list[Constat]:
    """Les écarts relevés, dans l'ordre de la table : les lots regroupés et comptés, puis les
    objets sans lot, cités par leur code (#3702)."""
    return [
        constat(
            code,
            gravite,
            formuler(phrase, langue, "patrimoine"),
            _regrouper([r.texte for r in reperes[code] if r.est_un_lot], gabarit_nombre, langue),
            sorted({r.texte for r in reperes[code] if not r.est_un_lot}, key=cle_de_lot),
        )
        for code, (gravite, phrase) in ecarts.items()
        if reperes.get(code)
    ]


class _Lecture:
    """Ce que le constat lit UNE fois pour tout le parc des Vigik actifs."""

    def __init__(self, session: Session):
        self.session = session
        self.batiments = set(codes_batiments())
        self.racine = code_par_defaut()
        self.fixes = set(codes_fixes(session, VIGIK))
        self.badges = hors_stock(
            session.exec(select(Vigik).where(Vigik.statut == StatutAcces.actif)).all()
        )
        self.porteurs = porteurs_par_acces(session, self.badges)
        self.copros = copros_par_lot(session)
        self.locataires = locataires_par_lot(session)
        self.par_lot: dict[int, list[Vigik]] = defaultdict(list)
        for badge in self.badges:
            if badge.lot_id:
                self.par_lot[badge.lot_id].append(badge)
        self.ouvertes = {
            b.id: self._developper(b.perimetre_cible)
            for b in self.badges
            if b.perimetre_cible is not None
        }
        self.du_conseil = du_conseil(session, self.porteurs)
        self.prestataire_archive = archives_parmi(session, self.badges)

    def _developper(self, perimetre: str) -> set[str]:
        """Les codes ouverts, la racine développée en tous les bâtiments."""
        codes = set(json.loads(perimetre) or [])
        if self.racine in codes:
            codes |= self.batiments
        return codes

    def repere(self, badge: Vigik, langue: str) -> Repere:
        """Le lot du badge, sinon son code."""
        return repere(self.session, badge, "badge {code}", langue)


def _detention(lu: _Lecture, badge: Vigik) -> list[str]:
    """Ce que le badge est devenu : lot sans copropriétaire, locataire parti, prestataire
    archivé."""
    if badge.id in lu.prestataire_archive:
        return ["badge_prestataire_archive"]
    if not badge.lot_id:
        return []
    ecarts = []
    if not lu.copros.get(badge.lot_id):
        ecarts.append("badge_lot_sans_proprietaire")
    if badge.chez_locataire:
        locataires = lu.locataires.get(badge.lot_id, set())
        if (badge.user_id not in locataires) if badge.user_id else not locataires:
            ecarts.append("badge_locataire_parti")
    return ecarts


class Manque(NamedTuple):
    """Ce qu'un badge n'ouvre pas (`badge_manque`), porte par porte.

    `propres` : les portes de SON lot qu'il n'ouvre pas ; `menage` : chaque porte d'un autre
    lot du ménage qu'aucun de ses badges n'ouvre, avec les numéros des lots qui la demandent.
    """

    propres: tuple[str, ...]
    menage: dict[str, list[str]]


def _manque(lu: _Lecture, badge: Vigik, lots: list[Lot]) -> Manque:
    """La règle du manque (#3682) : la porte de son lot s'exige de CHAQUE badge, celles des
    autres lots du ménage d'un seul ; un badge qui ouvre tous les bâtiments ne manque rien."""
    ouvertes = lu.ouvertes[badge.id]
    if lu.batiments and lu.batiments <= ouvertes:
        return Manque((), {})
    propres = {
        p.code for lot in lots if lot.id == badge.lot_id for p in portes_de_lot(lu.session, lot)
    }
    menage = set(ouvertes).union(
        *(lu.ouvertes.get(b.id, ()) for lot in lots for b in lu.par_lot.get(lot.id, ()))
    )
    autres: dict[str, list[str]] = defaultdict(list)
    for lot in lots:
        for porte in portes_de_lot(lu.session, lot):
            if porte.code not in propres | menage and lot.numero not in autres[porte.code]:
                autres[porte.code].append(lot.numero)
    return Manque(
        tuple(sorted(propres - ouvertes)),
        {code: sorted(numeros, key=cle_de_lot) for code, numeros in sorted(autres.items())},
    )


def _ouverture(lu: _Lecture, badge: Vigik) -> list[str]:
    """Ce que le badge ouvre, confronté à ses lots — `badge_non_juge` s'il ne se juge pas."""
    lots = lots_du_badge(lu.session, badge)
    toutes = {p.code for lot in lots for p in portes_de_lot(lu.session, lot)}
    if not toutes:
        return ["badge_non_juge"]
    ouvertes = lu.ouvertes[badge.id]
    ecarts = []
    manque = _manque(lu, badge, lots)
    if manque.propres or manque.menage:
        ecarts.append("badge_manque")
    if (ouvertes & lu.batiments) - toutes and not (lu.porteurs[badge.id] & lu.du_conseil):
        ecarts.append("badge_exces")
    return ecarts + _sans_portillon(lu, ouvertes)


def _sans_portillon(lu: _Lecture, ouvertes: set[str]) -> list[str]:
    """Un bâtiment ouvert sans tous les accès fixes — la règle, badge de lot ou de prestataire."""
    if lu.fixes and ouvertes & lu.batiments and lu.fixes - ouvertes:
        return ["badge_sans_portillon"]
    return []


def _ecarts_du_badge(lu: _Lecture, badge: Vigik) -> list[str]:
    """Les écarts d'UN badge actif — la règle, lue par le constat du parc et par la fiche
    du conseil (`ecarts_dits_par_badge`, #3780). Sans accès enregistré, seule la détention se juge."""
    ecarts = _detention(lu, badge)
    if badge.perimetre_cible is None:
        return ecarts
    if badge.exception_cs:
        return [*ecarts, "badge_exception"]  # décidée par le conseil : rangée, pas jugée
    if badge.prestataire_id:  # sans lot : jugé sur ses seuls accès fixes
        return ecarts + _sans_portillon(lu, lu.ouvertes[badge.id])
    return ecarts + _ouverture(lu, badge)


def _manque_dit(lu: _Lecture, badge: Vigik, langue: str) -> list[Constat]:
    """`badge_manque`, porte par porte et nommée : la fiche dit QUELLE porte manque et pour
    quel lot (21/12/2026) ; le parc, qui regroupe des lots, garde la phrase générale."""
    manque = _manque(lu, badge, lots_du_badge(lu.session, badge))
    gravite = _ECARTS["badge_manque"][0]
    dits = [
        constat(
            "badge_manque",
            gravite,
            formuler(
                "Badge qui n'ouvre pas la porte de son propre lot : {porte}.",
                langue,
                "patrimoine",
                porte=perimetre_label([code], langue),
            ),
        )
        for code in manque.propres
    ]
    dits += [
        constat(
            "badge_manque",
            gravite,
            formuler_selon_nombre(
                "Aucun badge du ménage n'ouvre {porte}, la porte du lot {lots}.",
                "Aucun badge du ménage n'ouvre {porte}, la porte des lots {lots}.",
                len(numeros),
                langue,
                "patrimoine",
                porte=perimetre_label([code], langue),
                lots=", ".join(numeros),
            ),
        )
        for code, numeros in manque.menage.items()
    ]
    return dits


def ecarts_dits_par_badge(session: Session, langue: str) -> dict[int, list[Constat]]:
    """`{id du badge actif: ses écarts, dits}` — ce que le constat du parc regroupe par lot,
    rendu par objet pour la fiche du conseil (#3780), le manque nommé porte par porte. Un
    badge sans écart n'y figure pas ; `lots` et `objets` restent à l'appelant."""
    lu = _Lecture(session)
    dits: dict[int, list[Constat]] = {}
    for badge in lu.badges:
        ecarts = [
            dit
            for code in _ecarts_du_badge(lu, badge)
            for dit in (
                _manque_dit(lu, badge, langue)
                if code == "badge_manque"
                else [constat(code, *ecart_de_badge(code, langue))]
            )
        ]
        if ecarts:
            dits[badge.id] = ecarts
    return dits


def phrase_de_l_ecart(
    ecarts: dict[str, tuple[str, str]], code: str, langue: str
) -> tuple[str, str]:
    """`(gravité, phrase)` d'un écart, dans la langue — la phrase que le parc écrit."""
    gravite, phrase = ecarts[code]
    return gravite, formuler(phrase, langue, "patrimoine")


def ecart_de_badge(code: str, langue: str = LANGUE_PAR_DEFAUT) -> tuple[str, str]:
    """`(gravité, phrase)` d'un écart de badge."""
    return phrase_de_l_ecart(_ECARTS, code, langue)


def constater_badges(session: Session, langue: str = LANGUE_PAR_DEFAUT) -> list[Constat]:
    """Les écarts des badges Vigik actifs — avertissements et inconnus, jamais bloquants."""
    lu = _Lecture(session)
    reperes: dict[str, list[Repere]] = defaultdict(list)
    sans_acces = prestataires = 0
    for badge in lu.badges:
        if badge.perimetre_cible is None:
            sans_acces += 1
        elif badge.prestataire_id and not badge.exception_cs:
            prestataires += 1  # sans lot : compté, jugé sur ses seuls accès fixes
        for code in _ecarts_du_badge(lu, badge):
            reperes[code].append(lu.repere(badge, langue))

    trouves = rediger(_ECARTS, reperes, "{lot} ({n} badges)", langue)
    tres_dotes = [
        lu.repere(badges[0], langue).texte  # un lot : `par_lot` ne range que les badges à lot
        for badges in lu.par_lot.values()
        if len(badges) > SEUIL_BADGES_PAR_LOT
    ]
    if tres_dotes:
        trouves.append(
            constat(
                "badge_nombreux",
                INFORMATION,
                formuler(
                    "Lot qui a plus de {seuil} badges actifs : à vérifier dans le parc.",
                    langue,
                    "patrimoine",
                    seuil=str(SEUIL_BADGES_PAR_LOT),
                ),
                sorted(tres_dotes, key=cle_de_lot),
            )
        )
    if prestataires:
        trouves.append(
            constat(
                "badge_prestataire",
                INFORMATION,
                formuler_selon_nombre(
                    "{n} badge actif de prestataire : sans lot, ce qu'il ouvre n'est jugé que "
                    "sur les accès fixes.",
                    "{n} badges actifs de prestataires : sans lot, ce qu'ils ouvrent n'est jugé "
                    "que sur les accès fixes.",
                    prestataires,
                    langue,
                    "patrimoine",
                ),
            )
        )
    if sans_acces:
        trouves.append(
            constat(
                "badge_sans_acces",
                INFORMATION,
                formuler_selon_nombre(
                    "{n} badge actif sans accès enregistré : le conseil syndical le décide "
                    "dans le parc.",
                    "{n} badges actifs sans accès enregistré : le conseil syndical le décide "
                    "dans le parc.",
                    sans_acces,
                    langue,
                    "patrimoine",
                ),
            )
        )
    return trouves
