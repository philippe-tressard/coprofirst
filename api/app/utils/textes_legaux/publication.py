"""La page publique d'un texte légal : dans quelle langue il se sert, et ce qu'elle en dit (#3303).

La règle se calcule ici, une fois, pour le site et les apps (CLAUDE.md : « une règle
d'affichage que le site et l'app montrent se calcule dans l'API ») :

- la langue de l'interface est celle de `utils/langue` — le choix du compte, sinon le
  navigateur — ou celle que la page demande (`?langue=fr` : la version qui fait foi) ;
- le texte se sert dans cette langue si sa traduction est publiée (`traductions`), sinon
  en français ;
- une interface qui n'est pas en français reçoit l'**avis** qui dit que le français fait
  foi — et, quand le texte reste en français, que sa traduction n'est pas publiée.

Une interface française reçoit le texte d'aujourd'hui, sans avis.
"""

from __future__ import annotations

from pydantic import BaseModel
from sqlmodel import Session

from app.utils.textes_legaux.champs import rendre
from app.utils.textes_legaux.identite import identite_legale
from app.utils.textes_legaux.relecture import textes_sources
from app.utils.textes_legaux.traductions import LANGUE_QUI_FAIT_FOI, traduction_publiee

#: Ce que la page dit de sa langue, aux clés françaises (`standards/11` §8). À verser au
#: catalogue des messages de l'API quand il existera (#3297).
_AVIS_TRADUCTION = (
    "Cette traduction de courtoisie est donnée pour information : la version française fait foi."
)
_AVIS_FRANCAIS = (
    "Ce texte est affiché en français, la version qui fait foi : sa traduction n'est pas "
    "encore publiée."
)
_LIEN_FRANCAIS = "Lire la version française"
CATALOGUE = {
    _AVIS_TRADUCTION: {
        "en": "This courtesy translation is provided for information only: the French version "
        "is the authoritative one."
    },
    _AVIS_FRANCAIS: {
        "en": "This text is shown in French, the authoritative version: its English "
        "translation has not been published yet."
    },
    _LIEN_FRANCAIS: {"en": "Read the French version"},
}


def _dire(phrase: str, langue: str) -> str:
    return phrase if langue == LANGUE_QUI_FAIT_FOI else CATALOGUE[phrase][langue]


def avis_de_traduction(langue: str) -> str | None:
    """Ce qui se dit sous un texte juridique traduit ; rien sous la version qui fait foi."""
    return None if langue == LANGUE_QUI_FAIT_FOI else _dire(_AVIS_TRADUCTION, langue)


class TexteLegalServi(BaseModel):
    cle: str
    #: La langue du texte servi.
    langue: str
    #: La langue de l'interface qui le lit — celle de l'avis et du lien.
    langue_interface: str
    fait_foi: str = LANGUE_QUI_FAIT_FOI
    #: Le texte, champs remplis de l'identité de la copropriété.
    html: str
    #: Ce que l'interface dit de la langue du texte ; `None` en français.
    avis: str | None = None
    #: Le libellé du lien vers la version qui fait foi, quand le texte servi est une traduction.
    lien_version_qui_fait_foi: str | None = None


def texte_servi(session: Session, cle: str, langue_interface: str) -> TexteLegalServi:
    source = textes_sources(session)[cle]
    traduction = traduction_publiee(cle, langue_interface, source)
    langue = langue_interface if traduction is not None else LANGUE_QUI_FAIT_FOI
    servi = TexteLegalServi(
        cle=cle,
        langue=langue,
        langue_interface=langue_interface,
        html=rendre(traduction if traduction is not None else source, identite_legale(session)),
    )
    if langue_interface == LANGUE_QUI_FAIT_FOI:
        return servi
    if traduction is not None:
        servi.avis = avis_de_traduction(langue_interface)
        servi.lien_version_qui_fait_foi = _dire(_LIEN_FRANCAIS, langue_interface)
    else:
        servi.avis = _dire(_AVIS_FRANCAIS, langue_interface)
    return servi
