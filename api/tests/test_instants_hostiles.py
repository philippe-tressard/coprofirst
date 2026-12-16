"""Les instants hostiles de `aides_horloge` restent dans le futur (16/12/2026).

`heure_hostile` fige `horloge.maintenant()` sur ces instants ; mais un jeton d'accès émis à
l'heure figée est jugé par PyJWT sur l'horloge RÉELLE. Le soir d'hiver était écrit en date
absolue (15/12/2026, 22 h 30 UTC) : passé de quinze minutes, chaque jeton expirait à sa
naissance, et `test_l_export_suit_la_langue_du_compte[hiver-23h30]` rendait 401 sur toute
la file. Ce qui rend un instant hostile, c'est son mois et son heure ; jamais son année.
"""

from datetime import UTC, datetime

import pytest

from app.utils import horloge
from tests.aides_horloge import INSTANTS_HOSTILES

#: Ce qui fait l'hostilité de chaque instant, à Paris : le mois et l'heure locale.
MOIS_ET_HEURE_DE_PARIS = {"hiver-23h30": (12, 23, 30), "ete-00h30": (7, 0, 30)}


def _maintenant_reel() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


@pytest.mark.parametrize("cle", sorted(INSTANTS_HOSTILES))
def test_un_instant_hostile_reste_dans_le_futur(cle):
    assert INSTANTS_HOSTILES[cle] > _maintenant_reel(), (
        f"{cle} est passé : un jeton émis à cette heure est expiré à sa naissance"
    )


@pytest.mark.parametrize("cle", sorted(INSTANTS_HOSTILES))
def test_un_instant_hostile_garde_son_mois_et_son_heure_de_paris(cle):
    paris = horloge.a_paris(INSTANTS_HOSTILES[cle])
    assert (paris.month, paris.hour, paris.minute) == MOIS_ET_HEURE_DE_PARIS[cle]


def test_la_fixture_et_la_table_ont_les_memes_cles():
    assert set(MOIS_ET_HEURE_DE_PARIS) == set(INSTANTS_HOSTILES)
