"""Le jeton d'un APPAREIL appairé : une portée, et rien d'autre (#2770, #2771, #3182, #3183).

## Un seul mécanisme, trois portées

Une montre, la TV d'un compte et la bannière d'un téléphone (#4053) lisent l'API sans session : chacune
porte un jeton propre, présenté en `Authorization: Bearer`. Plusieurs mécanismes
auraient fini avec des règles d'accès divergentes (`standards/03` §1, capacité
dupliquée) : il n'y en a qu'UN, et ce qui distingue les appareils tient dans une ligne
de `PORTEES`.

| Portée | Sujet | Routes ouvertes | Émis par | Échéance |
|---|---|---|---|---|
| `montre` | un compte (et son installation) | `GET /notifications` ; la mesure d'audience (#3195) ; la langue (#3296) | le téléphone connecté (`POST /montres`) | fixe, renouvelée par le téléphone |
| `avertissement` | le compte d'un téléphone enregistré | `GET /appareils/avertissement`, la dernière alerte ⚡ (#4053) | le téléphone connecté, pour SON appareil (`POST /appareils/{abonnement}/jeton-lecture`) | fixe ; en demander un autre le remplace |
| `tv` | un compte (et son installation) | les routes de LECTURE du compte que la TV montre : la cloche, le Fil, la Communauté, et les fichiers qu'ils citent (#3182) ; la mesure d'audience (#3195) ; la langue (#3296) | l'appairage RFC 8628, confirmé par la personne depuis son profil (`POST /televisions`) | glissante : chaque lecture la repousse |

La portée « écran » (l'écran de hall, sans personne, #2770) est COUPÉE depuis #3183 : la
TV d'un compte l'a remplacée. Son modèle a quitté le code (#3271) : son jeton ne trouve
plus de table ni de portée, et le défaut fermé le refuse (401).

La portée « tv » ouvre les routes que le compte lit déjà : la TV reçoit ce que reçoit son
téléphone — aucune route parallèle à tenir en accord —, MOINS ce que sa portée RETIENT.
Ces routes prennent `deps.lecteur_du_compte` (la session, ou le jeton d'un appareil
dont le sujet est un compte), jamais `get_current_user`, qui ne lit pas de jeton.

## Ce qu'une portée retient (#3390)

Un écran du salon se lit de toute la pièce, et la TV n'est pas une personne : elle ne
reçoit ni le vote du compte (`mon_vote`), ni le texte que des personnes écrivent sous un
contenu — commentaires et réponses libres d'un sondage, réponses à une idée ou à une
annonce (#3417) —, ni les notes d'un contrat que porte une échéance du Fil (la
`description` des « Prochaines échéances »). Le contenu lui-même (la question, l'idée,
l'annonce, l'échéance) reste servi. La
retenue est une ligne de la table (`Portee.retenues`, par route ouverte), appliquée par
`deps_appareil.projeter_pour_l_appareil` sur la réponse de la route : aucun routeur ne
demande « est-ce une TV ? ». Une session par cookie l'emporte et reçoit tout.

## Une seule écriture : la mesure d'audience (#3195)

La montre et la TV d'un compte comptent leurs pages vues (`POST /telemetry/collect`),
pour que « App Apple » se répartisse aussi sur Apple TV et Apple Watch — et
« App Android » sur la TV et la montre. La route est publique (un visiteur y écrit
déjà) ; le jeton ne fait que RATTACHER le lot à son compte, par
`deps.utilisateur_ou_anonyme` : le refus de la mesure, posé au profil, vaut alors pour
l'appareil comme pour le téléphone. L'écran de hall ne l'a pas : il n'a personne
derrière lui, et ses vues ne seraient pas des consultations.

## 🔴 La table EST la règle — défaut fermé

`route_ouverte(portée, méthode, chemin)` est la seule question : elle lit le chemin
DEMANDÉ (pas celui que déclare un routeur, que l'inclusion raccourcit) contre les
gabarits de la table. Une route absente, une méthode absente, une portée inconnue :
refus. Aucun routeur ne décide ; une route ne lit un jeton d'appareil que par
`auth/deps._appareil_autorise`, qui pose cette question avant de rendre le sujet.

## Ce qui est commun

- **Empreinte** (`auth/empreinte_jeton`, #1389) : le brut n'est rendu qu'une fois, à
  l'émission ou au renouvellement, et ne vit ensuite que sur l'appareil.
- **Échéance** (`echeance`) ; **lecture** (`noter_lecture` : `vu_le`, et l'échéance
  repoussée) pour la seule portée glissante, la TV — la seule dont un écran montre la date
  de lecture. Une date que personne ne lit ne se garde pas (#4072, #4073).
- **Rotation** (`renouveler`) : un brut neuf, l'ancien cesse aussitôt de servir.
- **Révocation** : supprimer la ligne. Le jeton d'une montre tombe aussi quand le compte
  change d'empreinte (`_sujet_montre`) ; celui d'un téléphone, de même, et avec son
  appareil, en base (`auth/jetons_avertissement`) ; celui d'une TV, quand la personne la retire, quand les sessions du compte se ferment
  sur un mot de passe posé ou un vol détecté (`revoquer_sessions`), ou avec le compte —
  jamais à la déconnexion d'un téléphone (`auth/jetons_tv`).
- **Purge** des échus (`purger_echus`), au démarrage et par la maintenance — sauf pour
  une portée dont la ligne EST l'objet que l'on voit (`purge=False`).

🔒 `tests/test_jetons_appareil.py` balaie TOUTES les routes de l'application pour
CHAQUE portée ; `test_jetons_montre.py`, `test_televisions.py` (ce que la TV reçoit), `test_ecrans.py` (la coupure).
"""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from sqlmodel import Session, delete, select

