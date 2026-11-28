"""Fiche d'accueil : le texte posé sur la couleur principale reste lisible, dans chaque palette.

## Pourquoi (#3158, 28/11/2026)

#3143 relevait deux défauts de contraste : le numéro des règles en or sur blanc (2,61:1)
et le sous-titre en or sur le bandeau (4,40:1). #3151 (v3.127.2) les a corrigés — le
numéro en blanc sur la couleur principale, le sous-titre en `--sur-primaire`. Rien ne
fixait ce résultat : `test_fiche_arrivant_lisible.py` mesure des tailles, jamais une
couleur, et aucune palette neuve plus claire n'était confrontée au texte qu'elle porte.

## Ce qu'il mesure

Pour chaque texte de `TEXTES_SUR_COULEUR`, la couleur du texte et celle du fond,
lues dans la feuille RÉELLE (`fiche_arrivant_css.CSS`), résolues par ses blocs `:root`,
APRÈS `recolorer` pour chaque palette de `PALETTES` — c'est ce que l'imprimante reçoit.
Seuil : 4,5:1 (WCAG AA, texte courant). Le calcul est celui de la pastille du Fil
(`aides_jetons.contraste`).
"""

from __future__ import annotations

import re

import pytest

from app.utils.fiche_arrivant_css import CSS
from app.utils.palettes import PALETTES, recolorer
from tests.aides_jetons import contraste, declarations, resoudre

SEUIL_AA = 4.5

#: Le texte posé sur la couleur principale → (sélecteur qui porte sa couleur, sélecteur
#: qui porte son fond). Le sous-titre hérite du fond du bandeau qui le contient.
TEXTES_SUR_COULEUR: dict[str, tuple[str, str]] = {
    "numéro d'une règle": (".regle-numero", ".regle-numero"),
    "sous-titre du bandeau": (".header-sub", ".header"),
    "titre du bandeau": (".header", ".header"),
    "pied de page": (".footer", ".footer"),
}


def _jetons(css: str) -> dict[str, str]:
    """Les propriétés personnalisées des blocs `:root` de la feuille, dans l'ordre (la dernière gagne)."""
    jetons: dict[str, str] = {}
    for bloc in re.findall(r":root\s*\{([^}]*)\}", css):
        jetons.update(declarations(bloc))
    #  Cas zéro (`standards/04` §2) : un motif cassé rendrait un dictionnaire vide.
    assert {"--navy", "--sur-primaire"} <= jetons.keys(), "jetons de la feuille non lus"
    return jetons


def _propriete(css: str, selecteur: str, propriete: str) -> str:
    """La valeur de `propriete` dans LA règle dont le sélecteur est exactement `selecteur`."""
    regles = re.findall(rf"(?m)^{re.escape(selecteur)}\s*\{{([^}}]*)\}}", css)
    assert len(regles) == 1, f"{selecteur} : {len(regles)} règle(s) dans la feuille, 1 attendue"
    valeurs = re.findall(rf"(?<![-\w]){propriete}\s*:\s*([^;]+);", regles[0])
    assert len(valeurs) == 1, f"{selecteur} : {propriete} déclarée {len(valeurs)} fois"
    return valeurs[0].strip()


def _resoudre(valeur: str, jetons: dict[str, str]) -> str:
    couleur = resoudre(valeur, jetons)
    assert couleur.startswith("#"), f"couleur non littérale : {valeur} → {couleur}"
    return couleur


def _trop_pales(css: str) -> list[str]:
    """Les textes de `TEXTES_SUR_COULEUR` sous le seuil AA dans cette feuille."""
    jetons = _jetons(css)
    echecs = []
    for libelle, (sel_texte, sel_fond) in TEXTES_SUR_COULEUR.items():
        texte = _resoudre(_propriete(css, sel_texte, "color"), jetons)
        fond = _resoudre(_propriete(css, sel_fond, "background"), jetons)
        rapport = contraste(texte, fond)
        if rapport < SEUIL_AA:
            echecs.append(f"{libelle} : {texte} sur {fond} = {rapport:.2f}:1")
    return echecs


@pytest.mark.parametrize("code", list(PALETTES))
def test_le_texte_sur_la_couleur_principale_est_lisible(code: str):
    css = recolorer(CSS, code)
    #  La recoloration ATTEINT le fond mesuré : sans elle, six palettes mesureraient la
    #  charte six fois et le test serait vert pour une palette jamais lue.
    fond = _resoudre(_propriete(css, ".regle-numero", "background"), _jetons(css))
    assert fond.lower() == PALETTES[code].primaire.lower(), (code, fond)
    echecs = _trop_pales(css)
    assert not echecs, (
        f"Palette « {code} » — textes sous {SEUIL_AA}:1 :\n  "
        + "\n  ".join(echecs)
        + "\nUn texte posé sur la couleur principale est blanc ou `--sur-primaire`, jamais l'or."
    )


def test_temoin_l_or_sur_blanc_est_refuse():
    """Le contrôle refuse l'état d'avant #3151 : le numéro en or (#C9983A) sur blanc."""
    fautive = CSS.replace(
        "background: var(--navy); color: #fff; font-size: 13px;",
        "background: #FFFFFF; color: var(--gold); font-size: 13px;",
    )
    assert fautive != CSS, "le témoin ne trouve plus la règle du numéro : le réécrire"
    echecs = _trop_pales(fautive)
    assert any(e.startswith("numéro d'une règle") for e in echecs), echecs


def test_temoin_le_sous_titre_en_or_sur_le_bandeau_est_refuse():
    """Le second défaut de #3143 : le sous-titre en or sur le bandeau (4,40:1)."""
    fautive = CSS.replace(
        "font-size: 11.5px; color: var(--sur-primaire);", "font-size: 11.5px; color: var(--gold);"
    )
    assert fautive != CSS, "le témoin ne trouve plus la règle du sous-titre : le réécrire"
    echecs = _trop_pales(fautive)
    assert any(e.startswith("sous-titre du bandeau") for e in echecs), echecs
