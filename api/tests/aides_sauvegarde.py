"""Le dossier des sauvegardes d'un test, et les archives qu'on y pose (#3440).

Trois fichiers redirigeaient `settings.backup_dir` chacun pour soi, deux y posaient
leurs archives par la même boucle.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import get_settings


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
