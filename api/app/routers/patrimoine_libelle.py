"""Comment se nomme une sélection de périmètres — `POST /perimetres/libelle` (#2633).

L'aperçu d'une saisie en cours : le formulaire ne compose plus le lieu, il le demande
(arbitrage du 11/11/2026). La règle est celle du lieu servi avec chaque contenu
(`perimetre_label`, `perimetre_badge`), dans la langue du lecteur : seul le repli d'un
nœud supprimé en dépend, le libellé de l'arbre restant tel qu'écrit (#3528).

Séparé de `patrimoine.py` le 14/12/2026 (#3528), qui passait les 500 lignes : la même
URL, le même préfixe, une notion à part — nommer, sans rien lire ni écrire de l'arbre.
"""

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.auth.deps import get_current_user
from app.models.core import Utilisateur
from app.schemas_communs import CorpsRecu
from app.utils.langue import langue_de_la_requete
from app.utils.perimetres.libelles import perimetre_badge
from app.utils.perimetres.servi import libelle_complet

router = APIRouter(prefix="/perimetres", tags=["perimetres"])


class LibellePerimetreEntree(CorpsRecu):
    """Une sélection de périmètres — celle d'une saisie en cours."""

    codes: list[str] = Field(default_factory=list, max_length=64)


class LibellePerimetre(BaseModel):
    #: Le lieu nommé, MÊME par défaut (`perimetre_label`) — vide sans code.
    libelle: str
    #: Le badge 🔹 : vide pour le périmètre par défaut (`perimetre_badge`).
    badge: str


@router.post("/libelle", response_model=LibellePerimetre)
def nommer_une_selection(
    corps: LibellePerimetreEntree,
    request: Request,
    _: Utilisateur = Depends(get_current_user),
):
    """Comment se nomme cette sélection — le lieu et son badge, dans la langue du lecteur."""
    langue = langue_de_la_requete(request)
    return LibellePerimetre(
        libelle=libelle_complet(corps.codes, langue), badge=perimetre_badge(corps.codes, langue)
    )