from app.auth.empreinte_jeton import empreinte
from app.auth.jwt import empreinte_du_compte
from app.models.appareils import Appareil
from app.models.core import Utilisateur
from app.models.ecrans import Television
from app.models.jetons import JetonAvertissement, JetonMontre
from app.utils.push.appareils import ABANDON_JOURS


@dataclass(frozen=True)
class Portee:
    #: `(méthode, gabarit du chemin servi par l'API)` — `{nom}` vaut un segment.
    routes: frozenset[tuple[str, str]]
    #: La durée de vie d'un jeton, à l'émission comme à chaque repoussée.
    duree: timedelta
    #: Vrai : chaque lecture est notée (`vu_le`) et repousse l'échéance (un écran qui lit
    #: reste appairé). Faux : une lecture n'écrit rien, et la table n'a pas de `vu_le`.
    glissante: bool
    #: La table qui porte l'empreinte et l'échéance.
    modele: type
    #: Le sujet d'une ligne valide, ou `None` si elle ne doit plus rien ouvrir.
    sujet: Callable[[Session, Any], Any]
    #: Vrai : la maintenance supprime les lignes échues.
    purge: bool
    #: Ce que la portée ne reçoit PAS d'une route qu'elle ouvre (#3390), par
    #: `(méthode, gabarit)` de `routes` : la réponse de la session, moins la retenue.
    retenues: Mapping[tuple[str, str], "Retenue"] = field(default_factory=dict)


@dataclass(frozen=True)
class Retenue:
    """Les champs d'une réponse qu'une portée ne reçoit pas (#3390).

    Un chemin nomme une clé de l'objet servi ; `a[].b` descend dans chaque élément de la
    liste `a`, `[].b` dans chaque élément d'une réponse en liste. `nuls` : la clé reste, à
    `None` — l'app la lit, et sa valeur ne dit rien du compte. `absents` : la clé part — vide,
    elle dirait « aucun ». Un schéma de réponse qui donne un défaut à la clé la sert alors à
    ce défaut (`IdeeRead.mon_vote` → `False`, `reponses` → `[]`) : ne pas la déclarer nulle,
    sa validation refuserait `None`.
    """

    nuls: frozenset[str] = frozenset()
    absents: frozenset[str] = frozenset()


