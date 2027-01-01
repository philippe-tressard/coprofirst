"""La suite pytest se joue aussi deux ans plus tard, la nuit (#4464).

Le greffon est `tests/aides_avance.py`, le lanceur `scripts/ci/mesure-postgresql.sh`, le passage
`pytest-tranches` de `ci.yml`. Ce fichier tient ce qui rendrait la nuit verte sans rien mesurer :
une avance absente ou trop courte, un échec attendu qui nomme un essai disparu, un rouge muet.
Le verdict et la marque « arbre jugé vert » : `test_tranches_pytest.py`, `test_ci_arbre_deja_vert.py`.
"""

from __future__ import annotations

import ast
import re
from datetime import UTC, datetime, timedelta

import pytest

from app.models.core import Utilisateur
from app.utils import horloge
from tests.aides_avance import AVANCE_MINIMALE, ECHECS_ATTENDUS, avancer, jours_d_avance
from tests.aides_compose import RACINE, lire_yaml

CI = RACINE / ".github" / "workflows" / "ci.yml"
LANCEUR = RACINE / "scripts" / "ci" / "mesure-postgresql.sh"


@pytest.mark.parametrize("texte", ["", "0", "366", "-730", "7e2", "deux ans", "730.5", " 730"])
def test_une_avance_absente_ou_trop_courte_est_une_erreur(texte):
    with pytest.raises(ValueError, match="PYTEST_AVANCE_JOURS"):
        jours_d_avance(texte)


def test_l_avance_franchit_toujours_le_prochain_changement_d_annee():
    assert jours_d_avance(str(AVANCE_MINIMALE)) == AVANCE_MINIMALE
    for annee in (2027, 2028):  # 2028 : bissextile
        for jour in range(366):
            depart = datetime(annee, 1, 1) + timedelta(days=jour)
            assert (depart + timedelta(days=AVANCE_MINIMALE)).year > depart.year


def test_l_horloge_avancee_suit_partout_ou_l_application_la_lit(monkeypatch):
    #  Rend le corps d'origine à la sortie, quoi qu'il arrive.
    monkeypatch.setattr(horloge.maintenant, "__code__", horloge.maintenant.__code__)
    for nom in ("_AVANCE_JOURS", "_timedelta"):
        monkeypatch.setattr(horloge, nom, getattr(horloge, nom, None), raising=False)
    avancer(730)
    attendu = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=730)
    lues = (horloge.maintenant(), Utilisateur(nom="N", prenom="P", email="n@p.test").cree_le)
    for lue in lues:  # la seconde par un `default_factory` lu à l'import
        assert abs(lue - attendu) < timedelta(seconds=5)
    assert horloge.aujourd_hui() == horloge.jour_civil(lues[0])


def test_chaque_echec_attendu_nomme_un_essai_qui_existe_et_dit_pourquoi():
    assert ECHECS_ATTENDUS
    for essai, (exception, raison) in ECHECS_ATTENDUS.items():
        fichier, nom = essai.split("::")
        arbre = ast.parse((RACINE / "api" / fichier).read_text(encoding="utf-8"))
        assert nom in {n.name for n in arbre.body if isinstance(n, ast.FunctionDef)}, essai
        assert issubclass(exception, Exception) and exception is not Exception, essai
        assert len(raison) > 20, essai


def test_la_nuit_de_la_ci_joue_la_suite_avancee_et_elle_seule():
    job = lire_yaml(CI)["jobs"]["pytest-tranches"]
    (jours,) = re.findall(
        r"^\$\{\{ github\.event_name == 'schedule' && '(\d+)' \|\| '' \}\}$",
        job["env"]["PYTEST_AVANCE_JOURS"],
    )
    assert jours_d_avance(jours) >= AVANCE_MINIMALE
    assert job["steps"][-1]["uses"] == "./.github/actions/alerte-echec", "un rouge sans ticket"
    assert job["steps"][-1]["if"] == "failure()"


def test_le_lanceur_charge_le_greffon_et_rejoue_les_balayages():
    source = LANCEUR.read_text(encoding="utf-8")
    assert 'avance="${PYTEST_AVANCE_JOURS:-}"' in source
    assert "${avance:+-p tests.aides_avance}" in source
    assert 'selection_suite "${BALAYAGES_DEJA_JOUES:-}" "$avance"' in source
