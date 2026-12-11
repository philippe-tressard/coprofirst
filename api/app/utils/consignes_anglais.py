"""Les consignes de l'arrivant en anglais : proposées, validées par le conseil (#3338).

## La décision (Philippe, 10/12/2026)

Le contenu saisi par la copropriété reste dans sa langue (#3291), sauf les consignes de
l'arrivant : un document important, « pré-traduit, le CS corrige ».

- **Le gabarit du produit** se traduit, comme tout texte fourni par le produit
  (`seed/consignes_arrivant.GABARIT_EN`) : tant que la résidence le garde, le lecteur
  anglais le lit, sans validation.
- **Le texte de la résidence** n'est servi en anglais qu'une fois VALIDÉ par le conseil
  (`ETAT_VALIDEE`). Une version PROPOSÉE ne sort jamais de l'écran du conseil ; sans
  version validée, le lecteur anglais lit le français.
- **Le français change après la validation** : la version anglaise est PÉRIMÉE, et l'écran
  du conseil le dit. Elle reste servie — le ticket demande de la signaler, pas de la
  retirer — et rien ne la retraduit sans lui.

## Aucun service de traduction

Le texte de la copropriété ne quitte pas le serveur (`standards/03`, `standards/14`) : les
fournisseurs de l'assistant (`llm_*`) sont des tiers, écartés ici. La pré-traduction du
produit est un RÉEMPLOI (`brouillon`) : un titre ou un texte identique à celui du gabarit
reprend sa traduction ; identique à celui que la version enregistrée traduisait, il reprend
cette traduction-là. Le reste arrive vide, le français en regard, pour le conseil.

## Une version pour les deux textes

La phrase d'accueil et les rubriques se valident ENSEMBLE : la fiche les imprime ensemble,
et le conseil relit une page, pas deux. La version garde le français qu'elle traduit
(`source`) : c'est ce qui dit « périmée » — un drapeau tenu à chaque enregistrement du
français se perdrait au premier client qui l'oublie — et ce qui permet le réemploi.

Du TEXTE, comme le français : la fiche l'échappe (`utils/consignes_arrivant`).
"""

from __future__ import annotations

import json
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError, computed_field
from sqlmodel import Session

from app.models.core import ConfigSite
from app.seed.consignes_arrivant import ACCUEIL_GABARIT, ACCUEIL_GABARIT_EN, GABARIT, GABARIT_EN
from app.utils.config_site import ecrire_cle
from app.utils.consignes_arrivant import Consigne, Consignes, Rendu, lire_consignes, rendu_de
from app.utils.langue import LANGUE_PAR_DEFAUT

#: La clé de `ConfigSite` qui porte la version anglaise, son état et le français traduit.
CLE_ANGLAIS = "consignes_arrivant_anglais"

ETAT_PROPOSEE = "proposee"
ETAT_VALIDEE = "validee"

#: Ce que dit l'écran du conseil : le gabarit traduit (servi), rien (le français est
#: servi), une proposition à relire (le français est servi), une version validée (servie).
EtatAnglais = Literal["modele", "aucune", "proposee", "validee"]


class Francais(BaseModel):
    """Le français qu'une version anglaise traduit : ce qui la dit périmée."""

    consignes: list[Consigne]
    accueil: str


class VersionAnglaise(BaseModel):
    """Ce que garde la clé : la traduction, son état, et le français traduit."""

    consignes: list[Consigne] = Field(min_length=1, max_length=12)
    accueil: str = Field(min_length=1, max_length=1000)
    etat: Literal["proposee", "validee"]
    source: Francais


class RubriqueBrouillon(BaseModel):
    """Une rubrique à relire : vide là où le produit n'a rien à proposer."""

    titre: str = ""
    contenu: str = ""


class Anglais(BaseModel):
    """L'écran du conseil : où en est l'anglais, et de quoi partir pour le relire."""

    etat: EtatAnglais
    #: Vrai quand le français a changé depuis la traduction enregistrée.
    perimee: bool = False
    #: Vrai quand un lecteur anglais lit l'anglais (gabarit, ou version validée).
    servie: bool = False
    #: Le français tel qu'il est — en regard de chaque rubrique.
    francais: Consignes
    #: De quoi partir : la version enregistrée si elle traduit le français d'aujourd'hui,
    #: sinon la pré-traduction du produit, alignée rubrique par rubrique sur le français.
    consignes: list[RubriqueBrouillon]
    accueil: str

    @computed_field
    @property
    def rendu(self) -> Rendu:
        """L'anglais tel que l'écran le montre : la règle de la fiche (#3357)."""
        return rendu_de(self.accueil, [c.contenu for c in self.consignes])


def francais_de(consignes: Consignes) -> Francais:
    """Le français tel qu'une version le retient : les rubriques, et la phrase d'accueil."""
    return Francais(
        consignes=[Consigne(titre=c.titre, contenu=c.contenu) for c in consignes.consignes],
        accueil=consignes.accueil,
    )


def est_le_gabarit(francais: Francais) -> bool:
    """Le français est-il celui du produit, mot pour mot ? Alors l'anglais l'est aussi."""
    return (
        francais.accueil == ACCUEIL_GABARIT
        and [c.model_dump() for c in francais.consignes] == GABARIT
    )


