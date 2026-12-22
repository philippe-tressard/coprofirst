"""Le schéma en coupe de la résidence : où se trouve chaque lot (#3855).

Le conseil cherchait souvent dans quel bâtiment, à quel étage ou à quelle place du
sous-sol se trouve un lot. Faute de plans scannés, ce schéma est construit à partir de ce
que la base sait déjà de chaque lot : son bâtiment, son étage ou son niveau, sa porte ou
sa place (`numero_usage`) et la circulation qui le dessert. Ce n'est pas un plan :
l'ordre des cases ne dit ni le côté du palier, ni l'emplacement exact d'une place.

La règle de rangement se calcule ICI, et non dans un écran : le site et les apps
montrent le même schéma (`CLAUDE.md`, « une règle d'affichage que le site et l'app
montrent se calcule dans l'API »).

- **Au-dessus du sol** (étage ≥ 0, bâtiment connu) : un schéma par bâtiment, les étages
  du plus haut au rez-de-chaussée. Un lot de bâtiment connu dont l'étage manque y figure
  aussi, sur une dernière rangée sans étage : c'est son bâtiment qu'on cherche d'abord
  (un bâtiment entier sans étages saisis restait sinon hors de tout bloc).
- **Sous le sol** (étage < 0) : un schéma par niveau, les lots regroupés par la
  circulation qui les dessert. C'est elle qui mène à la place, et non le bâtiment du
  propriétaire (spec `lots-et-perimetres.md` §1).
- **Non situés** : un lot sans bâtiment connu, hors sous-sol. Il reste visible : un lot
  ne disparaît jamais du schéma.

Seule la SITUATION des lots est servie : ni personne ni tantième. C'est ce qui permettra
d'ouvrir un jour le schéma à d'autres lecteurs sans rien retirer de la réponse.
"""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel
from sqlmodel import Session, select

from app.models.copropriete import Batiment, Lot
from app.utils.batiments import libelle_batiment
from app.utils.etages import etage_label
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import libelle_type_lot, nature_ou_type, nom_du_lot
from app.utils.perimetres import arbre, perimetre_label_un


class CaseLot(BaseModel):
    """Un lot dans le schéma : de quoi le nommer et le retrouver, rien de plus."""

    id: int
    #: Le numéro de l'acte.
    numero: str
    #: La porte ou la place (« 5 & 6 »), quand elle est connue.
    numero_usage: Optional[str] = None
    #: La nature du règlement, sinon le type (`logement`, `cave`, `parking`…).
    nature: str
    #: Cette nature en clair — « Logement », « Cave ».
    libelle_nature: str
    #: « Logement 15 », « Place 450 ».
    nom_du_lot: str


class Niveau(BaseModel):
    """Un étage d'un bâtiment, au-dessus du sol."""

    #: `None` : les lots du bâtiment dont l'étage n'est pas saisi, en dernière rangée.
    etage: Optional[int]
    #: « RDC », « 2ème étage » ; vide sans étage (l'écran dit « étage non renseigné »).
    libelle: str
    lots: list[CaseLot]


class BatimentEnCoupe(BaseModel):
    id: int
    #: « Bât. 1 (D) » — la lettre de l'acte comprise (`utils/batiments`).
    libelle: str
    #: Du plus haut au rez-de-chaussée : l'ordre dans lequel on lit un immeuble.
    niveaux: list[Niveau]


class GroupeCirculation(BaseModel):
    """Les lots d'un niveau du sous-sol que dessert une même circulation."""

    #: Le code du nœud, `None` pour les lots sans circulation connue.
    code: Optional[str] = None
    #: « Bât. 3 › Ascenseur » ; vide sans circulation (l'écran dit « sans circulation »).
    libelle: str = ""
    lots: list[CaseLot]


class NiveauSousSol(BaseModel):
    etage: int
    #: « SS 1 ».
    libelle: str
    circulations: list[GroupeCirculation]


class SchemaCoupe(BaseModel):
    batiments: list[BatimentEnCoupe]
    #: Du premier sous-sol au plus profond.
    sous_sols: list[NiveauSousSol]
    non_situes: list[CaseLot]


