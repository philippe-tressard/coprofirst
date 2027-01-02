"""Les tables des demandes de badge que le site PUBLIE — confrontées à ce que l'API sert (#4493).

`/acces/mes-commandes` sert un `suivi` et son libellé, `/acces/demandes/{id}` la `cle` de chaque
étape ; la pastille de l'un et le titre de l'autre vivent dans le front, et les apps les lisent
dans `front/tables-clients.json`. Un code servi sans entrée publiée se peindrait en gris, ou
s'afficherait sans titre, sans un mot.

`npm run lint:tables-clients` tient la publication égale à la source du site ; ici, la
publication couvre l'API, dans les deux sens.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import get_args

from app.utils.demandes_acces.schemas import Etape
from app.utils.demandes_acces.suivi import LIBELLES_SUIVI, Suivi
from app.utils.types_acces import TYPES_ACCES

FRONT = Path(__file__).resolve().parents[2] / "front"
TABLES = json.loads((FRONT / "tables-clients.json").read_text(encoding="utf-8"))["tables"]


def _publiee(nom: str) -> dict:
    return TABLES.get(nom, {}).get("valeur", {})


def test_chaque_suivi_servi_a_sa_teinte_publiee_et_aucune_autre():
    servis = set(get_args(Suivi))
    #  Cas zéro : le type lu est bien celui du suivi.
    assert {"recue", "refusee"} <= servis
    assert set(LIBELLES_SUIVI) == servis
    teintes = _publiee("teintesSuiviDemandeAcces")
    assert set(teintes) == servis
    assert all(t.startswith("badge-") for t in teintes.values())


def test_chaque_etape_servie_a_son_titre_publie_et_aucun_autre():
    titres = _publiee("titresEtapesDemandeAcces")
    etapes = set(get_args(Etape))
    assert {"ancien", "facturation"} <= etapes
    assert set(titres.get("etapes", {})) == etapes
    #  Sans site réglé, le titre de l'étape « site » se choisit par type demandé.
    assert set(titres.get("sansSite", {})) == set(TYPES_ACCES)
