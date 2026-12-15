"""`svelte-check` tourne une fois par passage de CI (#3453).

Trois contrôles (`lint:a11y`, `lint:css-orphelin`, `lint:libelles`) et l'étape de types
le relançaient chacun : 44 à 71 s du job « Build SvelteKit ». Ils lisent désormais le
rapport que `front/scripts/lib-svelte-check.mjs` garde, lié à l'empreinte des sources
(son `--selftest` éprouve la garde : une exécution pour deux lectures, relancé dès
qu'une source change). Ce test tient le BRANCHEMENT : aucune étape de `ci.yml` ne
lance `svelte-check` autrement que par ce module.
"""

import json
import re

import yaml

from tests.conftest import racine_depot

RACINE = racine_depot()
CI = RACINE / ".github" / "workflows" / "ci.yml"
PAQUET = RACINE / "front" / "package.json"
#  `lib-svelte-check.mjs` (le module) et les commentaires du bloc ne lancent rien.
_LANCE_SVELTE_CHECK = re.compile(r"(?<![\w-])svelte-check(?![\w.-])|npm run check(?![:\w-])")


def lancements_directs(flux: dict) -> list[str]:
    """PURE. Les étapes qui lancent `svelte-check` hors du rapport partagé."""
    return [
        f"{nom} › {etape.get('name', '?')}"
        for nom, job in flux["jobs"].items()
        for etape in job.get("steps") or []
        if any(
            _LANCE_SVELTE_CHECK.search(ligne)
            for ligne in str(etape.get("run", "")).splitlines()
            if not ligne.lstrip().startswith("#")
        )
    ]


def test_aucune_etape_ne_relance_svelte_check():
    flux = yaml.safe_load(CI.read_text(encoding="utf-8"))
    assert not lancements_directs(flux), lancements_directs(flux)
    scripts = json.loads(PAQUET.read_text(encoding="utf-8"))["scripts"]
    assert scripts["check:types"] == "node scripts/lib-svelte-check.mjs --types"
    types = [
        e
        for job in flux["jobs"].values()
        for e in job.get("steps") or []
        if e.get("name") == "Vérification des types (svelte-check)"
    ]
    assert [e["run"] for e in types] == ["npm run check:types"]


def test_le_controle_voit_un_lancement_direct():
    #  La forme d'avant #3453, et ses variantes.
    for run in ("npm run check", "npx svelte-check --tsconfig ./tsconfig.json"):
        assert lancements_directs({"jobs": {"j": {"steps": [{"name": "x", "run": run}]}}})
    assert not lancements_directs(
        {"jobs": {"j": {"steps": [{"run": "npm run check:types && npm run check-ci"}]}}}
    )
    module = "# svelte-check, couleurs retirées\nnode scripts/lib-svelte-check.mjs --selftest"
    assert not lancements_directs({"jobs": {"j": {"steps": [{"run": module}]}}})
