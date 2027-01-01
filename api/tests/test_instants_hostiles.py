"""Les instants hostiles de `aides_horloge` restent dans le futur (16/12/2026).

`heure_hostile` fige `horloge.maintenant()` sur ces instants ; mais un jeton d'accès émis à
l'heure figée est jugé par PyJWT sur l'horloge RÉELLE. Le soir d'hiver était écrit en date
absolue (15/12/2026, 22 h 30 UTC) : passé de quinze minutes, chaque jeton expirait à sa
naissance, et `test_l_export_suit_la_langue_du_compte[hiver-23h30]` rendait 401 sur toute
la file. Ce qui rend un instant hostile, c'est son mois et son heure ; jamais son année.

Et une ligne créée sous l'horloge figée porte l'heure figée (#4462) : datée de l'heure réelle,
elle avait plus d'un an d'écart avec l'application dès le 1er janvier, et trois essais
d'ancienneté rougissaient jusqu'à l'été.
"""

from datetime import UTC, datetime

import pytest
from sqlmodel import SQLModel

from app.models import core as _modeles  # noqa: F401 — enregistre les tables
from app.registre import modeles as _registre  # noqa: F401 — et celles du registre
from app.utils import horloge
from tests.aides_horloge import INSTANTS_HOSTILES, figer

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


def _dates_par_defaut() -> dict[str, object]:
    """« Modele.champ » → la fabrique de sa date par défaut, pour toutes les tables."""
    familles, tables = [SQLModel], []
    while familles:
        filles = familles.pop().__subclasses__()
        familles += filles
        tables += [f for f in filles if hasattr(f, "__table__")]
    return {
        f"{t.__name__}.{nom}": champ.default_factory
        for t in tables
        for nom, champ in t.model_fields.items()
        if getattr(champ.default_factory, "__module__", None) == horloge.__name__
    }


def test_sous_l_horloge_figee_une_ligne_neuve_est_datee_de_l_heure_figee(heure_hostile):
    fabriques = _dates_par_defaut()
    assert len(fabriques) > 50, "le relevé ne lit plus les modèles : mesure muette"
    attendus = {heure_hostile, horloge.jour_civil(heure_hostile)}
    reelles = [champ for champ, fabrique in fabriques.items() if fabrique() not in attendus]
    assert not reelles, f"datés de l'heure réelle sous l'horloge figée : {reelles}"


def test_l_horloge_repart_apres_un_essai_fige():
    with pytest.MonkeyPatch.context() as mp:
        figer(mp, datetime(2001, 1, 1))
        assert horloge.maintenant() == datetime(2001, 1, 1)
    assert abs((horloge.maintenant() - _maintenant_reel()).total_seconds()) < 60
