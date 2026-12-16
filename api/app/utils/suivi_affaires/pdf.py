"""Le PDF du rapport « Suivi des affaires » — maquette D2 (16/10/2026).

En tête, le nombre d'affaires non fermées et celles de plus de 90 jours, à côté
des deux répartitions en barres découpées, en couleur (`pdf_barres`, #2082) ; puis le tableau : âge, date
d'ouverture, affaire (titre, périmètre quand ce n'est pas celui par défaut, et
l'aperçu — le résumé de l'assistant, sinon le descriptif — coupé à cinq lignes),
catégorie. Le même ordre qu'à l'écran.

Le thème — logo, palette, page, moteur — vient de `pdf_theme`, jamais d'ici.
Tout texte est ÉCHAPPÉ : titres et descriptifs viennent des résidents, les
résumés d'un modèle. La synthèse d'ensemble de #2034 n'existe plus (#2035).

## La langue (#3298)

Le rapport se rédige dans la langue du compte qui le demande (décision de Philippe du
10/12/2026) : ses textes fixes viennent de la section `documents` du catalogue
(`messages_api.formuler`), les catégories de la table `textes`, par la règle que l'écran
lit aussi (`libelles`, #3495). Ce que la copropriété a écrit — titres, descriptifs,
périmètres, résumés — reste dans sa langue. Le compte rendu
d'un point CS (`points_conseil_pdf`), qui lit `tete_html` et `tableau_html`, reste en
français : leur `langue` a le français par défaut.
"""

from __future__ import annotations

from html import escape
from typing import Callable

from app.utils.dates_fr import date_courte
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler_document
from app.utils.pdf_theme import (
    CSS_ENTETE_RAPPORT,
    FONT_SANS,
    PALETTE_CSS,
    document_html,
    entete_rapport,
    html_to_pdf,
    regle_page,
)
from app.utils.palettes import recolorer
from app.utils.suivi_affaires.libelles import affaire_dans_la_langue
from app.utils.suivi_affaires.pdf_barres import CSS_BARRES, repartition_html
from app.utils.suivi_affaires.releve import AffaireOuverte, Releve

#: Le titre, selon le mode du relevé (#2043).
TITRES = {"affaires": "Suivi des affaires", "entretien": "Suivi des entretiens périodiques"}

#: L'aperçu s'arrête à cinq lignes — `line-clamp`, que WeasyPrint applique (#2035).
LIGNES_APERCU = 5

#: Le style du rapport — tête, répartitions, tableau. Le PDF du point CS / Syndic
#: (`points_conseil_pdf`, maquette B, #2089) est ce rapport augmenté : il le lit ici.
CSS_RAPPORT = f"""
{PALETTE_CSS}
{regle_page()}
body {{ font-family: {FONT_SANS}; font-size: 9.5pt; color: var(--ink); margin: 0; }}
{CSS_ENTETE_RAPPORT}.tete {{ display: flex; gap: 10pt; margin-bottom: 10pt; }}
.chiffres {{ display: flex; flex-direction: column; gap: 4pt; }}
.chiffre {{ border: 1px solid var(--border); border-radius: 5pt; padding: 2pt 9pt; min-width: 90pt; }}
.chiffre.fort {{ border-color: var(--navy); background: #eef2f7; }}
.chiffre .v {{ font-size: 14pt; font-weight: 700; color: var(--navy); line-height: 1.1; }}
.chiffre.alerte .v {{ color: #c0392b; }}
.chiffre .l {{ font-size: 7.5pt; color: var(--muted); }}
{CSS_BARRES}table.affaires {{ width: 100%; border-collapse: collapse; }}
.affaires th {{ text-align: left; font-size: 7.5pt; text-transform: uppercase; letter-spacing: .05em;
  color: var(--muted); border-bottom: 1.5pt solid var(--border); padding: 3pt 4pt; }}
.affaires td {{ border-bottom: 1px solid var(--border); padding: 5pt 4pt; vertical-align: top; }}
.affaires tr {{ break-inside: avoid; }}
.affaires thead {{ display: table-header-group; }}
.titre {{ font-weight: 700; display: block; margin-bottom: 2pt; }}
.perimetre {{ display: block; color: var(--muted); font-size: 8pt; margin-bottom: 2pt; }}
.descriptif {{ color: var(--ink); font-size: 8.5pt; line-clamp: {LIGNES_APERCU}; }}
.date, .categorie {{ white-space: nowrap; color: var(--muted); font-size: 8.5pt; }}
.age {{ font-weight: 700; font-size: 8pt; border-radius: 3pt; padding: 1pt 4pt; white-space: nowrap; }}
.age.ancienne {{ background: #fdedec; color: #c0392b; }}
.age.moyenne {{ background: #fdf3e0; color: #7b5815; }}
.age.recente {{ background: #f7f8fa; color: var(--muted); }}
.vide {{ color: var(--muted); font-style: italic; }}
"""