def lire_version(session: Session) -> VersionAnglaise | None:
    """La version enregistrée, ou rien — une valeur illisible vaut rien : le français sert."""
    ligne = session.get(ConfigSite, CLE_ANGLAIS)
    if not (ligne and ligne.valeur):
        return None
    try:
        return VersionAnglaise.model_validate_json(ligne.valeur)
    except ValidationError:
        return None


def consignes_servies(session: Session, langue: str = LANGUE_PAR_DEFAUT) -> tuple[Consignes, str]:
    """Les consignes que lit un lecteur de cette langue, et la langue où elles sont écrites.

    LA porte de la lecture (fiche arrivant) : une version proposée n'en sort jamais.
    """
    francais = lire_consignes(session)
    if langue == LANGUE_PAR_DEFAUT:
        return francais, LANGUE_PAR_DEFAUT
    source = francais_de(francais)
    version = lire_version(session)
    validee = version if version is not None and version.etat == ETAT_VALIDEE else None
    #  Dans l'ordre : la version validée du français d'aujourd'hui ; le gabarit traduit ;
    #  la version validée d'un français d'hier (périmée, signalée au conseil) ; le français.
    if validee is not None and validee.source == source:
        return _servie(validee), langue
    if est_le_gabarit(source):
        modele = Consignes(
            consignes=[Consigne(**c) for c in GABARIT_EN],
            personnalisees=False,
            accueil=ACCUEIL_GABARIT_EN,
        )
        return modele, langue
    if validee is not None:
        return _servie(validee), langue
    return francais, LANGUE_PAR_DEFAUT


def _servie(version: VersionAnglaise) -> Consignes:
    return Consignes(consignes=version.consignes, personnalisees=True, accueil=version.accueil)


def _reemploi(francais: str, paires: list[tuple[str, str]]) -> str:
    """La traduction d'un texte déjà traduit mot pour mot, sinon vide."""
    return next((en for fr, en in paires if fr == francais), "")


def brouillon(
    francais: Francais, version: VersionAnglaise | None
) -> tuple[list[RubriqueBrouillon], str]:
    """La pré-traduction du produit, alignée sur le français. PURE.

    Champ par champ : la traduction enregistrée d'abord (le conseil l'a écrite ou relue),
    puis celle du gabarit ; rien sinon. Aucun mot n'est inventé.
    """
    titres = [(c["titre"], e["titre"]) for c, e in zip(GABARIT, GABARIT_EN, strict=True)]
    textes = [(c["contenu"], e["contenu"]) for c, e in zip(GABARIT, GABARIT_EN, strict=True)]
    accueils = [(ACCUEIL_GABARIT, ACCUEIL_GABARIT_EN)]
    if version is not None and len(version.source.consignes) == len(version.consignes):
        anciennes = list(zip(version.source.consignes, version.consignes, strict=True))
        titres = [(fr.titre, en.titre) for fr, en in anciennes] + titres
        textes = [(fr.contenu, en.contenu) for fr, en in anciennes] + textes
        accueils.insert(0, (version.source.accueil, version.accueil))
    rubriques = [
        RubriqueBrouillon(titre=_reemploi(c.titre, titres), contenu=_reemploi(c.contenu, textes))
        for c in francais.consignes
    ]
    return rubriques, _reemploi(francais.accueil, accueils)


def lire_anglais(session: Session) -> Anglais:
    """Ce que montre l'écran du conseil."""
    consignes = lire_consignes(session)
    francais = francais_de(consignes)
    version = lire_version(session)
    if est_le_gabarit(francais) and version is None:
        rubriques, accueil = brouillon(francais, None)
        return Anglais(
            etat="modele", servie=True, francais=consignes, consignes=rubriques, accueil=accueil
        )
    if version is None:
        rubriques, accueil = brouillon(francais, None)
        return Anglais(etat="aucune", francais=consignes, consignes=rubriques, accueil=accueil)
    perimee = version.source != francais
    if perimee:
        rubriques, accueil = brouillon(francais, version)
    else:
        rubriques = [RubriqueBrouillon(**c.model_dump()) for c in version.consignes]
        accueil = version.accueil
    return Anglais(
        etat=version.etat,
        perimee=perimee,
        #  Le gabarit français se sert en anglais quoi que dise une version enregistrée.
        servie=version.etat == ETAT_VALIDEE or est_le_gabarit(francais),
        francais=consignes,
        consignes=rubriques,
        accueil=accueil,
    )


def enregistrer_anglais(
    session: Session, consignes: list[Consigne], accueil: str, valider: bool
) -> Anglais:
    """Enregistre la version anglaise du français D'AUJOURD'HUI, proposée ou validée."""
    francais = francais_de(lire_consignes(session))
    if len(consignes) != len(francais.consignes):
        #  Rubrique par rubrique : la fiche imprime l'une ou l'autre, jamais un mélange.
        raise HTTPException(
            400, "La version anglaise doit compter autant de rubriques que la française"
        )
    version = VersionAnglaise(
        consignes=consignes,
        accueil=accueil.strip(),
        etat=ETAT_VALIDEE if valider else ETAT_PROPOSEE,
        source=francais,
    )
    ecrire_cle(session, CLE_ANGLAIS, json.dumps(version.model_dump(), ensure_ascii=False))
    session.commit()
    return lire_anglais(session)
