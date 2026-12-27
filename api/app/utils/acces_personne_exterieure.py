"""La PERSONNE EXTÉRIEURE qui a en main un badge du lot (#3777, 20/12/2026).

## La demande

> « Pour ajouter un badge/vigik il est possible de raccrocher un propriétaire, un
>   artisan, ajouter un aidant (infirmier, proche, caractérisant par sa fonction et son
>   nom, voire tél ou email en optionnel) »

Un badge appartient au LOT (#1194) ; un compte peut l'avoir en main (`user_id`), un
prestataire du carnet le détenir seul (`acces_prestataire`). Il manquait la personne
SANS compte : l'infirmière, le fils, le plombier venu chez un résident. Le mot
« aidant » est déjà pris — le compte d'une délégation (`utils/glossaire`) : à l'écran,
« personne extérieure » (arbitré par Philippe le 20/12/2026).

## Les règles

| | |
|---|---|
| ce qui la rattache | le badge, qui RESTE au lot : il ouvre ce que le lot ouvre |
| ce qu'elle exclut | le prestataire, le compte « en main », la remise au locataire |
| qui la remet ou la reprend | le conseil, et les copropriétaires du lot (`auth/appartenance`) |
| qui la lit | les mêmes — jamais un constat, un journal, une cloche, une affaire ; après une vente, `visibility/personne_exterieure` |
| quand elle s'efface | à la reprise, à la suppression du badge, et dès que le badge change de mains |

🔒 **Une fiche par badge.** Elle naît à la remise et meurt avec elle : aucune fiche ne
survit à un badge qui ne la désigne plus — la conservation est la durée de la remise
(`standards/14` §1 : une durée sans purge est fictive).

🔒 **Le changement de mains l'efface, quel que soit le chemin** : l'import, le bail, la
correction du conseil écrivent `user_id`, `lot_id`, `chez_locataire` ou `prestataire_id`
en sept endroits. Plutôt que d'y semer sept appels, une garde au flush (`models/acces._avant_flush`,
comme `inscription/plafond`) délie la personne de tout badge qui passe à quelqu'un
d'autre ; posée avec le modèle, elle vaut pour toute session, tâches et tests compris. La remise au locataire d'un lot loué la saute d'abord (`rattachement_locataire`) :
la personne extérieure a le badge en main, pas le lot.
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session

from app.utils.verification_adresse import forme_adresse_valide
from app.models.acces import (
    COURRIEL_MAX,
    FONCTION_MAX,
    NOM_PERSONNE_MAX,
    TELEPHONE_MAX,
    PersonneExterieure,
    StatutAcces,
)
from app.models.core import Utilisateur
from app.schemas_communs import CorpsRecu
from app.utils.langue import LANGUES
from app.utils.messages_api import texte
from app.utils.visibility import lecteur_des_fiches


class PersonneExterieureBody(CorpsRecu):
    """Ce qu'on saisit : sa fonction et son nom ; un téléphone, un courriel s'il le faut."""

    fonction: str = Field(min_length=1, max_length=FONCTION_MAX)
    nom: str = Field(min_length=1, max_length=NOM_PERSONNE_MAX)
    telephone: Optional[str] = Field(default=None, max_length=TELEPHONE_MAX)
    courriel: Optional[str] = Field(default=None, max_length=COURRIEL_MAX)

    @field_validator("fonction", "nom", mode="before")
    @classmethod
    def _sans_blancs(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("telephone", "courriel", mode="before")
    @classmethod
    def _vide_vaut_rien(cls, v):
        #  Un champ facultatif vidé à l'écran arrive en chaîne vide : il ne dit rien.
        return (v.strip() or None) if isinstance(v, str) else v

    @field_validator("courriel")
    @classmethod
    def _forme_d_adresse(cls, v):
        #  La forme seule, comme partout (`verification_adresse`) : personne n'écrit à
        #  cette adresse depuis l'application, elle sert au conseil et au résident.
        if v is not None and not forme_adresse_valide(v):
            raise ValueError("adresse électronique invalide")
        return v


class PersonneExterieureOut(BaseModel):
    """La personne telle que le conseil et les copropriétaires du lot la lisent."""

    id: int
    fonction: str
    nom: str
    telephone: Optional[str] = None
    courriel: Optional[str] = None
    #: Le lecteur ne lit pas cette fiche (`visibility/personne_exterieure`) : `fonction` et
    #: `nom` portent un libellé neutre, que ni l'écran ni l'app ne reprend dans la saisie.
    masquee: bool = False


#: Ce que lit, à la place de la fonction et du nom, qui n'a pas à les lire (#4181). Servi dans
#: les deux champs existants : les apps en circulation le montrent sans le savoir.
FONCTION_TUE = "Confié avant la vente"
NOM_TU = "nom connu du conseil syndical"


def _lire(personne: PersonneExterieure) -> PersonneExterieureOut:
    return PersonneExterieureOut.model_validate(personne, from_attributes=True)


def _taire(personne: PersonneExterieure, langue: str) -> PersonneExterieureOut:
    return PersonneExterieureOut(
        id=personne.id,
        fonction=texte(FONCTION_TUE, langue),
        nom=texte(NOM_TU, langue),
        masquee=True,
    )


def exiger_remissible(objet) -> None:
    """Le badge peut-il être remis à une personne extérieure ? — 422 sinon."""
    if objet.prestataire_id:
        raise HTTPException(422, "Un badge de prestataire n'est remis à personne d'autre")
    if not objet.lot_id:
        raise HTTPException(422, "Un badge remis à une personne extérieure reste à un lot")
    if objet.chez_locataire:
        raise HTTPException(422, "Ce badge est chez le locataire : le reprendre d'abord")
    if objet.statut == StatutAcces.perdu:
        raise HTTPException(422, "Un badge perdu n'est en main de personne")


def exiger_seule_main(
    personne: Optional[PersonneExterieureBody],
    porteur_id: Optional[int],
    prestataire_id: Optional[int],
) -> None:
    """Une saisie qui remet le badge à une personne ET à un compte ou un prestataire."""
    if personne and (porteur_id or prestataire_id):
        raise HTTPException(
            422, "Une personne extérieure a le badge en main : ni porteur ni prestataire"
        )


def remettre(
    session: Session, objet, donnees: PersonneExterieureBody, auteur: Utilisateur
) -> PersonneExterieure:
    """Remet le badge à cette personne — ou corrige la fiche de celle qui l'a déjà.

    Qui ne lit pas la fiche en place n'en corrige rien : la sienne la remplace, et il la lit.
    Le compte qui l'avait en main la lui laisse : une main à la fois. Ne committe pas.
    """
    exiger_remissible(objet)
    personne = (
        session.get(PersonneExterieure, objet.personne_exterieure_id)
        if objet.personne_exterieure_id
        else None
    )
    if personne and not lecteur_des_fiches(session, auteur)(objet.lot_id, personne):
        _exiger_saisie_a_soi(donnees)
        reprendre(session, objet)
        session.flush()
        personne = None
    if personne is None:
        personne = PersonneExterieure(**donnees.model_dump())
        session.add(personne)
        session.flush()
    else:
        for champ, valeur in donnees.model_dump().items():
            setattr(personne, champ, valeur)
        session.add(personne)
    objet.user_id = None
    objet.personne_exterieure_id = personne.id
    session.add(objet)
    return personne


def _exiger_saisie_a_soi(donnees: PersonneExterieureBody) -> None:
    """Une app qui ignore `masquee` (Android 0.8.378 et 0.8.400) préremplit la saisie du libellé
    neutre et renvoie les quatre champs : il ne s'enregistre pas comme le nom de quelqu'un."""
    neutres = {texte(t, langue).lower() for t in (FONCTION_TUE, NOM_TU) for langue in LANGUES}
    if neutres & {donnees.fonction.lower(), donnees.nom.lower()}:
        raise HTTPException(
            422,
            "Remplacez la fonction et le nom affichés par ceux de la personne à qui vous confiez le badge",
        )


def reprendre(session: Session, objet) -> bool:
    """La personne rend le badge : sa fiche s'efface. Rend `False` s'il n'y en avait pas."""
    if not objet.personne_exterieure_id:
        return False
    personne = session.get(PersonneExterieure, objet.personne_exterieure_id)
    objet.personne_exterieure_id = None
    session.add(objet)
    if personne is not None:
        session.delete(personne)
    return True