def _rien(_a: AffaireOuverte) -> str:
    return ""


def tableau_html(
    affaires: list[AffaireOuverte],
    *,
    sous_titre: Callable[[AffaireOuverte], str] = _rien,
    complement: Callable[[AffaireOuverte], str] = _rien,
    entete: str = "Affaire",
    vide: str = "Aucune affaire ouverte.",
    langue: str = LANGUE_PAR_DEFAUT,
) -> str:
    """Le tableau du rapport : âge, ouverte le, affaire (titre, périmètre — lu dans
    l'arbre —, résumé), catégorie. `sous_titre` s'insère sous le titre, `complement` sous le
    résumé — du HTML déjà échappé : le PDF du point y met ses vignettes et le
    compte rendu de chaque affaire (#2089)."""
    if not affaires:
        return f'<p class="vide">{escape(formuler_document(vide, langue))}</p>'
    lignes = "".join(
        "<tr>"
        f'<td><span class="age {a.anciennete}">'
        f"{formuler_document('{jours} j', langue, jours=str(a.age_jours))}</span></td>"
        f'<td class="date">{date_courte(a.ouverte_le)}</td>'
        f'<td><span class="titre">{escape(a.titre)}</span>{sous_titre(a)}'
        + (
            '<span class="perimetre">'
            f"{formuler_document('Périmètre : {perimetre}', langue, perimetre=escape(a.perimetre))}</span>"
            if a.perimetre
            else ""
        )
        + (f'<div class="descriptif">{escape(a.apercu)}</div>' if a.apercu else "")
        + complement(a)
        + '</td><td class="categorie">'
        + escape(a.libelle_categorie)
        + "</td>"
        "</tr>"
        #  Catégorie et lieu dans la langue ; les rappels `sous_titre` et `complement`
        #  reçoivent la même affaire, qui ne diffère que par eux.
        for a in (affaire_dans_la_langue(x, langue) for x in affaires)
    )
    return (
        f'<table class="affaires"><thead><tr><th>{formuler_document("Âge", langue)}</th>'
        f"<th>{formuler_document('Ouverte le', langue)}</th><th>{escape(formuler_document(entete, langue))}</th>"
        f"<th>{formuler_document('Catégorie', langue)}</th></tr></thead><tbody>{lignes}</tbody></table>"
    )


def tete_html(r: Releve, libelle_total: str, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """PURE. Les trois chiffres — affaires, de plus de 90 jours, fusionnées (#2083) —
    dans la hauteur où en tenaient deux, et les deux répartitions en couleur."""
    fusion = formuler_document(
        "affaires fusionnées" if r.fusionnees > 1 else "affaire fusionnée", langue
    )
    return (
        '<div class="tete"><div class="chiffres">'
        f'<div class="chiffre fort"><div class="v">{r.total}</div>'
        f'<div class="l">{escape(libelle_total)}</div></div>'
        f'<div class="chiffre alerte"><div class="v">{r.anciennes}</div>'
        f'<div class="l">{formuler_document("de plus de 90 jours", langue)}</div></div>'
        f'<div class="chiffre"><div class="v">{r.fusionnees}</div>'
        f'<div class="l">{fusion}</div></div>'
        f"</div>{repartition_html(formuler_document('Par catégorie', langue), r.par_categorie, langue)}"
        f"{repartition_html(formuler_document('Par bâtiment', langue), r.par_batiment, langue)}</div>"
    )


def html_rapport(
    r: Releve, *, site_nom: str, logo_png: bytes | None, langue: str = LANGUE_PAR_DEFAUT
) -> str:
    """PURE. Le document HTML autonome du rapport, dans la langue."""
    total = "affaires non fermées" if r.total > 1 else "affaire non fermée"
    titre = formuler_document(TITRES.get(r.mode, TITRES["affaires"]), langue)
    edite = formuler_document("Édité le {date}", langue, date=date_courte(r.jour))
    return document_html(
        titre,
        CSS_RAPPORT,
        f"{entete_rapport(logo_png, site_nom, edite)}"
        f"<h1>{titre}</h1>"
        f"{tete_html(r, formuler_document(total, langue), langue)}"
        f"{tableau_html(r.affaires, langue=langue)}",
        langue=langue,
    )


def generer_pdf(
    r: Releve,
    *,
    site_nom: str,
    logo_png: bytes | None,
    palette: str | None = None,
    langue: str = LANGUE_PAR_DEFAUT,
) -> bytes:
    """Le rapport aux couleurs de la copropriété (`palette`, #2819), dans la langue."""
    html = html_rapport(r, site_nom=site_nom, logo_png=logo_png, langue=langue)
    return html_to_pdf(recolorer(html, palette))
