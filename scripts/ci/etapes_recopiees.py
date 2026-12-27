#!/usr/bin/env python3
"""Les étapes de CI recopiées entre jobs et workflows, sous un plafond décroissant (#3471).

POURQUOI — `standards/02` : une notion, une source. Le 13/12/2026, « Alerte d'échec »
était écrite seize fois à l'identique, dans six workflows ; une correction de son
corps aurait dû se faire seize fois, et la dix-septième copie serait née d'un
copier-coller. Rien ne comptait ces copies : `clones_python.py` lit le code, pas
les workflows.

CE QUI SE COMPTE — chaque étape (`steps:`) des workflows de `.github/workflows`,
lue par YAML (les commentaires ne comptent pas), sans son `name` ni son `id` : deux
étapes au même corps et au nom différent restent une copie. Les COPIES sont la
somme, sur chaque groupe de corps identiques, de (taille − 1).

CE QUI NE SE COMPTE PAS — l'appel d'une action composite locale (`uses: ./…`) :
c'est la forme factorisée, et elle se répète par construction.

LE PLAFOND — le compte du jour. Au-dessus : une copie AJOUTÉE, refusée. En dessous :
le plafond se baisse dans le même lot, sinon la marge libérée resservirait à la
copie suivante (la mécanique de `clones_python.py`). Ce qui reste recopié est la
dette déclarée de #3471 : l'extraction du dépôt (une action locale ne se lit
qu'APRÈS elle), la mise en place de Python et de Node (le pré-vol du rejeu lit leur
version dans `with:`, `lib-ci-prevol.sh`), l'authentification au registre.

    python3 scripts/ci/etapes_recopiees.py          # mesure, code 0 | 1 | 2
    🔒 `api/tests/test_etapes_recopiees.py` (décision, cas zéro, mesure du dépôt)
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
#: 32 → 29 : les quatre installations de buildx, une action (#3649). 29 → 30 : l'extraction du
#: dépôt d'un job neuf, « Tests qui lisent la version » (#4215) — la part irréductible, ci-dessus.
PLAFOND = 30
IGNORES = ("name", "id")


def corps(etape: dict) -> str | None:
    """PURE. La clé de comparaison d'une étape ; None pour l'appel d'une action locale."""
    if str(etape.get("uses", "")).startswith("./"):
        return None
    return json.dumps(
        {k: v for k, v in etape.items() if k not in IGNORES}, sort_keys=True, ensure_ascii=False
    )


def groupes(workflows: dict[str, dict]) -> dict[str, list[str]]:
    """PURE. {corps: [« fichier:job », …]} pour chaque corps vu au moins deux fois."""
    vus: dict[str, list[str]] = defaultdict(list)
    for fichier, donnees in sorted(workflows.items()):
        for nom, job in ((donnees or {}).get("jobs") or {}).items():
            for etape in job.get("steps") or []:
                cle = corps(etape)
                if cle is not None:
                    vus[cle].append(f"{fichier}:{nom}")
    return {cle: lieux for cle, lieux in vus.items() if len(lieux) > 1}


def copies(groupes_: dict[str, list[str]]) -> int:
    return sum(len(lieux) - 1 for lieux in groupes_.values())


def verdict(mesure: int | None, plafond: int) -> tuple[int, str]:
    """PURE. (code, message) : 0 au plafond, 1 au-dessus ou en dessous, 2 inconnu."""
    if mesure is None:
        return 2, "INCONNU — aucun workflow lu : rien n'a été mesuré"
    if mesure > plafond:
        return 1, (
            f"{mesure} copies d'étape pour un plafond de {plafond} : copie AJOUTÉE. "
            "Factoriser (action composite locale sous .github/actions/) plutôt que recopier."
        )
    if mesure < plafond:
        return (
            1,
            f"{mesure} copies d'étape sous le plafond de {plafond} : baisser PLAFOND à {mesure}.",
        )
    return 0, f"{mesure} copies d'étape, au plafond ({plafond})."


def lire_workflows(racine: Path = RACINE) -> dict[str, dict]:
    import yaml

    return {
        f.name: yaml.safe_load(f.read_text(encoding="utf-8"))
        for f in sorted((racine / ".github" / "workflows").glob("*.yml"))
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    workflows = lire_workflows()
    trouves = groupes(workflows)
    for cle, lieux in sorted(trouves.items(), key=lambda g: -len(g[1])):
        print(f"{len(lieux):>3} × {cle[:100]}")
    code, message = verdict(copies(trouves) if len(workflows) >= 8 else None, PLAFOND)
    print(("::error::" if code else "✓ ") + message)
    return code


if __name__ == "__main__":
    sys.exit(main())
