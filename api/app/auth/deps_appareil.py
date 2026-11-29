"""La porte des JETONS D'APPAREIL — montre, écran de hall, TV (#2770, #2771, #3182, #3195).

Sortie de `auth/deps.py` le 29/11/2026, au fil de l'eau : le fichier passait 500 lignes.
`deps.py` la réexporte — `deps._appareil_autorise`, `deps.ecran_appaire` restent les noms
que lisent les routeurs, les consignes et `test_jetons_appareil.py`. Les dépendances qui
lisent AUSSI le cookie (`lecteur_du_compte`, `utilisateur_ou_anonyme`) restent dans
`deps.py`, seul lecteur du cookie d'accès.
"""

from typing import TypeVar

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.auth.jetons_appareil import JetonLu, jeton_lu, noter_lecture, route_ouverte
from app.auth.mot_de_passe_a_changer import chemin_demande
from app.database import get_session
from app.models.core import Utilisateur
from app.models.ecrans import Ecran
from app.utils import horloge


#: Le jeton d'un APPAREIL appairé — montre, écran de hall (#2770, #2771) —, présenté en
#: `Authorization: Bearer`. Déclaré au contrat comme schéma de sécurité `JetonAppareil` ;
#: `auto_error=False` : son absence se refuse ici, par le même 401 que le reste.
_JETON_APPAREIL = HTTPBearer(
    auto_error=False,
    scheme_name="JetonAppareil",
    description="Le jeton d'un appareil appairé (montre, écran de hall, TV) : une portée, "
    "et seulement les routes qu'elle ouvre.",
)


def _appareil_autorise(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None,
    session: Session,
) -> JetonLu:
    """🔴 LA porte des jetons d'appareil : la seule fonction qui en accepte un.

    Jeton absent, inconnu, échu, retiré, ou sujet qui ne doit plus rien ouvrir → 401.
    Jeton valide sur une route que sa portée n'ouvre pas → 403 : la table
    (`auth/jetons_appareil.PORTEES`) est relue à chaque requête, sur le chemin demandé,
    défaut fermé. La dernière lecture n'est notée qu'après.
    🔒 `test_jetons_appareil.py` (toutes les routes, chaque portée).
    """
    maintenant = horloge.maintenant()
    lu = jeton_lu(session, identifiants.credentials, maintenant) if identifiants else None
    if lu is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Non authentifié")
    if not route_ouverte(lu.portee, request.method, chemin_demande(request)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Hors de la portée de cet appareil"
        )
    noter_lecture(session, lu, maintenant)
    return lu


#: La sorte de sujet qu'attend une dépendance d'appareil : un compte, ou un écran.
T = TypeVar("T", Utilisateur, Ecran)


def _sujet_de_l_appareil(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None,
    session: Session,
    attendu: type[T],
) -> T:
    """Le sujet du jeton d'appareil, s'il est de la sorte qu'attend la dépendance — un
    compte ou un écran ; sinon 403 : défaut fermé, si la table s'égarait."""
    sujet = _appareil_autorise(request, identifiants, session).sujet
    if not isinstance(sujet, attendu):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Hors de la portée de cet appareil"
        )
    return sujet


def ecran_appaire(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None = Depends(_JETON_APPAREIL),
    session: Session = Depends(get_session),
) -> Ecran:
    """L'écran de hall qui présente son jeton (#2770) — aucune personne derrière lui.

    Aucune session par cookie ici : un écran n'a pas de compte, et une personne connectée
    lit les affiches par l'Espace CS, avec ce qu'il montre de plus.
    """
    return _sujet_de_l_appareil(request, identifiants, session, Ecran)
