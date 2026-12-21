"""Un fichier du volume `uploads` ne s'efface que par `stockage().supprimer` (#3878).

C'est elle qui note l'effacement dans la base, pour que le pair le rejoue
(`utils/effacements`) : un `unlink` direct effacerait sur l'actif seul, et le fichier
reviendrait avec le pair à la bascule. Deux effacements du logo le faisaient
(`routers/config_logo.py`) ; ils passent par la porte depuis #3878.

Les exceptions effacent HORS du volume ; chacune dit où. Une exception qui ne sert plus
fait échouer le contrôle : elle se retire.
"""

from __future__ import annotations

import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"

#: Un effacement de fichier écrit en Python.
EFFACEMENT = re.compile(r"\.unlink\(|\bos\.remove\(|\bos\.unlink\(|\brmtree\(")

#: Les modules qui effacent hors du volume `uploads`, et où.
HORS_DU_VOLUME = {
    "utils/stockage.py": "la porte elle-même : `StockageDisque.supprimer`",
    "utils/backup.py": "la rotation des sauvegardes, dans leur propre dossier",
    "utils/manuel_pdf_cache.py": "le cache du manuel, dans le volume `app_data`",
    "routers/admin/export_copropriete.py": "la rotation des exports, dans leur dossier",
    "utils/import_copropriete.py": "l'archive temporaire d'une vérification d'export",
}


def _effaceurs() -> set[str]:
    return {
        f.relative_to(APP).as_posix()
        for f in APP.rglob("*.py")
        if EFFACEMENT.search(f.read_text(encoding="utf-8"))
    }


def test_aucun_effacement_hors_de_la_porte_du_stockage():
    hors_porte = sorted(_effaceurs() - set(HORS_DU_VOLUME))
    assert not hors_porte, (
        f"{hors_porte} efface(nt) un fichier sans `stockage().supprimer` : le pair le "
        "gardera (#3878). Passer par la porte, ou déclarer ici un effacement HORS du volume."
    )


def test_chaque_exception_sert_encore():
    perimees = sorted(set(HORS_DU_VOLUME) - _effaceurs())
    assert not perimees, f"{perimees} n'efface(nt) plus rien : retirer l'exception."


def test_le_releve_voit_chaque_forme():
    for ligne in ("p.unlink(missing_ok=True)", "os.remove(x)", "os.unlink(x)", "shutil.rmtree(d)"):
        assert EFFACEMENT.search(ligne), ligne
