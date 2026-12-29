#!/usr/bin/env python3
"""Le coût d'un test, fichier par fichier : ce qui équilibre les tranches de la suite pytest.

POURQUOI — les tranches se répartissaient au nombre de tests ; un test qui pose un schéma en
coûte cent autres, et la CI attendait la tranche qui en recevait le plus. Chaque tranche
relève désormais la durée de ses fichiers (`api/tests/aides_tranche.py`), et ce script en
tire `api/tests/durees_fichiers.json`.

    durees_tranches.py                 # le dernier run vert de « Suite pytest sur PostgreSQL »
    durees_tranches.py --run <id>      # un run nommé
    durees_tranches.py --dossier <d>   # des relevés déjà téléchargés

QUAND — `compte_tranches.py` le demande quand la tranche la plus longue s'écarte trop de la
moyenne. Un relevé absent, vide ou incomplet n'écrit RIEN (`standards/04` §1).
Ce fichier généré n'est jamais édité à la main. 🔒 `api/tests/test_tranches_pytest.py`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from compte_tranches import compter, lire, vitesse

COUTS = Path(__file__).resolve().parents[2] / "api" / "tests" / "durees_fichiers.json"
#: Le seul workflow dont les tranches jouent TOUTE la suite, balayages compris.
WORKFLOW = "postgresql.yml"


def couts(joues: list[dict]) -> dict[str, int]:
    """PURE. Fichier → millisecondes par test, au moins une, à machine égale : chaque tranche
    est ramenée à la vitesse de son exécuteur, sans quoi une machine lente se lirait dans le
    coût de ses fichiers — et la répartition suivante la compenserait à tort."""
    durees: Counter[str] = Counter()
    for j in joues:
        if (lenteur := vitesse(j)) is None:
            raise ValueError(f"tranche {j['rang']} : vitesse de l'exécuteur INCONNUE")
        durees.update({f: d / lenteur for f, d in j["durees"].items()})
    nombres = Counter(t.partition("::")[0] for j in joues for t in j["joues"])
    return {
        f: max(1, round(1000 * durees[f] / n)) for f, n in sorted(nombres.items())
    }


def _gh(*arguments: str) -> str:
    return subprocess.run(
        ["gh", *arguments], check=True, capture_output=True, text=True
    ).stdout


def _telecharger(run: str | None, dossier: str) -> None:
    if not run:
        lus = _gh(
            *("run", "list", "--workflow", WORKFLOW, "--status", "success"),
            *("--limit", "1", "--json", "databaseId", "--jq", ".[].databaseId"),
        )
        run = lus.strip()
        if not run:
            raise ValueError(f"aucun run vert de {WORKFLOW}")
    print(f"· relevés du run {run}")
    _gh("run", "download", run, "--pattern", "tranche-pytest-*", "--dir", dossier)


def main() -> int:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--run")
    options.add_argument("--dossier")
    choix = options.parse_args()
    with tempfile.TemporaryDirectory() as temporaire:
        try:
            dossier = choix.dossier or temporaire
            if not choix.dossier:
                _telecharger(choix.run, dossier)
            racines = {f.parent for f in Path(dossier).rglob("*-*.json")}
            collectes = [c for d in sorted(racines) for c in lire(d, "collecte")]
            joues = [j for d in sorted(racines) for j in lire(d, "joues")]
            if fautes := compter(collectes, joues):
                raise ValueError(" ; ".join(fautes))
            neufs = couts(joues)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as erreur:
            detail = getattr(erreur, "stderr", None) or erreur
            print(f"✗ INCONNU, rien n'est écrit : {detail}", file=sys.stderr)
            return 2
    COUTS.write_text(
        json.dumps(neufs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"✓ {COUTS.name} : {len(neufs)} fichiers de tests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
