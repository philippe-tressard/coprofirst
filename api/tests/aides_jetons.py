"""Les jetons de couleur du thème clair de `socle.css`, lus UNE fois (#2174, S2).

Le front désigne désormais ses teintes par un jeton (`var(--fil-rouge)`) : un test
qui mesure une couleur — le contraste d'une pastille, l'accord de l'écran et du
papier — doit la RÉSOUDRE, pas lire un littéral. Deux tests recopiaient chacun
sa lecture du fichier ; une seule vit ici.

Le CONTRASTE de deux couleurs (WCAG 2) vit ici aussi : la pastille du Fil et la
fiche d'accueil le mesurent (#3158) — un calcul, jamais deux.
"""

from __future__ import annotations

import pathlib
import re

SOCLE = pathlib.Path(__file__).resolve().parents[2] / "front" / "src" / "styles" / "socle.css"

_DECLARATION = re.compile(r"(--[\w-]+)\s*:\s*([^;]+);")
_VAR = re.compile(r"^var\((--[\w-]+)\)$")


def declarations(bloc: str) -> dict[str, str]:
    """Les propriétés personnalisées (`--nom: valeur;`) d'un texte CSS, nom → valeur brute."""
    return {nom: valeur.strip() for nom, valeur in _DECLARATION.findall(bloc)}


def jetons_du_theme_clair() -> dict[str, str]:
    """Nom → valeur brute, dans le premier bloc `:root` : le thème clair."""
    texte = SOCLE.read_text(encoding="utf-8")
    bloc = texte[texte.index(":root") :].split("\n}", 1)[0]
    jetons = declarations(bloc)
    #  Cas zéro (`standards/04` §2) : un motif cassé rendrait un dictionnaire vide.
    assert len(jetons) >= 60, f"{len(jetons)} jeton(s) lu(s) dans socle.css — lecteur cassé"
    return jetons


def resoudre(valeur: str, jetons: dict[str, str] | None = None) -> str:
    """`var(--a)` → la valeur de `--a`, de renvoi en renvoi ; un littéral reste tel quel."""
    jetons = jetons if jetons is not None else jetons_du_theme_clair()
    vus: set[str] = set()
    while (m := _VAR.match(valeur.strip())) is not None:
        nom = m.group(1)
        assert nom in jetons, f"le jeton {nom} n'est défini nulle part dans socle.css"
        assert nom not in vus, f"renvoi circulaire autour de {nom}"
        vus.add(nom)
        valeur = jetons[nom]
    return valeur.strip()


def contraste(avant_plan: str, arriere_plan: str) -> float:
    """Le rapport de contraste WCAG 2 de deux couleurs `#rgb` ou `#rrggbb` (1 à 21)."""

    def luminance(hexa: str) -> float:
        hexa = hexa.strip().lstrip("#")
        if len(hexa) == 3:
            hexa = "".join(c * 2 for c in hexa)
        assert len(hexa) == 6, f"couleur illisible : #{hexa}"
        canaux = [int(hexa[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canaux]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    a, b = luminance(avant_plan), luminance(arriere_plan)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)
