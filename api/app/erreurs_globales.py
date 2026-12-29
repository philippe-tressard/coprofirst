"""Les gestionnaires d'erreurs de l'application entière.

Extraits de `main.py` le 13/10/2026 (#1901) : le fichier atteignait le plafond de
500 lignes (`scripts/poste/scripts-ci-modularite.sh`), et le lot du mode démo devait
y brancher une garde. Le comportement est inchangé.

Le troisième, `erreur_http` (#3297), rend chaque refus (`HTTPException`) dans la langue
de la réponse, avec son `code` : le catalogue est `utils/messages_api`, la langue
`utils/langue.langue_de_la_requete`. En français, le `detail` est celui d'aujourd'hui.

Le quatrième, `erreur_validation`, juge le DROIT avant un corps illisible (#3559) : FastAPI
décode le corps JSON avant de résoudre les dépendances, et répondait 422 même à un anonyme.
Il résout alors les dépendances que la route DÉCLARE (`_refus_des_dependances`) — les mêmes,
dans le même ordre : aucune règle d'autorisation n'est écrite ici (`security-audit` §11) —
et rend leur refus, 401 ou 403 ; sans refus, le 422 d'origine.

🔒 Le journal d'une panne dit le GABARIT de la route (`app/route_servie`), jamais le chemin
reçu : une adresse peut porter un jeton (#3900).
"""

from __future__ import annotations

import json
import logging
import traceback
from contextlib import AsyncExitStack
from typing import Any

from fastapi import FastAPI, Request
from fastapi.dependencies.utils import solve_dependencies
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import (
    RequestValidationError,
    ResponseValidationError,
    StarletteHTTPException,
)
from fastapi.responses import JSONResponse
from fastapi.utils import is_body_allowed_for_status_code
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import OperationalError

from app import contexte, erreurs_validation
from app.route_servie import gabarit, route_effective
from app.utils import langue, messages_api

_logger = logging.getLogger("hostachy.api")


def erreur_de_base(request: Request, exc: OperationalError):
    """Serveur de base injoignable, connexion coupée → 503 avec log structuré.
    Le pool est purgé ici pour que la prochaine requête reparte sur une connexion saine.
    """

    contexte.moteur().dispose()
    _logger.error(
        "DB OperationalError sur %s %s — pool purgé : %s",
        request.method,
        gabarit(request.scope),
        exc,
    )
    return JSONResponse(
        status_code=503,
        content=_phrase(
            request, "Base de données temporairement indisponible. Veuillez réessayer."
        ),
    )


def erreur_non_geree(request: Request, exc: Exception):
    """Filet de sécurité : toute exception non gérée → 500 loggué, jamais de crash silencieux.

    Synchrone (#3427) : Starlette l'exécute dans son pool de fils, où l'exception en
    cours n'existe pas — la trace se lit sur `exc`, jamais par `format_exc()`.
    """
    _logger.error(
        "Exception non gérée sur %s %s :\n%s",
        request.method,
        gabarit(request.scope),
        "".join(traceback.format_exception(exc)),
    )
    return JSONResponse(
        status_code=500,
        content=_phrase(request, "Erreur interne du serveur."),
    )


#: Le refus d'une limite de débit (`utils/limiter`), quelle que soit la limite.
TROP_DE_REQUETES = "Trop de demandes d'affilée : patientez quelques minutes, puis réessayez."


def trop_de_requetes(request: Request, exc: RateLimitExceeded):
    """Le 429 de slowapi, avec la phrase que lit la personne : le sien n'a qu'une clé
    `error`, en anglais, qu'aucun client n'affiche. Elle reste, avec ses en-têtes."""
    d_origine = _rate_limit_exceeded_handler(request, exc)
    corps = {**json.loads(d_origine.body), **_phrase(request, TROP_DE_REQUETES)}
    entetes = {
        c: v for c, v in d_origine.headers.items() if c not in ("content-length", "content-type")
    }
    return JSONResponse(corps, status_code=d_origine.status_code, headers=entetes)


def _phrase(request: Request, phrase: str) -> dict[str, Any]:
    texte, code = messages_api.traduire(phrase, langue.langue_de_la_requete(request))
    return {"detail": texte, **({"code": code} if code else {})}


def corps_du_refus(exc: StarletteHTTPException, langue_: str) -> dict[str, Any]:
    """Le corps JSON d'un refus : `{"detail", "code"}` pour une phrase du catalogue.

    Le `detail` reste une PHRASE (les apps en circulation ne lisent qu'elle, `standards/09`
    §8 règle 4) ; un objet `{"code", "message", …}` garde sa forme, son `message` traduit ;
    tout le reste — une phrase inconnue, la liste d'un 422 — passe tel quel, sans `code`.
    """
    detail = exc.detail
    if isinstance(detail, str):
        texte, code = messages_api.traduire(detail, langue_)
        return {"detail": texte, **({"code": code} if code else {})}
    if isinstance(detail, dict) and isinstance(detail.get("message"), str):
        texte, _ = messages_api.traduire(detail["message"], langue_)
        return {"detail": {**detail, "message": texte}}
    return {"detail": detail}


