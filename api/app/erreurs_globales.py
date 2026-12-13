"""Les gestionnaires d'erreurs de l'application entière.

Extraits de `main.py` le 13/10/2026 (#1901) : le fichier atteignait le plafond de
500 lignes (`scripts/poste/scripts-ci-modularite.sh`), et le lot du mode démo devait
y brancher une garde. Le comportement est inchangé.

Le troisième, `erreur_http` (#3297), rend chaque refus (`HTTPException`) dans la langue
de la réponse, avec son `code` : le catalogue est `utils/messages_api`, la langue
`utils/langue.langue_de_la_requete`. En français, le `detail` est celui d'aujourd'hui.
"""

from __future__ import annotations

import logging
import traceback

from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError, StarletteHTTPException
from fastapi.responses import JSONResponse
from fastapi.utils import is_body_allowed_for_status_code
from sqlalchemy.exc import OperationalError

from app import contexte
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
        request.url.path,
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
        request.url.path,
        "".join(traceback.format_exception(exc)),
    )
    return JSONResponse(
        status_code=500,
        content=_phrase(request, "Erreur interne du serveur."),
    )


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


def erreurs_traduites(erreurs: list[dict], langue_: str) -> list[dict]:
    """PURE. Les erreurs d'un 422, le message de chaque `ValueError` dans la langue (#3307).

    Seuls les messages des validateurs du code se traduisent — ceux que le catalogue
    connaît ; ceux de Pydantic (`missing`, `string_too_long`…) passent tels quels.
    Un `assert` dans un validateur (`assertion_error`) n'est pas traduit : aucun n'en
    porte, et un message s'y lève par `ValueError`.
    """
    rendues = []
    for erreur in erreurs:
        message = erreur.get("msg")
        if erreur.get("type") == "value_error" and isinstance(message, str):
            if message.startswith(PREFIXE_VALEUR):
                phrase, _ = messages_api.traduire(message.removeprefix(PREFIXE_VALEUR), langue_)
                erreur = {**erreur, "msg": PREFIXE_VALEUR + phrase}
        rendues.append(erreur)
    return rendues


async def erreur_validation(request: Request, exc: RequestValidationError):
    """Un refus de validation (422), ses messages dans la langue de la réponse (#3307).

    En français, c'est le gestionnaire de FastAPI, à l'octet ; ailleurs, la même forme
    (`{"detail": [...]}`), chaque message de validateur traduit.
    """
    langue_ = langue.langue_de_la_requete(request)
    if langue_ == langue.LANGUE_PAR_DEFAUT:
        return await request_validation_exception_handler(request, exc)
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(erreurs_traduites(list(exc.errors()), langue_))},
    )


def installer(app: FastAPI) -> None:
    """Branche les gestionnaires sur `app`."""
    app.add_exception_handler(StarletteHTTPException, erreur_http)
    app.add_exception_handler(RequestValidationError, erreur_validation)
    app.add_exception_handler(OperationalError, erreur_de_base)
    app.add_exception_handler(Exception, erreur_non_geree)
