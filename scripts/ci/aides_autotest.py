"""Les aides des autotests Python de `scripts/`, écrites une fois (audit du 13/12/2026, #3468).

`attendre()` et le `git()` d'un dépôt jetable étaient recopiés dans quatre et trois
scripts de `scripts/ci/`. Le pendant shell est `scripts/lib/lib-autotest.sh`.
🔒 `api/tests/test_aides_autotest.py` refuse une nouvelle copie.

Un script lancé par `python -I` n'a pas son dossier dans le chemin : il l'y met avant
d'importer, comme pour `scans_fichiers` :
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
"""

import subprocess


def attentes():
    """`(echecs, attendre)` : `attendre(libellé, obtenu, voulu)` note un écart dans `echecs`."""
    echecs = []

    def attendre(libelle, obtenu, voulu):
        if obtenu != voulu:
            echecs.append(f"{libelle} : obtenu {obtenu!r}, voulu {voulu!r}")

    return echecs, attendre


def git_jetable(dossier, *reglages):
    """Le `git` d'un dépôt jetable : auteur fictif, et les réglages `-c` donnés en plus."""
    options = ['-c', 'user.name=t', '-c', 'user.email=t@t']
    for reglage in reglages:
        options += ['-c', reglage]

    def git(*args):
        subprocess.run(['git', '-C', dossier, *options, *args], check=True, capture_output=True)

    return git
