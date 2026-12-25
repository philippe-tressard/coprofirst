"""Exporter l'état descriptif AU FORMAT de son import (#4030) — l'inverse d'`appliquer`.

Le patrimoine fait foi : la porte corrigée à l'écran, les tantièmes, le bâtiment et la
circulation viennent des lots, pas du fichier d'origine. Le dernier fichier APPLIQUÉ ne
complète que ce qu'aucune colonne d'un lot ne garde :

- le lot d'origine d'une division, et la source (l'acte, la page) ;
- les lignes sans lot dans l'application (un lot divisé, un lot sans propriétaire) : leurs
  tantièmes comptent dans les sommes, et les omettre ferait paraître chaque clé incomplète.

Sans fichier appliqué, l'export rend les lots tels que l'application les connaît : un
gabarit déjà rempli, à compléter.
"""

from __future__ import annotations

from collections import defaultdict

from sqlmodel import Session, select

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Lot
from app.utils.designation_lot import nature_du_lot
from app.utils.etat_descriptif import (
    EN_TETES_CLES,
    EN_TETES_FIXES,
    FEUILLE_CLES,
    Ligne,
    numero_de_lot,
)
from app.utils.etat_descriptif_application import dernier_applique, relire
from app.utils.etat_descriptif_mentions import nature_de
from app.utils.export_xlsx import Cellule, Feuille, classeur
from app.utils.import_xlsx import mention_d_etage
from app.utils.perimetres import perimetre_du_batiment
from app.utils.tri_naturel import cle_naturelle

FEUILLE_LOTS = "Etat descriptif"


def _nature(lot: Lot) -> str | None:
    """La mention de l'acte, tant qu'elle dit encore la nature du lot ; sinon sa nature."""
    nature = nature_du_lot(lot)
    if lot.designation_reglement and nature_de(lot.designation_reglement) == nature:
        return lot.designation_reglement
    return nature.value if nature else None


def lignes_exportees(session: Session) -> list[Ligne]:
    """L'état descriptif tel que l'application le connaît, une `Ligne` par lot."""
    applique = dernier_applique(session)
    fichier = {ligne.lot: ligne for ligne in relire(session, applique).lignes} if applique else {}

    lettres: dict[int, str] = {}
    circulations: dict[int, str] = {}
    for batiment in session.exec(select(Batiment)).all():
        #  Sans lettre saisie, le numéro : l'atelier demandera la correspondance.
        lettres[batiment.id] = (batiment.lettre_rcp or "").strip() or batiment.numero
        noeud = perimetre_du_batiment(batiment.id)
        if noeud:
            circulations[noeud.id] = lettres[batiment.id]

    quotes: dict[int, dict[str, int]] = defaultdict(dict)
    for lot_id, code, numerateur in session.exec(
        select(QuotePartLot.lot_id, CleDeCharges.code, QuotePartLot.numerateur).join(
            CleDeCharges, CleDeCharges.id == QuotePartLot.cle_id
        )
    ).all():
        quotes[lot_id][code] = numerateur

    lignes: list[Ligne] = []
    vus: set[str] = set()
    for lot in session.exec(select(Lot)).all():
        numero = numero_de_lot(lot.numero)
        origine = fichier.get(numero)
        vus.add(numero)
        lignes.append(
            Ligne(
                rang=0,
                lot=numero,
                batiment=lettres.get(lot.batiment_id),
                nature=_nature(lot),
                numero_usage=lot.numero_usage,
                niveau=mention_d_etage(lot.etage),
                circulation=circulations.get(lot.circulation_perimetre_id),
                lot_origine=origine.lot_origine if origine else None,
                source=origine.source if origine else None,
                quotes=quotes[lot.id],
            )
        )
    lignes += [ligne for numero, ligne in fichier.items() if numero not in vus]
    return sorted(lignes, key=lambda ligne: cle_naturelle(ligne.lot))


def _feuilles(cles: list[tuple[str, int, str | None]], lignes: list[list[Cellule]]) -> bytes:
    return classeur(
        Feuille(
            FEUILLE_LOTS,
            [*EN_TETES_FIXES, *(f"{libelle} /{total}" for libelle, total, _ in cles)],
            lignes,
        ),
        #  Ce que finance chaque clé, tel que le règlement le définit (#2251) — facultatif.
        Feuille(FEUILLE_CLES, EN_TETES_CLES, [[libelle, texte] for libelle, _, texte in cles]),
    )


def xlsx_du_gabarit() -> bytes:
    """Le classeur VIDE : les en-têtes, et une clé d'exemple dont recopier la forme."""
    return _feuilles([("Charges générales", 10000, "Le sol et les parties communes générales")], [])


def xlsx_de_l_etat_descriptif(session: Session) -> bytes:
    cles = session.exec(select(CleDeCharges).order_by(CleDeCharges.ordre, CleDeCharges.id)).all()
    return _feuilles(
        [(c.libelle, c.denominateur, c.description) for c in cles],
        [
            [
                *(getattr(ligne, champ) for champ in EN_TETES_FIXES),
                *(ligne.quotes.get(c.code) for c in cles),
            ]
            for ligne in lignes_exportees(session)
        ],
    )


__all__ = ["lignes_exportees", "xlsx_de_l_etat_descriptif", "xlsx_du_gabarit"]
