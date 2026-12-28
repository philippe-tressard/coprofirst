"""Écriture d'un classeur Excel — la mécanique, écrite une fois (#4030).

Le pendant d'`import_xlsx`. L'export du parc (#3903) portait seul ses règles, et le gabarit
de l'état descriptif son propre `Workbook()` ; quatre exports au format d'import en auraient
fait six écritures.

## Les deux règles

- **Un texte reste du texte.** Un code comme `719869E08`, un numéro à zéro initial : le
  tableur les lirait comme des nombres. La cellule porte son type et le format « @ », et
  reste du texte si on la retape.
- 🔒 **Aucune cellule n'est une formule.** openpyxl lit une chaîne qui commence par « = »
  comme une formule : un nom saisi « =HYPERLINK(…) » s'exécuterait à l'ouverture. Le type
  est donc posé après la valeur, cellule par cellule.

Un ENTIER, lui, reste un nombre : des tantièmes s'additionnent dans le tableur.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Optional, Sequence, Union

from fastapi.responses import StreamingResponse

from app.utils import horloge
from app.utils.en_tete_fichier import en_tete_fichier
from app.utils.fichiers import TYPE_XLSX

Cellule = Union[str, int, None]

#: Ce qu'un tableur lit comme le début d'une formule.
_DEBUTS_DE_FORMULE = ("=", "+", "-", "@")

#: Les bornes d'une largeur calculée, en caractères.
_LARGEUR_MIN, _LARGEUR_MAX = 10, 48


@dataclass(frozen=True)
class Feuille:
    titre: str
    en_tetes: Sequence[str]
    lignes: Sequence[Sequence[Cellule]]
    #: La largeur de chaque colonne ; absente, elle se calcule sur le contenu.
    largeurs: Optional[Sequence[int]] = None


def _largeurs(feuille: Feuille) -> list[int]:
    if feuille.largeurs:
        return list(feuille.largeurs)
    colonnes = zip(*[feuille.en_tetes, *feuille.lignes])
    return [
        max(_LARGEUR_MIN, min(_LARGEUR_MAX, 2 + max(len(str(v or "")) for v in colonne)))
        for colonne in colonnes
    ]


def texte_inerte(valeur: object) -> object:
    """Une cellule de CSV qu'aucun tableur ne calcule : le CSV n'a pas de type, et un texte qui
    commence comme une formule en devient une à l'ouverture. L'apostrophe le garde en texte
    (#4235) ; dans un classeur, la cellule est typée (`classeur`)."""
    if isinstance(valeur, str) and valeur.lstrip()[:1] in _DEBUTS_DE_FORMULE:
        return f"'{valeur}"
    return valeur


def classeur(*feuilles: Feuille) -> bytes:
    """Le classeur `.xlsx` de ces feuilles : en-têtes en gras, figés et filtrables."""
    import openpyxl
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    livre = openpyxl.Workbook()
    livre.remove(livre.active)
    for feuille in feuilles:
        page = livre.create_sheet(feuille.titre[:31])
        for rang, ligne in enumerate([feuille.en_tetes, *feuille.lignes], 1):
            for colonne, valeur in enumerate(ligne, 1):
                if valeur is None:
                    continue
                cellule = page.cell(row=rang, column=colonne, value=valeur)
                if isinstance(valeur, str):
                    cellule.data_type = "s"
                    cellule.number_format = "@"
                if rang == 1:
                    cellule.font = Font(bold=True)
        for colonne, largeur in enumerate(_largeurs(feuille), 1):
            page.column_dimensions[get_column_letter(colonne)].width = largeur
        page.freeze_panes = "A2"
        page.auto_filter.ref = page.dimensions
    tampon = io.BytesIO()
    livre.save(tampon)
    return tampon.getvalue()


def nom_date(radical: str, extension: str = "xlsx") -> str:
    """`vigik-2026-12-22.xlsx` : ce que l'on relit six mois plus tard dans ses téléchargements.
    Le jour de Paris : celui de qui télécharge, même juste après minuit."""
    return f"{radical}-{horloge.aujourd_hui().isoformat()}.{extension}"


def nom_d_export(source: str) -> str:
    """`export-lots-2026-12-22.xlsx` : le fichier d'« Exporter au format d'import » (#4170)."""
    return nom_date(f"export-{source}")


def reponse_classeur(contenu: bytes, nom: str) -> StreamingResponse:
    """La réponse d'une route qui sert un classeur."""
    return StreamingResponse(iter([contenu]), media_type=TYPE_XLSX, headers=en_tete_fichier(nom))


__all__ = ["Cellule", "Feuille", "classeur", "nom_d_export", "nom_date", "reponse_classeur"]
