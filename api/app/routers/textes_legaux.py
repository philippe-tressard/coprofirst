"""Les textes légaux de la copropriété servie : leur rendu public, leur source, leur relecture (#2065).

À part de `config.py`, à 500 lignes ; même préfixe `/config`, comme `config_services`.

| Route | Qui | Ce qu'elle rend |
|---|---|---|
| `GET /config/legal` | tout visiteur | les deux textes en français, **champs remplis** de l'identité de la copropriété |
| `GET /config/legal/{cle}` | tout visiteur | un texte dans la langue de l'interface si sa traduction est publiée, sinon en français, et l'avis qui le dit (#3303) |
| `GET /config/textes-legaux` | l'administrateur | les textes **source**, les champs et leur valeur, le constat |
| `POST /config/textes-legaux/relecture` | l'administrateur | le geste « J'ai relu ces textes » |

🔴 L'écran d'édition lit la SOURCE, jamais le rendu : un texte rendu, enregistré,
figerait les noms d'aujourd'hui à la place de ses champs.
"""

from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlmodel import Session

from app.auth.deps import require_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.utils import langue
from app.utils.config_site import config_site
from app.utils.recuperer import present_ou_404
from app.utils.textes_legaux import relecture
from app.utils.textes_legaux.publication import TexteLegalServi, texte_servi
from app.utils.textes_legaux.champs import CHAMPS, rendre, valeur
from app.utils.textes_legaux.identite import CLE_CONTACT, identite_legale

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/legal", response_model=Dict[str, str])
def textes_publics(session: Session = Depends(get_session)):
    """Les deux pages légales en français, la version qui fait foi — telles que les
    apps les lisent. Un texte absent de la base est le gabarit du produit : ses champs
    se remplissent tout autant."""
    identite = identite_legale(session)
    return {
        cle: rendre(texte, identite) for cle, texte in relecture.textes_sources(session).items()
    }


@router.get("/legal/{cle}", response_model=TexteLegalServi)
def texte_public(
    cle: str,
    request: Request,
    response: Response,
    demande: Optional[str] = Query(None, alias="langue"),
    session: Session = Depends(get_session),
):
    """Une page légale dans la langue de son lecteur — si sa traduction est publiée — et
    ce que l'interface en dit. `?langue=` porte la langue de l'interface, que le client
    connaît (`GET /langue`) ; sans elle, celle du navigateur. `?langue=fr` demande donc
    la version qui fait foi. Une langue non admise est ignorée, jamais refusée : un lien
    mal formé ne doit pas vider une page légale. Aucun compte n'est lu."""
    present_ou_404(relecture.TEXTES.get(cle), "Texte légal introuvable")
    lue = (
        demande
        if demande in langue.LANGUES
        else langue.langue_de_l_appareil(request.headers.get("accept-language"))
    )
    servi = texte_servi(session, cle, lue)
    #  La réponse change avec l'en-tête : aucun cache partagé ne la garde.
    response.headers["Vary"] = "Accept-Language"
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Content-Language"] = servi.langue
    return servi


@router.get("/textes-legaux")
def textes_sources(
    user: Utilisateur = Depends(require_admin),
    session: Session = Depends(get_session),
):
    """Ce que l'onglet « Pages légales » édite et ce qu'il signale."""
    identite = identite_legale(session)
    return {
        "textes": relecture.textes_sources(session),
        "champs": [
            {"nom": c.nom, "libelle": c.libelle, "ou": c.ou, "valeur": valeur(identite, c.nom)}
            for c in CHAMPS
        ],
        "contact": config_site(session, CLE_CONTACT).get(CLE_CONTACT) or "",
        "etat": relecture.en_dict(relecture.etat(session)),
    }


@router.post("/textes-legaux/relecture")
def declarer_relus(
    user: Utilisateur = Depends(require_admin),
    session: Session = Depends(get_session),
):
    """L'administrateur déclare avoir relu les deux textes tels qu'ils sont enregistrés."""
    try:
        return relecture.en_dict(relecture.declarer_relus(session, user))
    except relecture.TexteIncomplet as e:
        raise HTTPException(409, str(e)) from e
