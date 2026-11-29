"""Le jeton d'un APPAREIL appairé : une portée, et rien d'autre (#2770, #2771, #3182).

## Un seul mécanisme, trois portées

Une montre, un écran de hall et la TV d'un compte lisent l'API sans session : chacun
porte un jeton propre, présenté en `Authorization: Bearer`. Plusieurs mécanismes
auraient fini avec des règles d'accès divergentes (`standards/03` §1, capacité
dupliquée) : il n'y en a qu'UN, et ce qui distingue les appareils tient dans une ligne
de `PORTEES`.

| Portée | Sujet | Routes ouvertes | Émis par | Échéance |
|---|---|---|---|---|
| `montre` | un compte (et son installation) | `GET /notifications` ; la mesure d'audience (#3195) | le téléphone connecté (`POST /montres`) | fixe, renouvelée par le téléphone |
| `ecran` | un écran de hall, sans personne | `GET /ecrans/moi/affiches`, `/fil` (#3159), `/communaute` (#3160) et leurs images | l'appairage RFC 8628, confirmé par le conseil | glissante : chaque lecture la repousse |
| `tv` | un compte (et son installation) | les routes de LECTURE du compte que la TV montre : la cloche, le Fil, la Communauté, et les fichiers qu'ils citent (#3182) ; la mesure d'audience (#3195) | l'appairage RFC 8628, confirmé par la personne depuis son profil (`POST /televisions`) | glissante |

La portée « tv » ouvre les routes que le compte lit déjà, telles quelles : la TV reçoit
exactement ce que reçoit son téléphone — aucune route parallèle à tenir en accord.
Ces routes prennent `deps.lecteur_du_compte` (la session, ou le jeton d'un appareil
dont le sujet est un compte), jamais `get_current_user`, qui ne lit pas de jeton.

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
- **Échéance** (`echeance`) et **lecture** (`noter_lecture` : `vu_le`, et l'échéance
  repoussée pour une portée glissante).
- **Rotation** (`renouveler`) : un brut neuf, l'ancien cesse aussitôt de servir.
- **Révocation** : supprimer la ligne. Le jeton d'une montre tombe aussi quand le compte
  change d'empreinte (`_sujet_montre`) ; celui d'un écran, quand le conseil le retire ;
  celui d'une TV, quand la personne la retire, quand les sessions du compte se ferment
  sur un mot de passe posé ou un vol détecté (`revoquer_sessions`), ou avec le compte —
  jamais à la déconnexion d'un téléphone (`auth/jetons_tv`).
- **Purge** des échus (`purger_echus`), au démarrage et par la maintenance — sauf pour
  une portée dont la ligne EST l'objet que l'on voit (`purge=False` : un écran échu
  reste dans la liste du conseil, marqué comme tel, jusqu'à ce qu'il le retire).

🔒 `tests/test_jetons_appareil.py` balaie TOUTES les routes de l'application pour
CHAQUE portée ; `test_jetons_montre.py`, `test_ecrans.py`, `test_televisions.py` (ce que la TV reçoit).
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from sqlmodel import Session, delete, select

from app.auth.empreinte_jeton import empreinte
from app.auth.jwt import empreinte_du_compte
from app.models.core import Utilisateur
from app.models.ecrans import Ecran, Television
from app.models.jetons import JetonMontre


@dataclass(frozen=True)
class Portee:
    #: `(méthode, gabarit du chemin servi par l'API)` — `{nom}` vaut un segment.
    routes: frozenset[tuple[str, str]]
    #: La durée de vie d'un jeton, à l'émission comme à chaque repoussée.
    duree: timedelta
    #: Vrai : chaque lecture repousse l'échéance (un écran qui lit reste appairé).
    glissante: bool
    #: La table qui porte l'empreinte, l'échéance et la dernière lecture.
    modele: type
    #: Le sujet d'une ligne valide, ou `None` si elle ne doit plus rien ouvrir.
    sujet: Callable[[Session, Any], Any]
    #: Vrai : la maintenance supprime les lignes échues.
    purge: bool


def _sujet_montre(session: Session, jeton: JetonMontre) -> Optional[Utilisateur]:
    """Le compte d'une montre — `None` s'il est inactif ou a changé d'empreinte depuis
    l'émission (mot de passe posé, jeton de rafraîchissement rejoué, #1063)."""
    user = session.get(Utilisateur, jeton.utilisateur_id)
    if user is None or not user.actif:
        return None
    if jeton.empreinte_compte != empreinte_du_compte(
        user.hashed_password, user.generation_sessions
    ):
        return None
    return user


