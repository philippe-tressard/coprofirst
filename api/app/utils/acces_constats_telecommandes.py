"""Le constat des télécommandes : ce qu'elles ouvrent, confronté à la règle de la copropriété.

## La règle (18/12/2026)

Une télécommande ouvre **les accès fixes des télécommandes** — réglés par copropriété dans
Admin › Copropriété › Périmètres, case « Accès fixes » (à 5Hostachy : Parking résidence ›
Portail privé, et AFUL › Portail public). Elle ne dépend d'aucun lot : c'est ce qu'elle
reçoit à sa création (`acces_choix.acces_par_defaut`), et ce que ce constat y cherche.

- **sans accès fixe** : une télécommande active qui n'ouvre pas l'un d'eux ;
- **excès** : une télécommande qui ouvre autre chose — sauf pour un lot du conseil
  syndical, comme l'excès des badges (`acces_constats`) ;
- **prestataire archivé** : une télécommande active dont le prestataire (le ménage,
  l'ascensoriste — sans lot, `acces_prestataire`) a été archivé au carnet. Elle se juge
  sur les accès fixes comme les autres ;
- **exception** : l'objet que le conseil a mis en exception (`exception_cs`) n'est pas
  jugé, il est rangé — une information.

Ce qui ne se juge pas le dit (`standards/04` §1) : sans accès fixe réglé pour les
télécommandes, le constat rend INCONNU, jamais « rien à signaler ». Une télécommande sans
accès enregistré (« on ne sait pas », #953) est comptée. Des numéros de lots et des codes,
jamais un nom, jamais le commentaire du conseil.
"""

from __future__ import annotations

import json
from collections import defaultdict

from sqlmodel import Session, select

from app.models.acces import StatutAcces, Telecommande
from app.utils.acces_choix import codes_fixes
from app.utils.acces_constats import Repere, du_conseil, rediger, repere
from app.utils.acces_prestataire import archives_parmi
from app.utils.constats import AVERTISSEMENT, INCONNU, INFORMATION, Constat, constat
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler, formuler_selon_nombre
from app.utils.porteurs_acces import porteurs_par_acces
from app.utils.types_acces import TELECOMMANDE

#: Les écarts, dans l'ordre où l'écran les montre, avec leur gravité et leur phrase.
_ECARTS: dict[str, tuple[str, str]] = {
    "tc_sans_acces_fixe": (
        AVERTISSEMENT,
        "Télécommande active qui n'ouvre pas tous les accès fixes des télécommandes "
        "(réglés dans Admin › Copropriété › Périmètres).",
    ),
    "tc_exces": (
        AVERTISSEMENT,
        "Télécommande qui ouvre un accès hors des accès fixes des télécommandes, sauf pour "
        "un lot du conseil syndical.",
    ),
    "tc_prestataire_archive": (
        AVERTISSEMENT,
        "Télécommande active d'un prestataire archivé au carnet d'entretien : télécommande à "
        "reprendre ?",
    ),
    "tc_exception": (
        INFORMATION,
        "Télécommande en exception décidée par le conseil syndical : ce qu'elle ouvre n'est "
        "pas jugé.",
    ),
}


def ecarts_telecommande(ouvertes: set[str], fixes: set[str], du_conseil_: bool) -> list[str]:
    """PURE. Les écarts d'une télécommande active à l'accès enregistré, hors exception.

    >>> ecarts_telecommande({"portail", "aful"}, {"portail", "aful"}, False)
    []
    >>> ecarts_telecommande({"portail"}, {"portail", "aful"}, False)
    ['tc_sans_acces_fixe']
    >>> ecarts_telecommande({"portail", "aful", "bat:1"}, {"portail", "aful"}, False)
    ['tc_exces']
    >>> ecarts_telecommande({"portail", "aful", "bat:1"}, {"portail", "aful"}, True)
    []
    """
    ecarts = []
    if fixes - ouvertes:
        ecarts.append("tc_sans_acces_fixe")
    if ouvertes - fixes and not du_conseil_:
        ecarts.append("tc_exces")
    return ecarts


def constater_telecommandes(session: Session, langue: str = LANGUE_PAR_DEFAUT) -> list[Constat]:
    """Les écarts des télécommandes actives — avertissements, inconnus, jamais bloquants."""
    objets = session.exec(
        select(Telecommande).where(Telecommande.statut == StatutAcces.actif)
    ).all()
    if not objets:
        return []
    fixes = set(codes_fixes(session, TELECOMMANDE))
    if not fixes:
        return [
            constat(
                "tc_non_juge",
                INCONNU,
                formuler(
                    "Aucun accès fixe n'est réglé pour les télécommandes (Admin › Copropriété › "
                    "Périmètres) : elles ne peuvent pas être jugées.",
                    langue,
                    "patrimoine",
                ),
            )
        ]
    porteurs = porteurs_par_acces(session, objets)
    conseil = du_conseil(session, porteurs)
    archive = archives_parmi(session, objets)
    reperes: dict[str, list[Repere]] = defaultdict(list)
    sans_acces = 0
    for tc in objets:
        if tc.id in archive:
            reperes["tc_prestataire_archive"].append(
                repere(session, tc, "télécommande {code}", langue)
            )
        if tc.perimetre_cible is None:
            sans_acces += 1
            continue
        if tc.exception_cs:
            ecarts = ["tc_exception"]
        else:
            ouvertes = set(json.loads(tc.perimetre_cible) or [])
            ecarts = ecarts_telecommande(ouvertes, fixes, bool(porteurs[tc.id] & conseil))
        for code in ecarts:
            reperes[code].append(repere(session, tc, "télécommande {code}", langue))

    trouves = rediger(_ECARTS, reperes, "{lot} ({n} télécommandes)", langue)
    if sans_acces:
        trouves.append(
            constat(
                "tc_sans_acces",
                INFORMATION,
                formuler_selon_nombre(
                    "{n} télécommande active sans accès enregistré : le conseil syndical le "
                    "décide dans le parc.",
                    "{n} télécommandes actives sans accès enregistré : le conseil syndical le "
                    "décide dans le parc.",
                    sans_acces,
                    langue,
                    "patrimoine",
                ),
            )
        )
    return trouves
