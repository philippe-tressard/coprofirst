"""Le dossier des sauvegardes d'un test, et les archives qu'on y pose (#3440).

Trois fichiers redirigeaient `settings.backup_dir` chacun pour soi, deux y posaient
leurs archives par la même boucle.
"""

from __future__ import annotations

import io
import re
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import get_settings

#: Les gestes de la copie hors site : le Python de relecture (`relire_export`) y vit.
COPIE_HORS_SITE = (
    Path(__file__).resolve().parents[2] / "scripts" / "lib" / "lib-export-hors-site-copie.sh"
)


@pytest.fixture
def dossier(tmp_path, monkeypatch) -> Path:
    """`settings.backup_dir` redirigé vers un dossier jetable — lu par le contexte
    (`contexte.dossier_des_sauvegardes`, #2053)."""
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path))
    return tmp_path


def poser(dossier: Path, *noms: str) -> None:
    """Pose des archives factices sous ces noms."""
    for nom in noms:
        (dossier / nom).write_bytes(b"contenu")


def relire_avec_le_code_du_poste(archive: Path) -> list[list[str]]:
    """Le Python que la copie hors site exécute (`relire_export`), lancé sur `archive` :
    les lignes `table lues annoncées` qu'il rend (#3820 : deux tests le recopiaient)."""
    code = re.search(r"<<'PYTHON'\n(.*?)\nPYTHON\n", COPIE_HORS_SITE.read_text("utf-8"), re.DOTALL)
    assert code, "le code de relecture n'est plus dans lib-export-hors-site-copie.sh"
    sortie = subprocess.run(
        [sys.executable, "-", str(archive)],
        check=False,
        input=code.group(1),
        capture_output=True,
        text=True,
    )
    assert sortie.returncode == 0, sortie.stderr
    lignes = [li.split() for li in io.StringIO(sortie.stdout) if li.strip()]
    assert lignes, "aucune table relue : le contrôle du poste ne mesurerait rien"
    return lignes
