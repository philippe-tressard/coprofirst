"""Les consignes de la fiche arrivant : lues en base, rendues échappées (#1727).

## Pourquoi

Jusqu'au 07/10/2026, `utils/fiche_arrivant.py` les écrivait en dur — jours de
collecte des encombrants par rue, nom du syndic. Une autre copropriété aurait
imprimé ces consignes sur la fiche de ses arrivants. Elles vivent désormais dans
`ConfigSite` (clé `CLE`), éditables par le conseil syndical ; le seed n'en porte
qu'un gabarit générique (`seed/consignes_arrivant.GABARIT`).

## 🔴 Du TEXTE, jamais du HTML

La fiche est une page HTML servie à **tout utilisateur connecté**
(`GET /admin/fiche-arrivant`), et l'API n'a pas d'assainisseur HTML. Un HTML
libre saisi ici y serait injecté tel quel. Les consignes sont donc du texte,
**échappé** au rendu ; deux conventions seulement :

- `**gras**` → `<strong>` (l'emphase que portait le texte d'origine) ;
- `{syndic}` → le nom du syndic, lu dans le contrat (`utils/syndic.nom_du_syndic`)
  au moment du rendu — jamais écrit dans le texte, où il périmerait au premier
  changement de syndic.

Les retours à la ligne sont gardés par la feuille de la fiche (`white-space: pre-wrap`).
"""

from __future__ import annotations

import json
import re
from html import escape

from pydantic import BaseModel, Field, computed_field
from sqlmodel import Session

from app.models.core import ConfigSite
from app.schemas_communs import CorpsRecu
from app.seed.consignes_arrivant import ACCUEIL_GABARIT, GABARIT
from app.utils.config_site import ecrire_cle
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import texte as texte_du_code

#: La clé de `ConfigSite` qui porte les consignes de CETTE résidence.
CLE = "consignes_arrivant"

#: La clé qui porte la phrase d'accueil, sous « Bonjour et bienvenue ! » : un texte seul,
#: à part des rubriques (dont la valeur est une liste JSON).
CLE_ACCUEIL = "accueil_arrivant"

#: Le marqueur remplacé au rendu par le nom du syndic.
MARQUEUR_SYNDIC = "{syndic}"

#: Le marqueur remplacé au rendu par l'adresse du site de la résidence.
MARQUEUR_SITE = "{site}"

_GRAS = re.compile(r"\*\*(.+?)\*\*", re.S)


class Consigne(CorpsRecu):
    """Une rubrique de la fiche : son titre, puis son texte."""

    titre: str = Field(min_length=1, max_length=120)
    contenu: str = Field(min_length=1, max_length=4000)


class Rendu(BaseModel):
    """Le texte des consignes tel que l'écran du conseil le MONTRE (#3357) : échappé, son
    gras en `<strong>` — la règle de la fiche (`gras_en_html`). Les marqueurs `{syndic}` et
    `{site}` y restent écrits : c'est ce que le conseil saisit, la fiche les remplace."""

    accueil: str
    #: Le texte de chaque rubrique, dans l'ordre des rubriques.
    consignes: list[str]


def rendu_de(accueil: str, contenus: list[str]) -> Rendu:
    """Le rendu d'une phrase d'accueil et de ses rubriques, pour l'aperçu de l'écran."""
    return Rendu(accueil=gras_en_html(accueil), consignes=[gras_en_html(c) for c in contenus])


class Consignes(BaseModel):
    """Ce que lit et écrit l'écran : les rubriques, et si elles sont propres à la résidence."""

    consignes: list[Consigne] = Field(min_length=1, max_length=12)
    #: Faux tant que la résidence n'a rien saisi : ce sont alors celles du gabarit.
    personnalisees: bool = False
    #: La phrase d'accueil (texte, mêmes conventions) — le gabarit tant qu'elle n'est pas saisie.
    accueil: str = Field(default=ACCUEIL_GABARIT, min_length=1, max_length=1000)

    @computed_field
    @property
    def rendu(self) -> Rendu:
        """Servi, jamais lu en entrée ni enregistré (seules les rubriques le sont)."""
        return rendu_de(self.accueil, [c.contenu for c in self.consignes])


def lire_accueil(session: Session) -> str:
    """La phrase d'accueil de la résidence, ou le gabarit si rien n'est saisi."""
    ligne = session.get(ConfigSite, CLE_ACCUEIL)
    return (
        ligne.valeur.strip() if ligne and ligne.valeur and ligne.valeur.strip() else ACCUEIL_GABARIT
    )


def lire_consignes(session: Session) -> Consignes:
    """Les consignes de la résidence, ou le gabarit si rien n'est saisi (ou illisible)."""
    accueil = lire_accueil(session)
    ligne = session.get(ConfigSite, CLE)
    if ligne and ligne.valeur:
        try:
            return Consignes(
                consignes=json.loads(ligne.valeur), personnalisees=True, accueil=accueil
            )
        except ValueError:
            #  Une valeur illisible ne doit pas priver l'arrivant de sa fiche : le
            #  gabarit la remplace, et l'écran la montre « non personnalisée ».
            pass
    return Consignes(consignes=[Consigne(**c) for c in GABARIT], accueil=accueil)


def enregistrer_consignes(
    session: Session, consignes: list[Consigne], accueil: str | None = None
) -> Consignes:
    """Écrit les consignes de la résidence (le schéma a déjà borné leur forme).

    `accueil` absent laisse la phrase d'accueil telle qu'elle est.
    """
    valeur = json.dumps([c.model_dump() for c in consignes], ensure_ascii=False)
    ecrire_cle(session, CLE, valeur)
    if accueil is not None:
        ecrire_cle(session, CLE_ACCUEIL, accueil.strip())
    session.commit()
    return Consignes(consignes=consignes, personnalisees=True, accueil=lire_accueil(session))


def gras_en_html(texte: str) -> str:
    """Le texte échappé, son `**gras**` en `<strong>` — la seule règle de rendu des
    consignes, que la fiche et l'aperçu de l'écran partagent (#3357)."""
    return _GRAS.sub(r"<strong>\1</strong>", escape(texte, quote=False))


def texte_en_html(
    texte: str, nom_syndic: str, adresse_site: str = "", langue: str = LANGUE_PAR_DEFAUT
) -> str:
    """Le texte d'une consigne, échappé, avec son gras, le nom du syndic et l'adresse du site.

    `langue` est celle du TEXTE (#3338) : sans syndic nommé, le marqueur se dit dans elle.
    """
    html = gras_en_html(texte)
    #  Le nom du syndic et l'adresse sont des DONNÉES : échappés eux aussi.
    syndic = nom_syndic or texte_du_code("de la copropriété", langue)
    html = html.replace(MARQUEUR_SYNDIC, escape(syndic, quote=False))
    return html.replace(MARQUEUR_SITE, escape(adresse_site, quote=False))


def consignes_en_html(
    consignes: Consignes, nom_syndic: str, langue: str = LANGUE_PAR_DEFAUT
) -> list[tuple[str, str]]:
    """Les rubriques prêtes pour la fiche : (titre échappé, contenu rendu)."""
    return [
        (escape(c.titre, quote=False), texte_en_html(c.contenu, nom_syndic, langue=langue))
        for c in consignes.consignes
    ]
