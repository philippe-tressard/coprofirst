#!/usr/bin/env python3
"""Le verdict des tranches de la suite pytest, sous le nom du contrôle requis (#4063).

POURQUOI — la suite est coupée en tranches (`api/tests/aides_tranche.py`). Couper ouvre deux
faux verts : une tranche qui manque sans que personne le voie, et un test qui ne tombe dans
aucune. Le job qui porte le nom requis par `main` passe donc par ici, deux fois :

    compte_tranches.py decider             # les résultats des jobs → vert, rouge, ou « compter »
    compte_tranches.py compter <dossier>   # les relevés des tranches → la suite entière, ou rouge

DÉCIDER — `CONTROLES`, `TRANCHES` : les `needs.*.result` ; `DEJA_VERT` = oui : l'arbre a déjà
été jugé vert (`arbre_deja_vert.py`), = lot : le lot a joué cette suite à la version près
(`arbre_du_lot.py`), et les contrôles, qui lisent la version, sont verts ici ; `SUITE_DUE` =
false : un autre workflow joue la suite pour cet événement, = nuit : la suite à l'heure avancée
est due même sur un arbre déjà jugé (#4464). Hors de ces cas nommés, tout ce qui n'est pas
`success` est rouge : échec, annulation, saut, valeur vide.

COMPTER — les relevés de TOUTES les tranches (1 à N), qui ont vu la même suite ; chaque test
de la suite retenu par une tranche et une seule, et réellement joué. Un relevé absent ou
illisible est rouge : rien n'est supposé (`standards/04` §1).

Appelé par `.github/actions/verdict-pytest`. 🔒 `api/tests/test_tranches_pytest.py`.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path
from statistics import median

#: Les tests nommés dans un message, au plus : une suite manquante ne noie pas le journal.
NOMMES = 10
#: Pour cent, une fois ôtée la vitesse des exécuteurs.
EXCES_TOLERE = 20
#: Pour juger la vitesse d'un exécuteur : des fichiers d'au moins 5 s, et une dizaine.
SECONDES_COMPARABLES = 5
FICHIERS_COMPARABLES = 10


def decider(
    controles: str, tranches: str, due: str, deja_vert: str
) -> tuple[bool, str]:
    """PURE. (vert ?, raison). « compter » : vert à ce stade, les relevés restent à lire."""
    if due == "nuit":
        #  Les contrôles ont pu sauter (arbre jugé) ; les tranches, jamais : sautées, la nuit
        #  n'aurait rien mesuré sous un vert.
        if controles == "skipped" and deja_vert == "oui":
            controles = "success"
        deja_vert = ""
    if deja_vert == "oui" and controles == tranches == "skipped":
        return (
            True,
            "arbre déjà jugé vert : le job « Arbre déjà jugé ? » nomme l'exécution",
        )
    if controles != "success":
        return (
            False,
            f"les contrôles Python ne sont pas verts ({controles or 'résultat absent'})",
        )
    if tranches == "success":
        return True, "compter"
    if tranches == "skipped" and deja_vert == "lot":
        return True, "suite déjà jouée par le lot, à la version près"
    if tranches == "skipped" and due == "false":
        return (
            True,
            "la suite se joue dans « Suite pytest sur PostgreSQL » pour cet événement",
        )
    return (
        False,
        f"au moins une tranche de la suite n'est pas verte ({tranches or 'absent'})",
    )


def _apercu(tests) -> str:
    noms = sorted(tests)
    return ", ".join(noms[:NOMMES]) + (f"… ({len(noms)})" if len(noms) > NOMMES else "")


def compter(collectes: list[dict], joues: list[dict]) -> list[str]:
    """PURE. Les fautes : vide quand les tranches additionnées sont la suite entière."""
    if not collectes:
        return ["aucun relevé de tranche : rien n'a été compté"]
    sur = collectes[0]["sur"]
    attendus = list(range(1, sur + 1))
    fautes = [
        f"relevés « {quoi} » des tranches {rangs}, attendus {attendus}"
        for quoi, rangs in (
            ("collecte", sorted(c["rang"] for c in collectes)),
            ("joués", sorted(j["rang"] for j in joues)),
        )
        if rangs != attendus
    ]
    if any(r["sur"] != sur for r in collectes + joues):
        fautes.append("les tranches ne s'accordent pas sur leur nombre")
    suite = set(collectes[0]["suite"])
    if not suite:
        fautes.append("la suite collectée est vide")
    for c in collectes[1:]:
        if ecart := suite ^ set(c["suite"]):
            fautes.append(
                f"la tranche {c['rang']} a vu une autre suite : {_apercu(ecart)}"
            )
    for quoi, listes in (
        ("retenu", [c["retenus"] for c in collectes]),
        ("joué", [j["joues"] for j in joues]),
    ):
        vus = Counter(t for liste in listes for t in liste)
        if manquants := suite - set(vus):
            fautes.append(f"{quoi} par aucune tranche : {_apercu(manquants)}")
        if doubles := {t for t, n in vus.items() if n > 1}:
            fautes.append(f"{quoi} par plusieurs tranches : {_apercu(doubles)}")
        if etrangers := set(vus) - suite:
            fautes.append(f"{quoi} hors de la suite : {_apercu(etrangers)}")
    return fautes


def vitesse(releve: dict) -> float | None:
    """PURE. La lenteur de l'exécuteur d'une tranche : la médiane de durée relevée / durée
    prévue, sur les fichiers qui comptent. Du simple au double entre deux exécuteurs d'une
    même CI (29/12/2026) : sans elle, une machine lente se lit comme un mauvais coût.
    `None` : trop peu de fichiers pour le dire."""
    durees, prevues = releve.get("durees", {}), releve.get("prevues", {})
    rapports = [
        durees[f] / prevu
        for f, prevu in prevues.items()
        if prevu >= SECONDES_COMPARABLES and durees.get(f)
    ]
    return median(rapports) if len(rapports) >= FICHIERS_COMPARABLES else None


def equilibre(joues: list[dict]) -> str:
    """PURE. Ce que la tranche la plus chargée porte de plus que la moyenne, à machine égale.
    Un constat, jamais un rouge : la suite est juste, seule son attente s'allonge."""
    vitesses = [vitesse(j) for j in joues]
    if not vitesses or None in vitesses:
        return "équilibre des tranches INCONNU : trop peu de durées dans un relevé"
    charges = [sum(j["durees"].values()) / v for j, v in zip(joues, vitesses)]
    exces = round(100 * (max(charges) * len(charges) / sum(charges) - 1))
    suite = (
        f" — au-delà de {EXCES_TOLERE} %, refaire les coûts : `scripts/ci/durees_tranches.py`"
        if exces > EXCES_TOLERE
        else ""
    )
    lenteur = max(vitesses) / min(vitesses)
    return (
        f"tranche la plus chargée : {exces} % au-dessus de la moyenne, à machine égale "
        f"(exécuteurs : le plus lent {lenteur:.1f} fois le plus rapide){suite}"
    )


