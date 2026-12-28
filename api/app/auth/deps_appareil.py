"""La porte des JETONS D'APPAREIL — montre, TV (#2771, #3182, #3195) ; l'écran de hall, coupé (#3183).

Sortie de `auth/deps.py` le 29/11/2026, au fil de l'eau : le fichier passait 500 lignes.
`deps.py` la réexporte — `deps._appareil_autorise`, `deps.ecran_de_hall_coupe` restent les noms
que lisent les routeurs, les consignes et `test_jetons_appareil.py`. Les dépendances qui
lisent AUSSI le cookie (`lecteur_du_compte`, `utilisateur_ou_anonyme`) restent dans
`deps.py`, seul lecteur du cookie d'accès.
"""

from fastapi import HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from app.auth.jetons_appareil import (
    JetonLu,
    jeton_lu,
    noter_lecture,
    retenue,
    route_ouverte,
)
from app.auth.mot_de_passe_a_changer import chemin_demande
from app.auth.retenues import projeter
from app.models.core import Utilisateur
from app.utils import horloge


#: Le jeton d'un APPAREIL appairé — montre, TV (#2771, #3182) —, présenté en
#: `Authorization: Bearer`. Déclaré au contrat comme schéma de sécurité `JetonAppareil` ;
#: `auto_error=False` : son absence se refuse ici, par le même 401 que le reste.
_JETON_APPAREIL = HTTPBearer(
    auto_error=False,
    scheme_name="JetonAppareil",
    description="Le jeton d'un appareil appairé (montre, TV) : une portée, "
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
    défaut fermé. La lecture d'une TV n'est notée qu'après.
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
    #  Le jeton qui a ouvert CETTE requête : `projeter_pour_l_appareil` y lit sa portée.
    request.state.jeton_appareil = lu
    return lu


def projeter_pour_l_appareil(request: Request | None, corps: dict | list) -> dict | list:
    """La réponse d'une route, moins ce que la portée de l'appareil RETIENT (#3390).

    🔴 La seule fonction qui applique `Portee.retenues` : la règle est dans la table, le
    routeur ne fait que passer sa réponse ici — jamais « est-ce une TV ? ». Une requête que
    n'a pas ouverte un jeton d'appareil (une session par cookie, qui l'emporte) reçoit tout ;
    hors requête (`request` nul : un appel direct, dans un test), rien n'est retenu.
    🔒 `test_television_sondage.py`.
    """
    lu: JetonLu | None = getattr(request.state, "jeton_appareil", None) if request else None
    r = retenue(lu.portee, request.method, chemin_demande(request)) if lu else None
    return projeter(r, corps) if r else corps


def _sujet_de_l_appareil(
    request: Request,
    identifiants: HTTPAuthorizationCredentials | None,
    session: Session,
) -> Utilisateur:
    """Le compte derrière le jeton d'appareil ; sinon 403 : défaut fermé, si la table
    s'égarait (chaque portée a un compte pour sujet depuis la coupure de l'écran, #3183)."""
    sujet = _appareil_autorise(request, identifiants, session).sujet
    if not isinstance(sujet, Utilisateur):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Hors de la portée de cet appareil"
        )
    return sujet


def ecran_de_hall_coupe() -> None:
    """L'écran de hall est COUPÉ (#3183) : 401 à tout appelant, toujours.

    Ses routes de lecture restent au contrat tant qu'une app publiée les compile
    (`app/contrat/circulation`) ; elles ne servent plus rien. L'app TV en service y reçoit
    401, et revient à son écran d'appairage : la TV s'appaire désormais depuis un profil
    (portée « tv », `routers/televisions`). Aucun jeton n'est lu ici.
    """
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="L'écran de hall n'est plus servi — appairez la TV depuis votre profil.",
    )