def _compte_inchange(
    session: Session, utilisateur_id: int, empreinte_compte: str
) -> Optional[Utilisateur]:
    """Le compte — `None` s'il est inactif ou a changé d'empreinte depuis l'émission du
    jeton (mot de passe posé, jeton de rafraîchissement rejoué, #1063)."""
    user = session.get(Utilisateur, utilisateur_id)
    if user is None or not user.actif:
        return None
    if empreinte_compte != empreinte_du_compte(user.hashed_password, user.generation_sessions):
        return None
    return user


def _sujet_montre(session: Session, jeton: JetonMontre) -> Optional[Utilisateur]:
    """Le compte d'une montre, tant que son empreinte est celle de l'émission."""
    return _compte_inchange(session, jeton.utilisateur_id, jeton.empreinte_compte)


def _sujet_avertissement(session: Session, jeton: JetonAvertissement) -> Optional[Utilisateur]:
    """Le compte du téléphone, lu par son APPAREIL ; comme une montre, et `None` aussi tant
    que son mot de passe est temporaire (#3019)."""
    appareil = session.get(Appareil, jeton.appareil_id)
    if appareil is None:
        return None
    user = _compte_inchange(session, appareil.utilisateur_id, jeton.empreinte_compte)
    return None if user is None or user.mot_de_passe_a_changer else user


def _sujet_tv(session: Session, tv: Television) -> Optional[Utilisateur]:
    """Le compte d'une TV — `None` s'il est inactif, ou si son mot de passe est encore
    temporaire : sa session ne lit alors rien d'autre que le changement (#3019), la TV pas
    davantage. La TV ne suit pas l'empreinte du compte : un mot de passe posé la RETIRE
    (`revoquer_sessions`), et la ligne disparaît."""
    user = session.get(Utilisateur, tv.utilisateur_id)
    if user is None or not user.actif or user.mot_de_passe_a_changer:
        return None
    return user


#: 🔴 LA table des routes ouvertes par portée. Ajouter une ligne ici ouvre une route à
#: un appareil : c'est une décision de sécurité, tenue par `test_jetons_appareil.py`.
PORTEES: dict[str, Portee] = {
    #  La cloche de la personne, en lecture (#2771, arrêté le 16/11/2026) : ni `/auth/me`,
    #  ni marquage comme lu. La même pour Apple Watch et Wear OS. Et ses pages vues, à la
    #  mesure d'audience (#3195), rattachées au compte. Et la langue de son interface
    #  (#3296) : le choix du compte, rien d'autre de lui (`GET /langue`).
    "montre": Portee(
        routes=frozenset(
            {("GET", "/notifications"), ("POST", "/telemetry/collect"), ("GET", "/langue")}
        ),
        duree=timedelta(days=30),
        glissante=False,
        modele=JetonMontre,
        sujet=_sujet_montre,
        purge=True,
    ),
    #  La dernière alerte ⚡ du compte, pour la bannière du téléphone (#4053, décision du
    #  25/12/2026) : l'extension la lit application fermée, sans la session. Ni la cloche
    #  entière, ni `/auth/me`, ni écriture. La durée est celle de l'appareil lui-même
    #  (`push/appareils.ABANDON_JOURS`) : l'app en demande un neuf en se ré-enregistrant.
    "avertissement": Portee(
        routes=frozenset({("GET", "/appareils/avertissement")}),
        duree=timedelta(days=ABANDON_JOURS),
        glissante=False,
        modele=JetonAvertissement,
        sujet=_sujet_avertissement,
        purge=True,
    ),
    #  Ce que le compte voit, en LECTURE (#3182, décision du 28/11/2026) : la cloche, le Fil
    #  du compte, la Communauté (sondages, idées, petites annonces), et les fichiers qu'ils
    #  citent — `/uploads/…`, jugés par la règle du porteur (`exiger_fichier_lisible`) :
    #  par `forward_auth` sur une installation propre, par la route de l'installation
    #  commune ailleurs. Ni `/auth/me` (le profil, ses coordonnées), ni gestes, ni écriture.
    #  Un visiteur du salon voit ce qui s'affiche : risque accepté (`standards/03` §2 bis).
    #  Seule écriture : ses pages vues, à la mesure d'audience (#3195), rattachées au compte.
    #  Et la langue de son interface (#3296), comme la montre.
    #  Ni le vote du compte, ni le texte que des personnes écrivent sous un contenu (#3390,
    #  #3417) : les résultats par option d'un sondage restent, sous la règle du site. Ni les
    #  notes d'un contrat dans les échéances du Fil : l'échéance reste, sans elles.
    "tv": Portee(
        routes=frozenset(
            {
                ("GET", "/notifications"),
                ("GET", "/flux"),
                ("GET", "/sondages"),
                ("GET", "/sondages/{sondage_id}"),
                ("GET", "/idees"),
                ("GET", "/annonces"),
                ("GET", "/auth/verifier-acces"),
                ("GET", "/uploads/{cle:path}"),
                ("POST", "/telemetry/collect"),
                ("GET", "/langue"),
            }
        ),
        duree=timedelta(days=30),
        glissante=True,
        modele=Television,
        sujet=_sujet_tv,
        purge=True,
        retenues={
            ("GET", "/sondages/{sondage_id}"): Retenue(
                nuls=frozenset({"mon_vote"}),
                absents=frozenset({"commentaires", "options[].reponses_libres"}),
            ),
            ("GET", "/idees"): Retenue(absents=frozenset({"[].mon_vote", "[].reponses"})),
            ("GET", "/annonces"): Retenue(absents=frozenset({"[].reponses"})),
            ("GET", "/flux"): Retenue(nuls=frozenset({"sante.prochains[].description"})),
        },
    ),
}


