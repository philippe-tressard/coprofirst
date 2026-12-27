"""L'inscription dit les durées de la purge et le responsable de la politique (#3303).

L'écran annonçait « Durée de résidence + 3 ans », qu'aucun code n'appliquait, et nommait le
conseil syndical responsable du traitement quand la politique disait le contraire.
"""

from __future__ import annotations

import re

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.utils.purge_comptes import regles
from tests.aides_compose import RACINE

_LIB = RACINE / "front/src/lib"
_DUREES = _LIB / "conservation-comptes.ts"
_ECRAN = _LIB / "components/InformationRgpd.svelte"
_NOMS = re.findall(r"export const (\w+) = (\d+);", _DUREES.read_text("utf-8"))


def test_la_copie_du_front_porte_quatre_durees():
    assert len(_NOMS) == 4, f"{_NOMS} : le contrôle ne mesure plus ce qu'il croit"


@pytest.mark.parametrize(("nom", "valeur"), _NOMS)
def test_chaque_duree_est_celle_de_la_purge(nom, valeur):
    assert int(valeur) == getattr(regles, nom)
    assert f"{{{nom}}}" in _ECRAN.read_text("utf-8")


def test_l_ecran_n_ecrit_ni_duree_ni_responsable():
    texte = _ECRAN.read_text("utf-8").split("<style>")[0].split("</script>")[1]
    assert re.findall(r"\d+\s*(?:ans?|mois|jours?)\b", texte) == []
    assert not re.search(r"administrateur|syndicat|syndic\b|\(CS", texte)


def test_la_politique_fournie_porte_la_rubrique_que_l_ecran_lit():
    texte = DEFAULT_LEGAL["politique_confidentialite"]
    assert re.search(r"<h2>[^<]*Responsable du traitement</h2><p>Le responsable", texte)
