"""Le message d'une erreur de l'assistant IA, levé en refus, est au catalogue (#3307).

`HTTPException(400, str(exc))` sous un `except ErreurLLM` : chaque `raise ErreurLLM(...)`
de `app/` est relu (`aides_sources_exceptions`), et chacune de ses phrases a son anglais.
La réponse le traduit ensuite comme tout refus (`messages_api.traduire`).
"""

from __future__ import annotations

import pytest

from app.utils import messages_api
from tests.aides_sources_exceptions import (
    FRAGMENTS_FRANCAIS,
    SOURCES_DES_EXCEPTIONS,
    gardes_hors_classe,
    levees_de,
)

CLASSES = sorted(set(SOURCES_DES_EXCEPTIONS.values()))
#: Le cas zéro : sous ce plancher, la lecture a cessé de voir les levées.
PLANCHER_DES_LEVEES = 25


@pytest.mark.parametrize("classe", CLASSES)
def test_les_levees_sont_vues_et_toutes_relues(classe):
    levees = levees_de(classe)
    assert levees.nombre >= PLANCHER_DES_LEVEES, f"{levees.nombre} levée(s) vue(s)"
    assert levees.textes, "INCONNU : aucun message relu"
    assert not levees.illisibles, (
        "argument de `raise` que la lecture ne sait pas relire : le déclarer dans "
        f"`ARGUMENTS_RELUS` avec la règle qui le rend, ou écrire la phrase : {levees.illisibles}"
    )


@pytest.mark.parametrize("classe", CLASSES)
def test_chaque_message_est_au_catalogue_avec_son_anglais(classe):
    manquants = []
    for nature, texte in levees_de(classe).textes:
        connu = messages_api.catalogue("messages").par_phrase.get(texte)
        if connu is None or connu.anglais == texte:
            manquants.append(f"{nature} : {texte}")
    assert not manquants, "au catalogue (`messages`), avec son anglais : " + "\n".join(manquants)


def test_un_fragment_francais_dans_une_phrase_est_declare():
    """Le message d'une autre exception placé dans la phrase reste en français : la phrase
    anglaise serait à moitié française sans que personne l'ait décidé."""
    vus = {f for classe in CLASSES for f in levees_de(classe).fragments}
    assert vus == set(FRAGMENTS_FRANCAIS), (
        f"à déclarer : {sorted(vus - set(FRAGMENTS_FRANCAIS))} ; "
        f"déclarés sans objet : {sorted(set(FRAGMENTS_FRANCAIS) - vus)}"
    )


@pytest.mark.parametrize("cle", sorted(SOURCES_DES_EXCEPTIONS))
def test_chaque_garde_n_attrape_que_la_classe_declaree(cle):
    assert not gardes_hors_classe(cle, SOURCES_DES_EXCEPTIONS[cle])


def test_un_gabarit_garde_ses_valeurs_et_un_fragment_ne_se_compose_plus():
    """Les valeurs (un modèle, un délai, un fournisseur) restent ; « pour « … » » n'est
    plus un fragment collé à la phrase, qui se dit entière dans les deux langues. Le
    libellé d'un usage, texte du code, se traduit (`test_usages_ia_langue.py`, #3491)."""
    assert messages_api.traduire("Pas de réponse après 30 s.", "en")[0] == (
        "No response after 30 s."
    )
    assert (
        messages_api.traduire("Modèle « modele-x » introuvable chez Mistral.", "en")[0]
        == "Model “modele-x” not found at Mistral."
    )