async def erreur_http(request: Request, exc: StarletteHTTPException):
    """Un refus de l'API, dans la langue de la réponse (#3297) ; sinon celui de FastAPI."""
    if not is_body_allowed_for_status_code(exc.status_code):
        return await http_exception_handler(request, exc)
    return JSONResponse(
        corps_du_refus(exc, langue.langue_de_la_requete(request)),
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
    )


#: Le préfixe que Pydantic pose devant le message d'un `ValueError` levé par un validateur.
PREFIXE_VALEUR = "Value error, "

#: Le refus d'un texte plus long que sa borne (`schemas_communs.CorpsRecu`, `TexteCourt`).
TEXTE_TROP_LONG = "Texte trop long : {maximum} caractères au maximum."


def _texte_trop_long(erreur: dict, langue_: str) -> dict:
    """La phrase que lit la personne, au lieu de celle de Pydantic, qui est en anglais — et
    sans le texte refusé, que le 422 lui renverrait en entier."""
    maximum = (erreur.get("ctx") or {}).get("max_length")
    phrase, _ = messages_api.traduire(TEXTE_TROP_LONG.format(maximum=maximum), langue_)
    return {**{c: v for c, v in erreur.items() if c != "input"}, "msg": phrase}


def erreurs_traduites(erreurs: list[dict], langue_: str) -> list[dict]:
    """PURE. Les erreurs d'un 422, le message de chaque `ValueError` dans la langue (#3307).

    Seuls les messages des validateurs du code se traduisent — ceux que le catalogue
    connaît ; ceux de Pydantic (`missing`, `int_parsing`…) passent tels quels, sauf le
    texte trop long, que la personne a écrit et peut raccourcir.
    Un `assert` dans un validateur (`assertion_error`) n'est pas traduit : aucun n'en
    porte, et un message s'y lève par `ValueError`.
    """
    rendues = []
    for erreur in erreurs:
        message = erreur.get("msg")
        if erreur.get("type") == "string_too_long":
            erreur = _texte_trop_long(erreur, langue_)
        elif erreur.get("type") == "value_error" and isinstance(message, str):
            if message.startswith(PREFIXE_VALEUR):
                phrase, _ = messages_api.traduire(message.removeprefix(PREFIXE_VALEUR), langue_)
                erreur = {**erreur, "msg": PREFIXE_VALEUR + phrase}
        rendues.append(erreur)
    return rendues


async def _refus_des_dependances(request: Request) -> StarletteHTTPException | None:
    """Le refus que les dépendances DÉCLARÉES par la route lèvent, sans le corps (#3559).

    FastAPI les résout après le corps : un corps illisible les court-circuitait. On les
    résout ici, sans corps — un paramètre de corps n'y rend qu'une erreur, ignorée —, dans
    une pile qui les referme ; la fonction de la route ne s'exécute jamais.
    """
    route = route_effective(request.scope)
    if not hasattr(route, "dependant"):
        return None
    async with AsyncExitStack() as pile:
        try:
            await solve_dependencies(
                request=request,
                dependant=route.dependant,
                body=None,
                dependency_overrides_provider=route.dependency_overrides_provider,
                async_exit_stack=pile,
                embed_body_fields=route._embed_body_fields,
            )
        except StarletteHTTPException as refus:
            return refus
    return None


async def erreur_validation(request: Request, exc: RequestValidationError):
    """Un refus de validation (422), ses messages dans la langue de la réponse (#3307).

    En français, c'est le gestionnaire de FastAPI, à l'octet, sauf un texte trop long ;
    ailleurs, la même forme (`{"detail": [...]}`), chaque message de validateur traduit. Un corps illisible
    (`json_invalid`) cède d'abord au refus des dépendances de la route (#3559).
    """
    if any(e.get("type") == "json_invalid" for e in exc.errors()):
        refus = await _refus_des_dependances(request)
        if refus is not None:
            return await erreur_http(request, refus)
    langue_ = langue.langue_de_la_requete(request)
    trop_long = any(e.get("type") == "string_too_long" for e in exc.errors())
    if langue_ == langue.LANGUE_PAR_DEFAUT and not trop_long:
        return await request_validation_exception_handler(request, exc)
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(erreurs_traduites(list(exc.errors()), langue_))},
    )


def reponse_non_conforme(request: Request, exc: ResponseValidationError):
    """Une réponse que son schéma refuse : la même panne qu'avant (500 et sa trace), sans
    les valeurs de la réponse — la trace, et celle qu'uvicorn écrit ensuite, les citaient."""
    erreurs_validation.sans_valeur(exc.errors())
    raise exc


def installer(app: FastAPI) -> None:
    """Branche les gestionnaires sur `app`."""
    app.add_exception_handler(StarletteHTTPException, erreur_http)
    app.add_exception_handler(RequestValidationError, erreur_validation)
    app.add_exception_handler(ResponseValidationError, reponse_non_conforme)
    app.add_exception_handler(OperationalError, erreur_de_base)
    app.add_exception_handler(Exception, erreur_non_geree)
