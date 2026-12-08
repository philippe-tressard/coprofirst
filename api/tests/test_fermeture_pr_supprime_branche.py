"""Une PR fermée sans fusion emporte sa branche distante (#2978).

`delete_branch_on_merge` ne vaut que pour une FUSION. Quand un lot reprend une
montée de Dependabot, la PR est fermée à la main (`reprendre-dependabot.py
--fermer`) : sans `--delete-branch`, sa branche restait sur le dépôt — sept
l'étaient le 23/11/2026, et faisaient croire des montées encore en attente.

Le contrôle lit chaque script suivi par git (`scripts/`, `.githooks/`,
`.github/`) : une ligne qui ferme une PR par `gh pr close` — commande shell ou
liste d'arguments Python, ou par l'enveloppe `g` du conducteur de MEP — porte
`--delete-branch` sur la même instruction.

Exception de FORME, pas de fichier : une fermeture suivie d'une réouverture
(`pr reopen` dans les lignes qui suivent) relance les workflows d'une PR dont
GitHub a perdu l'événement (#3290). La PR survit : sa branche — `dev` pour la PR
vers `main` — doit survivre aussi.
"""

from __future__ import annotations

import pathlib
import re

from tests.conftest import fichiers_versionnes

RACINE = pathlib.Path(__file__).resolve().parents[2]
PORTEE = ("scripts", ".githooks", ".github")

#: `gh pr close`, écrit en shell (`gh pr close 12`), par l'enveloppe `g` de
#: `conduire-mep.sh` (`g pr close 12`) ou en liste (`['gh', 'pr', 'close', …]`).
FERMETURE = re.compile(r"""\bgh?['"]?\s*,?\s*['"]?pr['"]?\s*,?\s*['"]?close\b""")
#: La réouverture qui fait d'une fermeture une RELANCE (#3290).
REOUVERTURE = re.compile(r"""\bpr['"]?\s*,?\s*['"]?reopen\b""")


def fermetures_sans_suppression(texte: str) -> list[int]:
    """Les lignes qui ferment une PR sans emporter sa branche. PURE.

    Une instruction peut se couper sur plusieurs lignes (`subprocess.run([…],` puis
    la suite) : on lit la ligne et les deux suivantes.
    """
    lignes = texte.splitlines()
    return [
        i + 1
        for i, ligne in enumerate(lignes)
        if FERMETURE.search(ligne)
        and not ligne.lstrip().startswith("#")
        and "--delete-branch" not in " ".join(lignes[i : i + 3])
        and not REOUVERTURE.search(" ".join(lignes[i : i + 3]))
    ]


def _scripts() -> list[pathlib.Path]:
    return [
        p for p in fichiers_versionnes(*PORTEE) if p.name.endswith((".py", ".sh", ".yml", ".yaml"))
    ]


def test_le_controle_sait_REFUSER():
    assert fermetures_sans_suppression("gh pr close 12 --comment x") == [1]
    assert fermetures_sans_suppression(
        "subprocess.run(['gh', 'pr', 'close', n,\n  '--comment', m])"
    ) == [1]
    assert fermetures_sans_suppression("gh pr close 12 --delete-branch") == []
    assert fermetures_sans_suppression("run(['gh', 'pr', 'close', n,\n '--delete-branch'])") == []
    assert fermetures_sans_suppression("# gh pr close : à la main") == []
    #  #3290 : l'enveloppe `g` du conducteur est lue ; la relance (fermer, ROUVRIR) garde sa branche.
    assert fermetures_sans_suppression('agir "x" g pr close "$n" >/dev/null') == [1]
    assert fermetures_sans_suppression('g pr close "$n"\ng pr reopen "$n"') == []
    assert fermetures_sans_suppression("gh pr close 7 && gh pr reopen 7") == []
    assert fermetures_sans_suppression("g pr close 7\n:\n:\ng pr reopen 7") == [1]


def test_toute_fermeture_de_pr_emporte_sa_branche():
    scripts = _scripts()
    assert len(scripts) > 50, f"{len(scripts)} script(s) lus — la portée a bougé"
    fautes = [
        f"{p.relative_to(RACINE)}:{n}"
        for p in scripts
        for n in fermetures_sans_suppression(p.read_text(encoding="utf-8", errors="replace"))
    ]
    assert not fautes, (
        "`gh pr close` sans `--delete-branch` — la branche distante survivrait à sa PR "
        f"(#2978) : {fautes}"
    )
    vus = [p for p in scripts if FERMETURE.search(p.read_text(encoding="utf-8", errors="replace"))]
    assert vus, "aucune fermeture de PR lue : le témoin (reprendre-dependabot.py) a disparu"