def _cle_naturelle(texte: Optional[str]) -> tuple:
    """« 2 » avant « 10 », « 5 & 6 » avant « 7 » : les nombres se comparent comme des nombres."""
    morceaux = re.split(r"(\d+)", texte or "")
    return tuple((0, int(m), "") if m.isdigit() else (1, 0, m.casefold()) for m in morceaux if m)


def _ordre(case: CaseLot) -> tuple:
    #  Une porte connue range le lot ; sinon son numéro d'acte. Les lots sans porte
    #  passent après, pour que la suite des portes se lise d'un trait.
    return (
        case.numero_usage is None,
        _cle_naturelle(case.numero_usage),
        _cle_naturelle(case.numero),
    )


def _case(lot: Lot, langue: str) -> CaseLot:
    nature = nature_ou_type(lot)
    return CaseLot(
        id=lot.id,
        numero=lot.numero,
        numero_usage=lot.numero_usage or None,
        nature=nature,
        libelle_nature=libelle_type_lot(nature, langue),
        nom_du_lot=nom_du_lot(lot, langue),
    )


def schema_en_coupe(session: Session, langue: str = LANGUE_PAR_DEFAUT) -> SchemaCoupe:
    """Range tous les lots de la copropriété en un schéma.

    Deux requêtes, quelle que soit la taille de la résidence : les lots et les bâtiments.
    Les libellés des circulations viennent de l'arbre des périmètres, déjà en cache.
    """
    lots = session.exec(select(Lot)).all()
    batiments = {b.id: b for b in session.exec(select(Batiment)).all()}
    noeuds = {n.id: n for n in arbre().values() if n.id is not None}

    etages: dict[int, dict[Optional[int], list[CaseLot]]] = {}
    sous_sols: dict[int, dict[Optional[int], list[CaseLot]]] = {}
    non_situes: list[CaseLot] = []
    for lot in lots:
        case = _case(lot, langue)
        if lot.etage is not None and lot.etage < 0:
            #  Une circulation inconnue de l'arbre vaut « sans circulation » : jamais un code brut.
            circulation = lot.circulation_perimetre_id
            cle = circulation if circulation in noeuds else None
            sous_sols.setdefault(lot.etage, {}).setdefault(cle, []).append(case)
        elif lot.batiment_id in batiments:
            etages.setdefault(lot.batiment_id, {}).setdefault(lot.etage, []).append(case)
        else:
            non_situes.append(case)

    def _niveaux(par_etage: dict[Optional[int], list[CaseLot]]) -> list[Niveau]:
        #  Du plus haut au rez-de-chaussée ; l'étage inconnu en dernier.
        ordre = sorted(par_etage, key=lambda e: (e is None, -(e or 0)))
        return [
            Niveau(
                etage=etage,
                libelle=etage_label(etage, suffixe=True, langue=langue),
                lots=sorted(par_etage[etage], key=_ordre),
            )
            for etage in ordre
        ]

    def _circulations(par_noeud: dict[Optional[int], list[CaseLot]]) -> list[GroupeCirculation]:
        groupes = [
            GroupeCirculation(
                code=noeuds[ident].code if ident is not None else None,
                libelle=perimetre_label_un(noeuds[ident].code, langue) if ident is not None else "",
                lots=sorted(cases, key=_ordre),
            )
            for ident, cases in par_noeud.items()
        ]
        #  Les circulations par leur nom ; les lots sans circulation à la fin.
        return sorted(groupes, key=lambda g: (g.code is None, _cle_naturelle(g.libelle)))

    return SchemaCoupe(
        batiments=[
            BatimentEnCoupe(
                id=ident,
                libelle=libelle_batiment(batiments[ident], langue=langue),
                niveaux=_niveaux(par_etage),
            )
            for ident, par_etage in sorted(
                etages.items(), key=lambda e: _cle_naturelle(batiments[e[0]].numero)
            )
        ],
        sous_sols=[
            NiveauSousSol(
                etage=etage,
                libelle=etage_label(etage, suffixe=True, langue=langue),
                circulations=_circulations(par_noeud),
            )
            for etage, par_noeud in sorted(sous_sols.items(), reverse=True)
        ],
        non_situes=sorted(non_situes, key=_ordre),
    )


__all__ = [
    "BatimentEnCoupe",
    "CaseLot",
    "GroupeCirculation",
    "Niveau",
    "NiveauSousSol",
    "SchemaCoupe",
    "schema_en_coupe",
]
