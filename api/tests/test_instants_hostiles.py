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

import ast
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlmodel import SQLModel

from app.models import core as _modeles  # noqa: F401 — enregistre les tables
from app.registre import modeles as _registre  # noqa: F401 — et celles du registre
from app.utils import horloge
from tests.aides_horloge import INSTANTS_HOSTILES, figer
from tests.aides_sources import sources_api

#: Ce qui fait l'hostilité de chaque instant, à Paris : le mois et l'heure locale.
MOIS_ET_HEURE_DE_PARIS = {"hiver-23h30": (12, 23, 30), "ete-00h30": (7, 0, 30)}

#: Les gels de l'horloge écrits sans `figer` : leurs lignes neuves portent encore l'heure
#: réelle. Ne fait que baisser, fichier par fichier, jusqu'à disparaître (#4467).
GELS_DIRECTS: dict[str, int] = {
    "aides_sortie_future.py": 1,
    "test_copropriete_fiche.py": 1,
    "test_entretien_periodique.py": 1,
    "test_etat_taches.py": 1,
    "test_export_imports.py": 1,
    "test_flux_periode.py": 1,
    "test_horloge.py": 1,
    "test_purges_quotidiennes.py": 3,
    "test_push_relais.py": 1,
    "test_registre_plafond.py": 2,
    "test_registre_suspension.py": 1,
    "test_reglages_appliques.py": 1,
    "test_reglages_un_seul_niveau.py": 2,
    "test_sauvegarde_base_serveur.py": 1,
    "test_sauvegarde_nom_heure_locale.py": 1,
    "test_schemas_jetables_perimes.py": 2,
    "test_telemetrie_agregation.py": 1,
    "test_telemetrie_appareils.py": 3,
    "test_telemetrie_bornes.py": 1,
    "test_telemetrie_canaux.py": 3,
    "test_telemetrie_presence.py": 1,
    "test_telemetrie_tableau.py": 3,
}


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
    avant = horloge.maintenant()  # pas l'heure de la machine : la nuit, elle est avancée (#4464)
    with pytest.MonkeyPatch.context() as mp:
        figer(mp, datetime(2001, 1, 1))
        assert horloge.maintenant() == datetime(2001, 1, 1)
    assert 0 <= (horloge.maintenant() - avant).total_seconds() < 60


def gels_directs(source: str) -> int:
    """PURE. Combien de fois `source` remplace `horloge.maintenant` au lieu d'appeler `figer`."""

    def gele(noeud: ast.AST) -> bool:
        if isinstance(noeud, ast.Assign):
            return any(ast.unparse(c).endswith("horloge.maintenant") for c in noeud.targets)
        if not (isinstance(noeud, ast.Call) and noeud.args):
            return False
        if ast.unparse(noeud.func).split(".")[-1] not in ("setattr", "patch", "object"):
            return False
        cible, *nom = [a.value if isinstance(a, ast.Constant) else None for a in noeud.args[:2]]
        return cible == "app.utils.horloge.maintenant" or (
            ast.unparse(noeud.args[0]).split(".")[-1] == "horloge" and nom == ["maintenant"]
        )

    return sum(gele(n) for n in ast.walk(ast.parse(source)))


def test_le_detecteur_des_gels_directs():
    assert gels_directs('monkeypatch.setattr(horloge, "maintenant", lambda: x)') == 1
    assert gels_directs('mp.setattr("app.utils.horloge.maintenant", lambda: x)') == 1
    assert gels_directs('mock.patch.object(horloge, "maintenant", f)') == 1
    assert gels_directs("horloge.maintenant = f") == 1
    assert not gels_directs("figer(monkeypatch, instant)")
    assert not gels_directs('monkeypatch.setattr(horloge.maintenant, "__code__", code)')
    assert not gels_directs('monkeypatch.setattr(horloge, "aujourd_hui", lambda: jour)')
    assert not gels_directs(
        "# monkeypatch.setattr(horloge, 'maintenant', f)\nx = horloge.maintenant()"
    )


def test_aucun_gel_direct_de_plus():
    comptes = {
        f.name: gels_directs(source)
        for f, source in sources_api("tests", minimum=500)
        if f.name != Path(__file__).name
    }
    trouves = {nom: n for nom, n in sorted(comptes.items()) if n}
    assert trouves == GELS_DIRECTS, (
        "Figer l'horloge par `figer(monkeypatch, instant)` (`aides_horloge`), pas par un "
        "`setattr` : les dates par défaut des modèles resteraient à l'heure réelle. "
        "Un gel retiré baisse `GELS_DIRECTS`."
    )
