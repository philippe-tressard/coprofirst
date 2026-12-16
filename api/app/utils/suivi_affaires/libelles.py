"""Les libellés du relevé dans la langue du lecteur — une règle, deux rendus (#3495).

Le relevé (`releve`) se construit en FRANÇAIS : l'assistant le lit pour rédiger ses
résumés, et le compte rendu d'un point CS / Syndic reste en français (#3338). La langue se
pose AU RENDU — le PDF du suivi (`pdf`, `pdf_barres`, #3298) et l'écran
(`GET /suivi-affaires`, #3495) — par les fonctions ci-dessous, écrites une fois : la
règle vivait dans le module du PDF, et l'écran servait le français.

Ce qui se traduit : la catégorie et l'état d'une affaire, et dans les répartitions une
catégorie ou « Plusieurs bâtiments », reconnus à leur CLÉ — par la table `textes` du
catalogue (`messages_api.texte`). Un libellé de bâtiment ou de la racine n'est JAMAIS
reconnu par son texte, même s'il ressemble à un texte du catalogue : il se nomme dans la
langue en amont (`releve_dans_la_langue`, #3518) — calculé (« Bât. 1 » → « Block 1 ») ou
repli du code, et tel qu'écrit quand c'est l'arbre que l'administration rédige.
"""

from __future__ import annotations

from dataclasses import replace

from app.utils.categories_ticket import LIBELLES_CATEGORIE
from app.utils.messages_api import texte
from app.utils.perimetres import perimetre_label
from sqlmodel import Session

from app.utils.suivi_affaires.releve import AffaireOuverte, Releve, libelles_batiments
from app.utils.suivi_affaires.repartition import CLE_PLUSIEURS, Barre


def releve_dans_la_langue(session: Session, r: Releve, langue: str) -> Releve:
    """Le relevé, ses bâtiments et sa racine nommés dans la langue (`libelles_batiments`) :
    les deux répartitions, calculées sur eux, les citent ainsi à l'écran comme au PDF.
    Le reste du relevé n'y change pas."""
    return replace(r, batiments=libelles_batiments(session, langue))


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
    """L'affaire, sa catégorie et son état dans la langue ; ce que la copropriété a écrit
    (titre, descriptif, résumé) reste dans sa langue.

    Le lieu se renomme de ses codes (`perimetre_label`, #3534) : un nœud de l'arbre reste
    tel que l'administration l'a écrit, seul le repli d'un nœud supprimé change de langue
    (« Bât. 99 » → « Block 99 ») ; un lieu vide — le périmètre par défaut — le reste."""
    return replace(
        a,
        libelle_categorie=texte(a.libelle_categorie, langue),
        libelle_statut=texte(a.libelle_statut, langue),
        perimetre=perimetre_label(a.perimetre_cible, langue) if a.perimetre else "",
    )
