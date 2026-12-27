"""Autotest d'`arbre_du_lot.py` (#4215) : ce qui vaut preuve, et surtout ce qui n'en est pas."""

from __future__ import annotations

import json

from arbre_deja_vert import JOBS_REQUIS, WORKFLOW, juger
from arbre_du_lot import (
    E2E_AVANCEE,
    PAQUET,
    PREUVES,
    VERROU,
    ecart_de_version,
    sans_version,
)

A, B = "a" * 40, "b" * 40


def _paquet(version: str, **champs) -> str:
    return json.dumps({"name": "front", "version": version, **champs}, indent="\t") + "\n"


def _verrou(version: str, racine: str | None = None, dependance: str = "4.58.1") -> str:
    paquets = {
        "": {"name": "front", "version": racine or version},
        "node_modules/x": {"version": dependance},
    }
    objet = {"name": "front", "version": version, "lockfileVersion": 3, "packages": paquets}
    return json.dumps(objet, indent="\t") + "\n"


def _ecart(avant: dict, apres: dict) -> str | None:
    """Deux arbres décrits par {chemin: contenu, ou (mode, contenu)}."""
    blobs: dict[str, str] = {}

    def arbre(fichiers: dict) -> dict:
        rendu = {}
        for chemin, valeur in fichiers.items():
            mode, contenu = valeur if isinstance(valeur, tuple) else ("100644", valeur)
            blobs[f"sha-{contenu}"] = contenu
            rendu[chemin] = (mode, f"sha-{contenu}")
        return rendu

    return ecart_de_version(arbre(avant), arbre(apres), blobs.__getitem__)


def _cas_ecart() -> list[tuple[str, str | None, bool]]:
    avant = {PAQUET: _paquet("4.58.1"), VERROU: _verrou("4.58.1"), "api/a.py": "x"}
    apres = {PAQUET: _paquet("4.59.0"), VERROU: _verrou("4.59.0"), "api/a.py": "x"}
    script = {"scripts": {"build": "vite"}}
    return [
        ("la version seule", _ecart(avant, apres), True),
        ("un autre fichier modifié", _ecart(avant, {**apres, "api/a.py": "y"}), False),
        ("un fichier ajouté", _ecart(avant, {**apres, "api/b.py": "y"}), False),
        ("un fichier retiré", _ecart({**avant, "api/b.py": "y"}, apres), False),
        ("rien de changé", _ecart(avant, avant), False),
        ("le lock n'a pas suivi", _ecart(avant, {**apres, VERROU: avant[VERROU]}), False),
        (
            "un script ajouté avec la version",
            _ecart(avant, {**apres, PAQUET: _paquet("4.59.0", **script)}),
            False,
        ),
        (
            "une dépendance du lock montée, au numéro de la version",
            _ecart(avant, {**apres, VERROU: _verrou("4.59.0", dependance="4.59.0")}),
            False,
        ),
        (
            "le lock porte deux versions du projet",
            _ecart(avant, {**apres, VERROU: _verrou("4.59.0", racine="4.58.1")}),
            False,
        ),
        (
            "les deux fichiers ne s'accordent pas",
            _ecart(avant, {**apres, VERROU: _verrou("4.60.0")}),
            False,
        ),
        (
            "le mode a changé",
            _ecart(avant, {**apres, PAQUET: ("100755", _paquet("4.59.0"))}),
            False,
        ),
        (
            "une version qui n'est pas un semver",
            _ecart(avant, {**apres, PAQUET: _paquet("4.59.0-rc1"), VERROU: _verrou("4.59.0-rc1")}),
            False,
        ),
        ("un paquet illisible", _ecart(avant, {**apres, PAQUET: "{"}), False),
        (
            "les espaces ont changé",
            _ecart(avant, {**apres, PAQUET: _paquet("4.59.0") + "\n"}),
            False,
        ),
    ]


def _execution(event: str = "pull_request") -> dict:
    depot = {"id": 7}
    return {"path": WORKFLOW, "repository": depot, "head_repository": depot, "event": event}


def _jobs(tests_ordinaires: str, tests_avances: str, verdict: str = "success") -> list[dict]:
    regle = JOBS_REQUIS["e2e-frontend"]

    def tranche(nom: str, tests: str) -> dict:
        etapes = [{"name": regle["etape_tranche"], "conclusion": tests}]
        return {"name": regle["tranches"] + nom, "conclusion": "success", "steps": etapes}

    return [
        {"name": regle["nom"], "conclusion": verdict},
        tranche("Chromium 1/4", tests_ordinaires),
        tranche("WebKit, mise en page", tests_ordinaires),
        tranche("Chromium, deux ans plus tard 1/4", tests_avances),
    ]


def _cas_preuve() -> list[tuple[str, str | None, bool]]:
    def dit(jobs: list[dict], regle: dict | None, arbre: str = A) -> str | None:
        return juger("e2e-frontend", _execution(), jobs, arbre, True, A, 7, regle)

    ordinaire = PREUVES["e2e-ordinaire"][1]
    lot, mep = _jobs("success", "skipped"), _jobs("skipped", "success")
    sans_ordinaire = [j for j in lot if "Chromium 1/4" not in j["name"]][:1]
    return [
        ("le lot prouve les tranches ordinaires", dit(lot, ordinaire), True),
        ("le lot ne prouve pas la suite avancée", dit(lot, E2E_AVANCEE), False),
        ("le lot ne prouve pas la suite entière", dit(lot, None), False),
        ("🔴 la MEP qui a sauté n'est pas une preuve", dit(mep, ordinaire), False),
        ("la MEP prouve la suite avancée", dit(mep, E2E_AVANCEE), True),
        ("un autre arbre", dit(lot, ordinaire, B), False),
        ("aucune tranche ordinaire", dit(sans_ordinaire, ordinaire), False),
        ("un verdict rouge", dit(_jobs("success", "skipped", "failure"), ordinaire), False),
        ("des tests rouges", dit(_jobs("failure", "skipped"), ordinaire), False),
    ]


def lancer() -> int:
    neutre = sans_version(VERROU, _verrou("4.58.1"))
    cas = [*_cas_ecart(), *_cas_preuve()]
    echecs = [f"ÉCHEC — {n} : {m!r}" for n, m, vaut in cas if (m is None) != vaut]
    if neutre is None or '"version": "4.58.1"' not in neutre[0]:
        echecs.append("ÉCHEC — la dépendance au même numéro a perdu le sien")
    for e in echecs:
        print(e)
    print(f"selftest arbre_du_lot : {len(cas) + 1 - len(echecs)}/{len(cas) + 1} OK")
    return 1 if echecs else 0