def lire(dossier: Path, nom: str) -> list[dict]:
    return [
        json.loads(f.read_text(encoding="utf-8"))
        for f in sorted(dossier.glob(f"{nom}-*.json"))
    ]


def _ecrire(variable: str, ligne: str) -> None:
    if chemin := os.environ.get(variable):
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(ligne + "\n")


def _rouge(raisons: list[str]) -> int:
    for raison in raisons:
        print(f"::error::Suite pytest : {raison}")
    return 1


def main(arguments: list[str]) -> int:
    if arguments == ["decider"]:
        cles = ("CONTROLES", "TRANCHES", "SUITE_DUE", "DEJA_VERT")
        vert, raison = decider(*(os.environ.get(c, "") for c in cles))
        if not vert:
            return _rouge([raison])
        _ecrire("GITHUB_OUTPUT", f"compter={'oui' if raison == 'compter' else 'non'}")
        print(f"✓ {raison}")
        return 0
    if len(arguments) == 2 and arguments[0] == "compter":
        dossier = Path(arguments[1])
        try:
            collectes, joues = lire(dossier, "collecte"), lire(dossier, "joues")
            fautes = compter(collectes, joues)
        except (OSError, ValueError, KeyError, TypeError) as erreur:
            return _rouge([f"relevé illisible — {erreur!r}"])
        if fautes:
            return _rouge(fautes)
        detail = " + ".join(str(len(j["joues"])) for j in joues)
        bilan = f"{detail} = {len(collectes[0]['suite'])} tests joués, la suite entière"
        ecart = equilibre(joues)
        print(f"✓ {bilan}\n{'::warning::' if 'refaire' in ecart else '· '}{ecart}")
        _ecrire(
            "GITHUB_STEP_SUMMARY", f"**Suite pytest, {len(joues)} tranches** : {bilan} ; {ecart}"
        )
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
