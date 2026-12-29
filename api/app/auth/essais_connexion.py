"""Les essais de mot de passe ratés sur une adresse, comptés par RÉSEAU.

`LIMITE_SECRET_EPROUVE` borne ce qu'un visiteur essaie par minute, toutes adresses réunies ;
ici, ce qu'il essaie contre UNE adresse dans l'heure.

🔴 **Jamais un verrou du compte.** Les essais se comptent par réseau : ceux d'un inconnu ne
ferment rien à la personne visée, qui entre depuis le sien. Un plafond commun à tous les
réseaux la bloquerait, faute de savoir la reconnaître.

**Rien ne dit si le compte existe** : une adresse sans compte se compte de la même façon, et
reçoit le même refus. Le compte se tient en mémoire, une heure, sous l'empreinte de
l'adresse ; seuls les ÉCHECS comptent. 🔒 `tests/test_essais_connexion.py`.
"""

from __future__ import annotations

from fastapi import HTTPException, Request

from app import contexte
from app.auth.adresse_compte import normaliser_adresse
from app.auth.empreinte_jeton import empreinte
from app.utils.limiter import (
    LIMITE_ESSAIS_PAR_ADRESSE,
    compter,
    il_en_reste,
    oublier,
    visiteur,
)

TROP_D_ESSAIS = (
    "Trop d'essais pour cette adresse : patientez une heure, ou passez par « Mot de passe oublié »."
)


def _cles(request: Request, adresse: str) -> tuple[str, ...]:
    return (
        "essais_connexion",
        contexte.courante().identifiant,
        empreinte(normaliser_adresse(adresse)),
        visiteur(request),
    )


def exiger_des_essais(request: Request, adresse: str) -> None:
    """Refuse (429) AVANT d'éprouver le mot de passe quand ce réseau a épuisé ses essais."""
    if not il_en_reste(LIMITE_ESSAIS_PAR_ADRESSE, *_cles(request, adresse)):
        raise HTTPException(429, TROP_D_ESSAIS)


def compter_un_echec(request: Request, adresse: str) -> None:
    compter(LIMITE_ESSAIS_PAR_ADRESSE, *_cles(request, adresse))


def oublier_les_echecs(request: Request, adresse: str) -> None:
    """Le lien reçu par courriel vient de poser un mot de passe : la boîte est prouvée, et ce
    réseau peut s'en servir tout de suite — c'est ce que dit `TROP_D_ESSAIS`."""
    oublier(LIMITE_ESSAIS_PAR_ADRESSE, *_cles(request, adresse))
