"""Les navigateurs de Playwright sont gardés d'une tranche à l'autre (#3454).

Les paquets système l'étaient (#1865), pas les navigateurs : chacune des sept tranches
les retéléchargeait, 15 à 45 s par tranche. Un cache, une clé : la version de
Playwright installée (le navigateur suit la version, une montée repart d'un cache
vide), et le navigateur de la tranche.
"""

import yaml

from tests.conftest import racine_depot

CI = racine_depot() / ".github" / "workflows" / "ci.yml"
VERSION = "hashFiles('front/node_modules/playwright-core/package.json')"


def etapes_de_cache(flux: dict) -> list[dict]:
    return [
        e
        for job in flux["jobs"].values()
        for e in job.get("steps") or []
        if "actions/cache@" in str(e.get("uses", "")) and "playwright" in str(e.get("with"))
    ]


def test_les_navigateurs_et_les_paquets_sont_gardes_sur_la_version():
    (etape,) = etapes_de_cache(yaml.safe_load(CI.read_text(encoding="utf-8")))
    chemins = etape["with"]["path"].split()
    assert {"~/.cache/apt-playwright", "~/.cache/ms-playwright"} <= set(chemins), chemins
    cle = etape["with"]["key"]
    assert VERSION in cle and "matrix.tranche.navigateurs" in cle, cle