def _sujet_ecran(_session: Session, ecran: Ecran) -> Ecran:
    """Un écran est son propre sujet : aucune personne derrière lui."""
    return ecran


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
    #  mesure d'audience (#3195), rattachées au compte.
    "montre": Portee(
        routes=frozenset({("GET", "/notifications"), ("POST", "/telemetry/collect")}),
        duree=timedelta(days=30),
        glissante=False,
        modele=JetonMontre,
        sujet=_sujet_montre,
        purge=True,
    ),
    #  Les affiches de son périmètre et leurs images (#2770), le Fil public (#3159) et la
    #  communauté à la une (#3160), avec leurs photos : un lieu lu par tous, chaque
    #  sortie a sa porte et ne porte aucune donnée personnelle (`utils/ecran_affiches`,
    #  `utils/ecran_fil`, `utils/ecran_communaute`).
    "ecran": Portee(
        routes=frozenset(
            {
                ("GET", "/ecrans/moi/affiches"),
                ("GET", "/ecrans/moi/affiches/{affiche_id}/images/{rang}"),
                ("GET", "/ecrans/moi/fil"),
                ("GET", "/ecrans/moi/fil/{element_id}/photos/{rang}"),
                ("GET", "/ecrans/moi/communaute"),
                ("GET", "/ecrans/moi/communaute/annonces/{annonce_id}/photos/{rang}"),
            }
        ),
        duree=timedelta(days=30),
        glissante=True,
        modele=Ecran,
        sujet=_sujet_ecran,
        purge=False,
    ),
    #  Ce que le compte voit, en LECTURE (#3182, décision du 28/11/2026) : la cloche, le Fil
    #  du compte, la Communauté (sondages, idées, petites annonces), et les fichiers qu'ils
    #  citent — `/uploads/…`, jugés par la règle du porteur (`exiger_fichier_lisible`) :
    #  par `forward_auth` sur une installation propre, par la route de l'installation
    #  commune ailleurs. Ni `/auth/me` (le profil, ses coordonnées), ni gestes, ni écriture.
    #  Un visiteur du salon voit ce qui s'affiche : risque accepté (`standards/03` §2 bis).
    #  Seule écriture : ses pages vues, à la mesure d'audience (#3195), rattachées au compte.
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
            }
        ),
        duree=timedelta(days=30),
        glissante=True,
        modele=Television,
        sujet=_sujet_tv,
        purge=True,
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


def route_ouverte(portee: str, methode: str, chemin: str) -> bool:
    """Cette portée ouvre-t-elle cette requête ? Défaut FERMÉ : portée ou route inconnue → non."""
    p = PORTEES.get(portee)
    if p is None:
        return False
    return any(m == methode and _motif(g).fullmatch(chemin) for m, g in p.routes)


def portee_de(ligne: Any) -> str:
    """La portée d'une ligne de jeton — par sa table, la seule chose qui la dit."""
    return next(nom for nom, p in PORTEES.items() if isinstance(ligne, p.modele))


def echeance(portee: str, maintenant: datetime) -> datetime:
    return maintenant + PORTEES[portee].duree


def nouveau_brut() -> str:
    """Un jeton brut : 256 bits, rendu une fois, jamais stocké tel quel."""
    return secrets.token_urlsafe(32)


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
    """La dernière lecture (`vu_le`) ; l'échéance repoussée si la portée est glissante. Au
    plus une écriture par `ECART_ENTRE_DEUX_NOTES` : `vu_le` dit la minute, pas la seconde."""
    if lu.ligne.vu_le is not None and maintenant - lu.ligne.vu_le < ECART_ENTRE_DEUX_NOTES:
        return
    lu.ligne.vu_le = maintenant
    if PORTEES[lu.portee].glissante:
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
