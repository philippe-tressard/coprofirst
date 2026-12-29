"""Le manuel utilisateur en PDF (#651).

Une seule route, et un choix à expliquer : **elle est publique**, comme
`/manuel-utilisateur.html` que le front sert déjà sans authentification. Un
manuel qui explique comment se servir du site doit pouvoir être lu avant de
savoir s'en servir — et il ne contient aucune donnée : ni nom, ni adresse, ni
contenu de la copropriété, seulement la description des écrans.

⚠️ Le PDF ne réécrit rien : il met en page le manuel **tel qu'il est servi**.
Voir `utils/manuel_pdf` pour le pourquoi.

Le manuel a deux langues (#3339) : `?langue=en` compose l'anglais — c'est ce que le
manuel anglais et l'interface en anglais demandent. Sans paramètre, la langue de la
requête (le choix du compte, sinon l'appareil).
"""

from __future__ import annotations

from app.utils.limiter import LIMITE_RENDU_PDF, limiter
from app.utils import horloge

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session

from app.database import get_session
from app.utils.manuel_pdf import ManuelIndisponible, generer_manuel_pdf, identite_du_manuel
from app.utils.en_tete_fichier import en_tete_fichier
from app.utils.langue import LANGUES, langue_de_la_requete

router = APIRouter(prefix="/manuel", tags=["manuel"])

#: Le nom du fichier téléchargé, dans la langue du manuel.
NOM_DU_FICHIER = {"fr": "manuel-utilisateur", "en": "user-manual"}


@router.get("/pdf")
@limiter.limit(LIMITE_RENDU_PDF)
def manuel_pdf(
    request: Request, langue: str | None = None, session: Session = Depends(get_session)
):
    """Le manuel complet, avec page de garde, sommaire et mentions, dans sa langue."""
    langue = langue if langue in LANGUES else langue_de_la_requete(request)
    identite = identite_du_manuel(session)
    site_nom = identite["site_nom"]
    #  Rien de plus à lire : la connexion se rend, un manuel à recomposer prend vingt secondes
    #  et ses lecteurs s'attendent l'un l'autre (`manuel_pdf`).
    session.rollback()

    try:
        pdf = generer_manuel_pdf(**identite, langue=langue)
    except ManuelIndisponible as exc:
        #  🔴 502 et non 500 : la panne est CHEZ LE VOISIN, pas ici. Le message
        #  le dit, parce qu'un « erreur interne » enverrait chercher le défaut
        #  au mauvais endroit — la leçon du 26/07/2026 sur la panne de chemin
        #  confondue avec la panne d'un nœud.
        raise HTTPException(502, f"Manuel indisponible : {exc}") from exc

    nom = f"{NOM_DU_FICHIER[langue]}-{site_nom.lower().replace(' ', '-')}-{horloge.aujourd_hui():%Y-%m-%d}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers=en_tete_fichier(nom, mode="inline"),
    )
