"""Admin — les consignes de l'arrivant en anglais : relues, puis validées par le conseil (#3338).

À part d'`arrivants.py`, qui frôle le plafond de 500 lignes. La règle — ce qui est servi,
ce qui est périmé, ce que le produit pré-traduit — vit dans `utils/consignes_anglais`.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import Field, StringConstraints
from sqlmodel import Session

from app.auth.deps import require_cs_or_admin
from app.database import get_session
from app.models.core import Utilisateur
from app.schemas_communs import CorpsRecu
from app.utils.consignes_anglais import Anglais, enregistrer_anglais, lire_anglais
from app.utils.consignes_arrivant import Consigne

router = APIRouter()


class _AnglaisSaisi(CorpsRecu):
    """La version anglaise, rubrique par rubrique comme la française, et le geste."""

    consignes: list[Consigne] = Field(min_length=1, max_length=12)
    #  Rognée AVANT la longueur : des espaces seules sont refusées ici (422).
    accueil: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    #: Faux : enregistrée comme proposition, jamais servie. Vrai : validée, servie.
    valider: bool = False


@router.get("/consignes-arrivant/anglais", response_model=Anglais)
def get_consignes_anglais(
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Où en est l'anglais, le français en regard, et de quoi partir pour le relire."""
    return lire_anglais(session)


@router.put("/consignes-arrivant/anglais", response_model=Anglais)
def put_consignes_anglais(
    body: _AnglaisSaisi,
    session: Session = Depends(get_session),
    _: Utilisateur = Depends(require_cs_or_admin),
):
    """Enregistre la version anglaise du français d'aujourd'hui : proposée, ou validée."""
    return enregistrer_anglais(session, body.consignes, body.accueil, body.valider)