def corriger_personne(
    session: Session,
    objet,
    personne: Optional[PersonneExterieureBody],
    sans: bool,
    auteur: Utilisateur,
) -> None:
    """La saisie du parc (création et correction) : la confier, ou la reprendre (`sans`).

    Après le lot et le statut, que la remise lit (`exiger_remissible`)."""
    if personne:
        remettre(session, objet, personne, auteur)
    elif sans:
        reprendre(session, objet)


def personnes_des(
    session: Session, objets, lecteur: Optional[Utilisateur], langue: str
) -> dict[int, PersonneExterieureOut]:
    """`{id du badge: sa personne extérieure}` pour ces badges, telle que CE lecteur la lit —
    lues une fois (#1838)."""
    from app.utils.recuperer import precharger

    ids = {o.personne_exterieure_id for o in objets if o.personne_exterieure_id}
    if not ids:
        return {}
    fiches = {p.id: p for p in precharger(session, PersonneExterieure, ids)}
    lit = lecteur_des_fiches(session, lecteur)
    return {
        o.id: _lire(p) if lit(o.lot_id, p) else _taire(p, langue)
        for o in objets
        if (p := fiches.get(o.personne_exterieure_id))
    }


__all__ = [
    "PersonneExterieureBody",
    "PersonneExterieureOut",
    "corriger_personne",
    "exiger_remissible",
    "exiger_seule_main",
    "personnes_des",
    "remettre",
    "reprendre",
]