#: Un paramètre de chemin : `{x}` vaut UN segment ; `{x:path}` (FastAPI) un ou plusieurs,
#: aucun vide, ni `.` ni `..` — la clé d'un fichier se juge ensuite par `utils/stockage`.
_PARAMETRE = re.compile(r"\{[^}/:]+(:path)?\}")
_SEGMENT = "[^/]+"
_SANS_POINTS = r"(?!\.{1,2}(?:/|$))[^/]+"
_CHEMIN = _SANS_POINTS + "(?:/" + _SANS_POINTS + ")*"


def _motif(gabarit: str) -> re.Pattern[str]:
    """`/a/{x}/b` → `^/a/[^/]+/b$` ; `/u/{c:path}` → un ou plusieurs segments non vides."""
    morceaux, fin = [], 0
    for m in _PARAMETRE.finditer(gabarit):
        morceaux.append(re.escape(gabarit[fin : m.start()]) + (_CHEMIN if m.group(1) else _SEGMENT))
        fin = m.end()
    return re.compile("".join(morceaux) + re.escape(gabarit[fin:]))


def _route_de(routes, methode: str, chemin: str) -> Optional[tuple[str, str]]:
    """La ligne `(méthode, gabarit)` de ces routes qui répond à cette requête, ou `None`."""
    return next((r for r in routes if r[0] == methode and _motif(r[1]).fullmatch(chemin)), None)


def route_ouverte(portee: str, methode: str, chemin: str) -> bool:
    """Cette portée ouvre-t-elle cette requête ? Défaut FERMÉ : portée ou route inconnue → non."""
    p = PORTEES.get(portee)
    return p is not None and _route_de(p.routes, methode, chemin) is not None


def retenue(portee: str, methode: str, chemin: str) -> Optional[Retenue]:
    """Ce que cette portée ne reçoit pas de cette requête, ou `None` : elle reçoit tout."""
    p = PORTEES.get(portee)
    route = _route_de(p.retenues, methode, chemin) if p else None
    return p.retenues[route] if route else None


def _poser(corps: Any, chemin: list[str], absent: bool) -> None:
    """Retire (ou met à `None`) la clé que nomme `chemin` — `a[]` : chaque élément de `a` ;
    `[]` en tête : chaque élément de la réponse en liste."""
    tete, *reste = chemin
    if tete == "[]":
        for element in corps if isinstance(corps, list) and reste else ():
            _poser(element, reste, absent)
        return
    cle = tete.removesuffix("[]")
    if not isinstance(corps, dict) or cle not in corps:
        return
    if not reste:
        if absent:
            del corps[cle]
        else:
            corps[cle] = None
        return
    for element in corps[cle] if tete.endswith("[]") else [corps[cle]]:
        _poser(element, reste, absent)


