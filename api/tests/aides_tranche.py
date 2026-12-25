"""Une tranche de la suite pytest : ce qu'elle joue, et le relevé qui permet de compter (#4063).

La suite durait 27 min sur un exécuteur ; elle est coupée en tranches, chacune sur le sien.
Ce greffon n'est chargé que par `mesure-postgresql.sh`, quand `PYTEST_TRANCHE` (« 2/5 »)
est posée : au poste, elle est absente et la suite se joue entière.

- **Répartir** : par FICHIER, pour ne payer qu'une fois ce qu'un module prépare ; chaque
  fichier, du plus fourni au moins fourni, va à la tranche la moins chargée. Les tests des
  autres tranches sont RETIRÉS de la collecte, jamais sautés (un saut fait échouer, #2952).
- **Relever**, dans `RAPPORT_TRANCHE` : la suite entière vue par cette tranche, ce qu'elle en
  retient, ce qu'elle a joué. `scripts/ci/compte_tranches.py` additionne les relevés et
  refuse un test absent, ou joué deux fois.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pytest


def tranche_de(texte: str) -> tuple[int, int]:
    """PURE. « 2/5 » → (2, 5). Toute autre forme est une erreur : jamais « tout » ni « rien »."""
    rang, _, sur = texte.partition("/")
    if not (rang.isdecimal() and sur.isdecimal() and 1 <= int(rang) <= int(sur)):
        raise ValueError(f"PYTEST_TRANCHE={texte!r} : « rang/nombre » attendu, par exemple 2/5")
    return int(rang), int(sur)


def fichier_de(identifiant: str) -> str:
    return identifiant.partition("::")[0]


def repartir(identifiants: list[str], sur: int) -> dict[str, int]:
    """PURE. Fichier → rang de sa tranche. La même réponse dans chaque processus et sur
    chaque exécuteur : elle ne dépend que de la suite, jamais de son ordre."""
    charges = [(0, rang) for rang in range(1, sur + 1)]
    places = {}
    comptes = Counter(map(fichier_de, identifiants))
    for fichier, nombre in sorted(comptes.items(), key=lambda c: (-c[1], c[0])):
        charge, rang = min(charges)
        charges[rang - 1] = (charge + nombre, rang)
        places[fichier] = rang
    return places


class Tranche:
    def __init__(self, config, rang: int, sur: int, dossier: Path):
        self.rang, self.sur, self.dossier = rang, sur, dossier
        self.ouvrier = getattr(config, "workerinput", {}).get("workerid")
        self.joues: set[str] = set()

    def ecrire(self, nom: str, contenu: dict) -> None:
        self.dossier.mkdir(parents=True, exist_ok=True)
        (self.dossier / f"{nom}-{self.rang}.json").write_text(
            json.dumps({"rang": self.rang, "sur": self.sur, **contenu}, ensure_ascii=False),
            encoding="utf-8",
        )

    #  En dernier : après le retrait des tests « du poste » et la sélection `-m`.
    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, config, items):
        suite = [item.nodeid for item in items]
        places = repartir(suite, self.sur)
        retires = [i for i in items if places[fichier_de(i.nodeid)] != self.rang]
        items[:] = [i for i in items if places[fichier_de(i.nodeid)] == self.rang]
        if retires:
            config.hook.pytest_deselected(items=retires)
        #  Tous les ouvriers collectent la même suite (xdist l'exige) : un seul l'écrit.
        if self.ouvrier in (None, "gw0"):
            self.ecrire("collecte", {"suite": suite, "retenus": [i.nodeid for i in items]})

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or not report.passed:
            self.joues.add(report.nodeid)

    def pytest_sessionfinish(self):
        if self.ouvrier is None:
            self.ecrire("joues", {"joues": sorted(self.joues)})


def pytest_configure(config):
    try:
        rang, sur = tranche_de(os.environ.get("PYTEST_TRANCHE", ""))
        dossier = Path(os.environ["RAPPORT_TRANCHE"])
    except (ValueError, KeyError) as erreur:
        raise pytest.UsageError(f"tranche de la suite : {erreur}") from erreur
    config.pluginmanager.register(Tranche(config, rang, sur, dossier), "tranche-de-la-suite")
