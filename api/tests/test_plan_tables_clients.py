"""Les teintes et les signes du plan que le site PUBLIE — confrontés à ce que l'API sert (#4048).

`/plan/niveaux*` sert une `teinte` par zone et une `nature` par signe ; les deux apps en
peignent la couleur et le pictogramme d'après `teintesPlan` et `signesPlan`
(`front/tables-clients.json`, tirées de `#lib/plan/teintes.ts` et `signes.ts`). Une valeur
servie sans entrée publiée se peindrait en partie commune, ou pas du tout, sans un mot.

`npm run lint:tables-clients` tient la publication égale à la source du site ; ici, la
publication couvre l'API, dans les deux sens.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from app.models.copropriete import NatureLot, TypeLot
from app.models.plan import NatureSigne, NatureZone
from app.utils.plan import mes_niveaux, niveaux

FRONT = Path(__file__).resolve().parents[2] / "front"
TABLES = json.loads((FRONT / "tables-clients.json").read_text(encoding="utf-8"))["tables"]
ICONES = json.loads((FRONT / "src/lib/icones-svg.json").read_text(encoding="utf-8"))

TEINTES = TABLES["teintesPlan"]["valeur"]
SIGNES = TABLES["signesPlan"]["valeur"]
JETONS = {f"var({nom})" for nom in TABLES["palettesResolues"]["valeur"]["seine"]["clair"]}


class _Lot:
    def __init__(self, nature: str | None = None, type_: str | None = None):
        self.nature, self.type = nature, type_


def _teintes_servies() -> set[str]:
    """Tout ce que `_teinte` peut rendre, et ce que « Mes lots » y ajoute."""
    lots = [_Lot(nature=n.value) for n in NatureLot] + [_Lot(type_=t.value) for t in TypeLot]
    servies = {
        niveaux._teinte(NatureZone.lot, [lot], ferme) for lot in lots for ferme in (True, False)
    }
    servies |= {niveaux._teinte(nature, [], False) for nature in NatureZone}
    return servies | {mes_niveaux.MON_LOT, mes_niveaux.AUTRE_LOT}


def test_chaque_teinte_servie_est_publiee():
    servies = _teintes_servies()
    #  Cas zéro ; `lot` : une zone de lot que rien ne rattache encore.
    assert {"box", "commune", "logement", "lot", "mon_lot"} <= servies
    assert set(TEINTES) == servies


def test_chaque_signe_servi_est_publie():
    assert set(SIGNES) == {n.value for n in NatureSigne}


def test_chaque_jeton_publie_a_sa_couleur_et_chaque_icone_son_trace():
    """Une app résout un jeton par `palettesResolues`, un nom Lucide par le catalogue du site."""
    lus = re.findall(r"var\([^)]*\)", json.dumps([TEINTES, SIGNES]))
    assert len(lus) >= 2 * len(TEINTES) + len(SIGNES)
    assert set(lus) <= JETONS
    assert {s["icone"] for s in SIGNES.values()} <= set(ICONES)


def test_une_couleur_melangee_se_publie_en_deux_jetons_et_une_part():
    """Ni `color-mix` ni autre calcul à interpréter : `fond`, puis `voile` à l'opacité `part`."""
    for code, teinte in TEINTES.items():
        for valeur in (teinte["fond"], teinte["trait"]):
            assert re.fullmatch(r"var\(--[a-z0-9-]+\)", valeur), (code, valeur)
    assert TEINTES["box"]["voile"] == {"teinte": "var(--fil-cyan)", "part": 0.35}
    #  Un voile posé à l'opacité `part` n'égale le mélange du site que sur deux couleurs opaques.
    for code, themes in TABLES["palettesResolues"]["valeur"].items():
        for theme, jetons in themes.items():
            for jeton in ("--fil-cyan", "--color-surface"):
                assert re.fullmatch(r"#[0-9a-f]{6}", jetons[jeton]), (code, theme, jeton)
