"""Le motif qu'une règle rend, levé en refus, est au catalogue (#3307).

`test_messages_api.py` lit chaque refus écrit au point de levée. Un refus levé par une
variable (`raise HTTPException(422, refus)`) y était `dynamique` : déclaré, sous plafond,
sans que rien dise si sa phrase se traduisait. Quand la variable vient d'une règle qui rend
une phrase écrite, `aides_sources_refus` relit cette règle : chacune de ses phrases doit être
au catalogue, et la levée sort de `DYNAMIQUES`.
"""

from __future__ import annotations

import pytest

from app.utils import messages_api
from tests.aides_messages_api import arguments_des_portes, details_leves
from tests.aides_sources_refus import (
    SOURCES_DES_MOTIFS,
    Source,
    producteurs_non_relus,
    textes_des_sources,
)


@pytest.fixture(scope="module")
def dynamiques():
    return {d.cle for d in details_leves() + arguments_des_portes() if d.nature == "dynamique"}


def test_la_lecture_suit_les_formes_d_une_regle():
    """Le cas zéro : un tuple, une constante, une f-string et un appel suivi se lisent."""
    textes, illisibles = textes_des_sources(
        "routers/patrimoine_branche.py", (Source("refus_deplacement"),)
    )
    assert not illisibles, illisibles
    assert ("phrase", "Ce périmètre est déjà au premier niveau.") in textes
    assert ("gabarit", "Sens inconnu : {sens}.") in textes


@pytest.mark.parametrize("cle", sorted(SOURCES_DES_MOTIFS))
def test_chaque_motif_d_une_regle_est_au_catalogue(cle, dynamiques):
    assert cle in dynamiques, f"{cle} : la levée n'existe plus, retirer l'entrée"
    textes, illisibles = textes_des_sources(cle.split(":", 1)[0], SOURCES_DES_MOTIFS[cle])
    assert not illisibles, f"{cle} : formes que la lecture ne sait pas suivre : {illisibles}"
    assert textes, f"{cle} : aucune phrase relue — la lecture ne voit pas la règle"
    absentes = sorted(t for _, t in textes if t not in messages_api.catalogue().par_phrase)
    assert not absentes, (
        f"{cle} : motifs absents de `utils/messages_api.json` (section messages) — "
        f"ajouter la phrase française, son anglais et un code : {absentes}"
    )


def test_la_completude_voit_un_producteur_oublie():
    """Le cas zéro : la levée de `config.py` sans ses validateurs est refusée."""
    sans = (Source("reglages.refus_d_ecriture"), Source("refus_d_activation"))
    assert "whatsapp.refus_adresse_bridge" in producteurs_non_relus("routers/config.py:refus", sans)


@pytest.mark.parametrize("cle", sorted(SOURCES_DES_MOTIFS))
def test_chaque_producteur_d_un_motif_est_relu(cle):
    manquants = producteurs_non_relus(cle, SOURCES_DES_MOTIFS[cle])
    assert not manquants, (
        f"{cle} : ces fonctions produisent le motif sans être déclarées dans "
        f"`SOURCES_DES_MOTIFS` (`aides_sources_refus`) : {manquants}"
    )
