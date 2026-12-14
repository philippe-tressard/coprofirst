"""Deux règles écrites en deux lieux, que rien ne comparait (audit du 13/12/2026, #3469).

Chacune se dit « la même que » l'autre dans un commentaire ; ce test le vérifie :

- le hook `pre-commit` et le point 0a du pré-check (`lib-precheck-lot.sh`) jugent un
  retard « sans apport » par la même condition — sinon l'un autorise ce que l'autre
  refuse. Le hook ne peut rien sourcer pendant un commit : la comparaison se fait ici ;
- la liste blanche du nom d'une archive d'affaires : `nom_archive_affaires_valide`
  (`lib-export-hors-site.sh`, le poste) et `MOTIF_NOM` (`conservation_archive.py`,
  l'API) acceptent et refusent les mêmes noms — jugés sur une batterie, pas sur le texte.
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
HOOK = RACINE / ".githooks" / "pre-commit"
POINT_0A = RACINE / "scripts" / "lib" / "lib-precheck-lot.sh"
LIB_EXPORT = RACINE / "scripts" / "lib" / "lib-export-hors-site.sh"
API_ARCHIVE = RACINE / "api" / "app" / "utils" / "conservation_archive.py"

#: « l'amont n'apporte que ce que main contient, et nous descendons de main ».
CONDITION = re.compile(
    r'git diff --quiet "(?P<amont>[^"]+)" (?P<base>\S+) 2>/dev/null\s+&&\s+'
    r"git merge-base --is-ancestor (?P<ancetre>\S+) (?P<tete>\S+) 2>/dev/null"
)


def conditions(texte: str) -> list[tuple[str, str, str]]:
    """Chaque condition « sans apport » du texte, sans le nom de l'amont (propre à chacun)."""
    return [(m["base"], m["ancetre"], m["tete"]) for m in CONDITION.finditer(texte)]


def test_le_hook_et_le_point_0a_jugent_le_retard_par_la_meme_condition():
    hook = conditions(HOOK.read_text(encoding="utf-8"))
    point = conditions(POINT_0A.read_text(encoding="utf-8"))
    assert len(hook) == 1, f"{HOOK.name} : {len(hook)} condition « sans apport » lue(s), 1 attendue"
    assert len(point) == 1, f"{POINT_0A.name} : {len(point)} condition(s) lue(s), 1 attendue"
    assert hook == point, (
        f"le hook juge {hook}, le point 0a {point} — l'un autorise ce que l'autre refuse"
    )


def test_la_condition_se_lit_et_un_ecart_se_voit():
    sain = 'git diff --quiet "$u" origin/main 2>/dev/null && git merge-base --is-ancestor origin/main HEAD 2>/dev/null'
    assert conditions(sain) == [("origin/main", "origin/main", "HEAD")]
    assert conditions(sain.replace("HEAD", "dev")) != conditions(sain)
    assert conditions("git diff --quiet origin/main") == []


#: Noms jugés des deux côtés : il en faut d'acceptés et de refusés, sinon rien n'est prouvé.
CANDIDATS = (
    "affaires-2026.zip",
    "affaires-2026-12-14.zip",
    "affaires-a1-b2-c3.zip",
    "affaires-.zip",
    "affaires-2026-.zip",
    "affaires--2026.zip",
    "affaires-a--b.zip",
    "affaires-a-b-.zip",
    "affaires-2026-12--14.zip",
    "affaires-2026.ZIP",
    "Affaires-2026.zip",
    "affaires-2026.zip.sh",
    "../affaires-2026.zip",
    "affaires-2026/x.zip",
    "affaires-20 26.zip",
    "affaires-é.zip",
    "affaires-2026.zip\nx",
    "",
)


def _motif_de_l_api() -> re.Pattern[str]:
    arbre = ast.parse(API_ARCHIVE.read_text(encoding="utf-8"))
    for noeud in ast.walk(arbre):
        if (
            isinstance(noeud, ast.Assign)
            and any(isinstance(c, ast.Name) and c.id == "MOTIF_NOM" for c in noeud.targets)
            and isinstance(noeud.value, ast.Call)
        ):
            return re.compile(ast.literal_eval(noeud.value.args[0]))
    raise AssertionError(f"MOTIF_NOM introuvable dans {API_ARCHIVE.name}")


def _verdicts_du_poste(noms: tuple[str, ...]) -> list[bool]:
    programme = '. "$1"; shift; for n in "$@"; do nom_archive_affaires_valide "$n" && echo 1 || echo 0; done'
    sortie = subprocess.run(
        ["bash", "-c", programme, "_", str(LIB_EXPORT), *noms],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    assert len(sortie) == len(noms), f"{len(sortie)} verdict(s) du poste pour {len(noms)} noms"
    return [v == "1" for v in sortie]


def test_le_poste_et_l_api_acceptent_les_memes_noms_d_archive():
    api = [_motif_de_l_api().fullmatch(n) is not None for n in CANDIDATS]
    poste = _verdicts_du_poste(CANDIDATS)
    assert any(api) and not all(api), "la batterie doit compter des noms acceptés ET refusés"
    ecarts = [n for n, a, p in zip(CANDIDATS, api, poste, strict=True) if a != p]
    assert not ecarts, f"le poste et l'API divergent sur : {ecarts!r}"
