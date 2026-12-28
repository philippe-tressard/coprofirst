"""Les schémas d'entrée de l'inscription et de la connexion.

Sortis de `app/schemas.py` (#1566) : un seul routeur s'en sert — `routers/auth.py`
— et une règle du dépôt veut qu'un schéma propre à un seul routeur vive à côté
de lui. `UserRead`, lui, reste dans `schemas.py` : plusieurs routeurs le rendent.
"""

from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.auth.adresse_compte import normaliser_adresse
from app.models.core import StatutUtilisateur
from app.schemas_arrivee import ArriveeSaisie
from app.schemas_communs import CorpsRecu, TexteCourt, nom_de_personne, nom_en_majuscules


class IdentitePresentee(CorpsRecu):
    """L'identité Google ou Apple prouvée juste avant (`auth/identites_externes`, #3775)."""

    jeton: str = Field(max_length=100)
    navigateur: str = Field(max_length=100)


class UserCreate(CorpsRecu):
    nom: TexteCourt
    prenom: TexteCourt
    email: TexteCourt
    telephone: Optional[TexteCourt] = None
    societe: Optional[TexteCourt] = None
    fonction: Optional[TexteCourt] = None
    #  Absent quand `identite_externe` en tient lieu (#3775) ; exigé sinon par la route.
    password: Optional[str] = None
    identite_externe: Optional[IdentitePresentee] = None
    statut: StatutUtilisateur = StatutUtilisateur.copropriétaire_résident
    consentement_rgpd: bool
    batiment_id: Optional[int] = None
    #  Facultatif : personne n'a à donner son étage pour créer un compte.
    etage: Optional[int] = None
    nom_proprietaire: Optional[TexteCourt] = None
    nom_aide: Optional[TexteCourt] = None
    prenom_aide: Optional[TexteCourt] = None
    #: Le bloc facultatif d'un locataire ou d'un copropriétaire (#4130).
    arrivee: Optional[ArriveeSaisie] = None

    @field_validator("email", mode="before")
    @classmethod
    def lowercase_email(cls, v: str | None) -> str | None:
        return normaliser_adresse(v) if v else v

    @field_validator("nom", "nom_aide", "nom_proprietaire", mode="before")
    @classmethod
    def uppercase_nom(cls, v: str | None) -> str | None:
        return nom_en_majuscules(v)

    @field_validator("prenom", "prenom_aide", mode="before")
    @classmethod
    def titlecase_prenom(cls, v: str | None) -> str | None:
        return v.strip().title() if v else v

    @field_validator("nom", "prenom", "nom_aide", "prenom_aide")
    @classmethod
    def sans_adresse(cls, v: str | None) -> str | None:
        return nom_de_personne(v)


class LoginRequest(CorpsRecu):
    email: TexteCourt
    password: str

    @field_validator("email", mode="before")
    @classmethod
    def lowercase_email(cls, v: str) -> str:
        return normaliser_adresse(v)


class BatimentPublic(BaseModel):
    """Un bâtiment de la liste PUBLIQUE de l'inscription (`GET /auth/batiments`).

    🔒 Le numéro seul, avec son identifiant : c'est tout ce que le formulaire
    d'inscription lit, sur le site comme dans l'app iOS (#2506). La route rendait
    la ligne entière — nombre d'étages, de caves, spécificités — à qui que ce
    soit, sans session, alors que le contrat la déclarait `{}`.
    """

    id: int
    numero: str

    class Config:
        from_attributes = True