def projeter(r: Retenue, corps: dict | list) -> dict | list:
    """La réponse `corps`, moins la retenue `r` — modifiée sur place, et rendue."""
    for chemin in r.nuls:
        _poser(corps, chemin.split("."), absent=False)
    for chemin in r.absents:
        _poser(corps, chemin.split("."), absent=True)
    return corps


def echeance(portee: str, maintenant: datetime) -> datetime:
    return maintenant + PORTEES[portee].duree


def nouveau_brut() -> str:
    """Un jeton brut : 256 bits, rendu une fois, jamais stocké tel quel."""
    return secrets.token_urlsafe(32)


def poser_jeton(jeton: Any, portee: str, user: Utilisateur, maintenant: datetime) -> str:
    """Pose sur `jeton` un secret neuf de cette `portee`, lié à l'empreinte du compte : il
    tombe quand elle change. Rend le brut, UNE fois ; n'ajoute ni ne valide rien.

    La montre et le téléphone qui lit une alerte (#4053) émettent par ici."""
    brut = nouveau_brut()
    jeton.empreinte = empreinte(brut)
    jeton.empreinte_compte = empreinte_du_compte(user.hashed_password, user.generation_sessions)
    jeton.cree_le = maintenant
    jeton.expire_le = echeance(portee, maintenant)
    return brut


@dataclass(frozen=True)
class JetonLu:
    """Un jeton d'appareil reconnu : sa portée, sa ligne, son sujet."""

    portee: str
    ligne: Any
    sujet: Any


def jeton_lu(session: Session, brut: str, maintenant: datetime) -> Optional[JetonLu]:
    """Le jeton d'appareil valide qui porte ce brut, ou `None` : inconnu, échu, retiré, ou
    dont le sujet ne doit plus rien ouvrir. Sans effet : `noter_lecture` vient après la
    question de la route."""
    if not brut:
        return None
    for nom, p in PORTEES.items():
        ligne = session.exec(select(p.modele).where(p.modele.empreinte == empreinte(brut))).first()
        if ligne is None:
            continue
        if ligne.expire_le <= maintenant:
            return None
        sujet = p.sujet(session, ligne)
        return None if sujet is None else JetonLu(nom, ligne, sujet)
    return None


#: Une lecture plus proche que cela de la précédente n'écrit rien : une TV lit chaque photo
#: par la porte des fichiers, et chaque lecture était une écriture en base (#3182).
ECART_ENTRE_DEUX_NOTES = timedelta(minutes=1)


def noter_lecture(session: Session, lu: JetonLu, maintenant: datetime) -> None:
    """Pour une portée glissante, la dernière lecture (`vu_le`) et l'échéance repoussée. Au
    plus une écriture par `ECART_ENTRE_DEUX_NOTES` : `vu_le` dit la minute, pas la seconde."""
    if not PORTEES[lu.portee].glissante:
        return
    if lu.ligne.vu_le is not None and maintenant - lu.ligne.vu_le < ECART_ENTRE_DEUX_NOTES:
        return
    lu.ligne.vu_le = maintenant
    lu.ligne.expire_le = echeance(lu.portee, maintenant)
    session.add(lu.ligne)
    session.commit()


def renouveler(session: Session, portee: str, ligne: Any, maintenant: datetime) -> str:
    """Rotation : un brut neuf, l'échéance repoussée. L'ancien brut cesse aussitôt de
    servir. Rend le neuf ; ne valide pas la transaction."""
    brut = nouveau_brut()
    ligne.empreinte = empreinte(brut)
    ligne.expire_le = echeance(portee, maintenant)
    session.add(ligne)
    return brut


def purger_echus(session: Session, maintenant: datetime) -> int:
    """Supprime les jetons échus des portées qui se purgent. Ne valide pas la transaction."""
    total = 0
    for p in PORTEES.values():
        if p.purge:
            resultat = session.exec(delete(p.modele).where(p.modele.expire_le <= maintenant))
            total += resultat.rowcount or 0
    return total
