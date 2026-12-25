"""L'adresse de retour de l'INSTALLATION : Google et Apple y rendent la personne (#3775).

Une seule adresse par installation (arbitré le 25/12/2026) : les fournisseurs en plafonnent
le nombre, et une installation commune sert autant de copropriétés qu'elle veut avec la même.
Elle vit sous `/plateforme/`, qui échappe à la résolution des copropriétés
(`contexte.PREFIXE_PLATEFORME`), et ne fait qu'une chose : renvoyer.

Ce qu'elle garantit :
- elle ne lit la base d'aucune copropriété et ne pose aucun cookie ;
- **la destination vient du registre**, jamais de la requête : l'état nomme la copropriété,
  son adresse se lit dans la déclaration. Un état inconnu mène à l'écran de connexion ;
- le code repart dans le FRAGMENT (`#`) : il n'entre dans aucun journal ni aucun `Referer` ;
- Apple revient par un POST venu d'un autre site : aucun cookie de session ne
  l'accompagne (`SameSite=Strict`), et il n'en faut pas. La page d'arrivée, elle, est
  du même site : c'est elle qui rapporte le code, avec le secret de l'onglet.
"""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import RedirectResponse

from app import contexte
from app.config import get_settings
from app.utils.limiter import LIMITE_LECTURE_PUBLIQUE, limiter

router = APIRouter(prefix="/plateforme/identites", tags=["auth"])

#: La page du site qui termine le geste (`front/src/routes/auth/retour-identite`).
PAGE_D_ARRIVEE = "/auth/retour-identite"
PAGE_DE_CONNEXION = "/auth/connexion"


def _renvoyer(etat: str, code: str) -> RedirectResponse:
    try:
        #  Au DERNIER point : le secret n'en contient pas, un identifiant le pourrait.
        copro = contexte.par_identifiant(etat.rpartition(".")[0])
    except contexte.HorsCopropriete:
        cible = get_settings().origin.rstrip("/") + PAGE_DE_CONNEXION
    else:
        #  Sans code : la personne a renoncé, ou le fournisseur a refusé. L'état repart
        #  quand même, l'écran dit la même chose dans les deux cas.
        fragment = urlencode({"etat": etat, "code": code} if code else {"etat": etat})
        cible = f"{copro.adresse.rstrip('/')}{PAGE_D_ARRIVEE}#{fragment}"
    #  303 : le POST d'Apple devient une simple visite.
    return RedirectResponse(cible, status_code=303)


@router.get("/retour", include_in_schema=False)
@limiter.limit(LIMITE_LECTURE_PUBLIQUE)
def retour(
    request: Request,
    state: str = Query(default="", max_length=200),
    code: str = Query(default="", max_length=4096),
) -> RedirectResponse:
    """Google : une navigation."""
    return _renvoyer(state, code)


@router.post("/retour", include_in_schema=False)
@limiter.limit(LIMITE_LECTURE_PUBLIQUE)
def retour_par_formulaire(
    request: Request,
    state: str = Form(default="", max_length=200),
    code: str = Form(default="", max_length=4096),
) -> RedirectResponse:
    """Apple : un formulaire posté, dès qu'on lui demande l'adresse de la personne."""
    return _renvoyer(state, code)
