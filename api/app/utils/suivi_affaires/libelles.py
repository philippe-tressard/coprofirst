"""Les libellés du relevé dans la langue du lecteur — une règle, deux rendus (#3495).

Le relevé (`releve`) se construit en FRANÇAIS : l'assistant le lit pour rédiger ses
résumés, et le compte rendu d'un point CS / Syndic reste en français (#3338). La langue se
pose AU RENDU — le PDF du suivi (`pdf`, `pdf_barres`, #3298) et l'écran
(`GET /suivi-affaires`, #3495) — par les fonctions ci-dessous, écrites une fois : la
règle vivait dans le module du PDF, et l'écran servait le français.

Ce qui se traduit : la catégorie et l'état d'une affaire, et dans les répartitions une
catégorie ou « Plusieurs bâtiments », reconnus à leur CLÉ — par la table `textes` du
catalogue (`messages_api.texte`). Un nom de bâtiment ou le libellé de la racine, que la
copropriété a écrits, passent tels quels, même s'ils ressemblent à un texte du catalogue.
"""

from __future__ import annotations

from dataclasses import replace

from app.utils.categories_ticket import LIBELLES_CATEGORIE
from app.utils.messages_api import texte
from app.utils.suivi_affaires.releve import AffaireOuverte
from app.utils.suivi_affaires.repartition import CLE_PLUSIEURS, Barre


def libelle_dans_la_langue(cle: str, libelle: str, langue: str) -> str:
    """Le libellé d'une barre ou d'une tranche dans la langue — une catégorie ou
    « Plusieurs bâtiments » seulement, reconnus à leur clé ; tout autre passe tel quel."""
    if cle in LIBELLES_CATEGORIE or cle == CLE_PLUSIEURS:
        return texte(libelle, langue)
    return libelle


def barres_dans_la_langue(barres: list[Barre], langue: str) -> list[Barre]:
    """PURE. Les barres et leurs tranches, libellés dans la langue ; clés, nombres et
    teintes inchangés."""
    return [
        replace(
            b,
            libelle=libelle_dans_la_langue(b.cle, b.libelle, langue),
            tranches=[
                replace(t, libelle=libelle_dans_la_langue(t.cle, t.libelle, langue))
                for t in b.tranches
            ],
        )
        for b in barres
    ]


def affaire_dans_la_langue(a: AffaireOuverte, langue: str) -> AffaireOuverte:
    """PURE. L'affaire, sa catégorie et son état dans la langue ; ce que la copropriété a
    écrit (titre, descriptif, résumé, périmètre) reste dans sa langue."""
    return replace(
        a,
        libelle_categorie=texte(a.libelle_categorie, langue),
        libelle_statut=texte(a.libelle_statut, langue),
    )
