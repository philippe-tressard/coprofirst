"""Une tranche de la suite pytest : ce qu'elle joue, et le relevé qui permet de compter (#4063).

La suite durait 27 min sur un exécuteur ; elle est coupée en tranches, chacune sur le sien.
Ce greffon n'est chargé que par `mesure-postgresql.sh`, quand `PYTEST_TRANCHE` (« 2/5 »)
est posée : au poste, elle est absente et la suite se joue entière.

- **Répartir** : par FICHIER — chacun remet la base partagée à neuf (`conftest`) : disperser
  ses tests la ferait remettre à neuf dans chaque tranche. Chaque fichier, du plus long au
  plus court, va à la tranche la moins chargée ; il pèse ses tests × leur coût mesuré
  (`durees_fichiers.json`). Au seul nombre de tests, la tranche la plus longue dépassait la
  moyenne de 34 % (21 CI) : un test qui pose un schéma coûte cent fois un test pur. Les
  tests des autres tranches sont RETIRÉS de la collecte, jamais sautés (un saut fait
  échouer, #2952).
- **Relever**, dans `RAPPORT_TRANCHE` : la suite entière vue par cette tranche, ce qu'elle en
  retient, ce qu'elle a joué, la durée de chaque fichier et celle qu'on en attendait.
  `scripts/ci/compte_tranches.py` additionne les relevés et refuse un test absent, ou joué deux fois ;
  `scripts/ci/durees_tranches.py` en tire les coûts.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pytest


#: Fichier → millisecondes par test, relevées en CI. Écrit par `durees_tranches.py`.
COUTS = Path(__file__).with_name("durees_fichiers.json")


def lire_couts() -> dict[str, int]:
    return json.loads(COUTS.read_text(encoding="utf-8"))


def tranche_de(texte: str) -> tuple[int, int]:
    """PURE. « 2/5 » → (2, 5). Toute autre forme est une erreur : jamais « tout » ni « rien »."""
    rang, _, sur = texte.partition("/")
    if not (rang.isdecimal() and sur.isdecimal() and 1 <= int(rang) <= int(sur)):
        raise ValueError(f"PYTEST_TRANCHE={texte!r} : « rang/nombre » attendu, par exemple 2/5")
    return int(rang), int(sur)


def fichier_de(identifiant: str) -> str:
    return identifiant.partition("::")[0]


def poids_des_fichiers(identifiants: list[str], couts: dict[str, int]) -> dict[str, int]:
    """PURE. Fichier → ses tests × leur coût. Un fichier que le relevé ne connaît pas prend
    le coût moyen des autres ; jamais zéro, qui les entasserait tous au même endroit."""
    moyen = max(1, sum(couts.values()) // len(couts)) if couts else 1
    return {
        fichier: nombre * max(1, couts.get(fichier, moyen))
        for fichier, nombre in Counter(map(fichier_de, identifiants)).items()
    }


def repartir(identifiants: list[str], sur: int, couts: dict[str, int]) -> dict[str, int]:
    """PURE. Fichier → rang de sa tranche. La même réponse dans chaque processus et sur
    chaque exécuteur : elle ne dépend que de la suite et des coûts, jamais de l'ordre."""
    charges = [(0, rang) for rang in range(1, sur + 1)]
    places = {}
    poids = poids_des_fichiers(identifiants, couts)
    for fichier, poids_du_fichier in sorted(poids.items(), key=lambda c: (-c[1], c[0])):
        charge, rang = min(charges)
        charges[rang - 1] = (charge + poids_du_fichier, rang)
        places[fichier] = rang
    return places


class Tranche:
    def __init__(self, config, rang: int, sur: int, dossier: Path):
        self.rang, self.sur, self.dossier = rang, sur, dossier
        self.ouvrier = getattr(config, "workerinput", {}).get("workerid")
        self.joues: set[str] = set()
        self.durees: Counter[str] = Counter()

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
        places = repartir(suite, self.sur, lire_couts())
        retires = [i for i in items if places[fichier_de(i.nodeid)] != self.rang]
        items[:] = [i for i in items if places[fichier_de(i.nodeid)] == self.rang]
        if retires:
            config.hook.pytest_deselected(items=retires)
        #  Tous les ouvriers collectent la même suite (xdist l'exige) : un seul l'écrit.
        if self.ouvrier in (None, "gw0"):
            self.ecrire("collecte", {"suite": suite, "retenus": [i.nodeid for i in items]})

    def pytest_runtest_logreport(self, report):
        self.durees[fichier_de(report.nodeid)] += report.duration
        if report.when == "call" or not report.passed:
            self.joues.add(report.nodeid)

    def pytest_sessionfinish(self):
        if self.ouvrier is None:
            durees = {f: round(d, 3) for f, d in sorted(self.durees.items())}
            #  Depuis les tests JOUÉS : sous xdist, le processus qui écrit n'a rien collecté.
            poids = poids_des_fichiers(sorted(self.joues), lire_couts())
            prevues = {f: poids.get(f, 0) / 1000 for f in durees}
            self.ecrire(
                "joues", {"joues": sorted(self.joues), "durees": durees, "prevues": prevues}
            )


def pytest_configure(config):
    try:
        rang, sur = tranche_de(os.environ.get("PYTEST_TRANCHE", ""))
        dossier = Path(os.environ["RAPPORT_TRANCHE"])
    except (ValueError, KeyError) as erreur:
        raise pytest.UsageError(f"tranche de la suite : {erreur}") from erreur
    config.pluginmanager.register(Tranche(config, rang, sur, dossier), "tranche-de-la-suite")
