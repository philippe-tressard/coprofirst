"""Ce qu'on lit avant de demander la suppression de son compte, dans les deux langues (#4203).

Les phrases ne se disaient qu'en français, dans une interface anglaise. Leur traduction est un
texte juridique, accepté au mot près : une phrase neuve ou retouchée n'en a pas, et la liste
entière redevient française — ce contrôle le refuse avant.
"""

from __future__ import annotations

import pytest

from app.utils import messages_api
from app.utils.demande_suppression import (
    CONSEQUENCES,
    CONSEQUENCES_DEMANDE,
    RAISONS,
    RETRAIT_CHEZ_LE_FOURNISSEUR,
    dire_dans_la_langue,
)
from app.utils.textes_legaux.publication import avis_de_traduction
from tests.aides_compose import RACINE

PHRASES = [
    *dict.fromkeys([*CONSEQUENCES, *CONSEQUENCES_DEMANDE]),
    *RETRAIT_CHEZ_LE_FOURNISSEUR.values(),
]
#: La liste des raisons partage la section, sans être une phrase du texte à accepter.
CHOIX = list(RAISONS.values())


@pytest.mark.parametrize("phrase", PHRASES)
def test_chaque_phrase_a_sa_traduction(phrase):
    traduite, code = messages_api.traduire(phrase, "en", "suppression")
    assert code, f"sans traduction acceptée (section `suppression`) : {phrase}"
    assert traduite != phrase and "{" not in traduite


def test_aucune_traduction_ne_survit_a_sa_phrase():
    lus = {messages_api.traduire(p, "en", "suppression")[1] for p in [*PHRASES, *CHOIX]}
    assert lus == {m.code for m in messages_api.catalogue("suppression").messages}


def test_le_francais_est_rendu_tel_quel_et_l_anglais_dit_ce_qui_fait_foi():
    assert dire_dans_la_langue(PHRASES, "fr") == PHRASES
    anglais = dire_dans_la_langue(PHRASES, "en")
    assert len(anglais) == len(PHRASES) + 1
    assert anglais[-1] == avis_de_traduction("en")


def test_une_phrase_sans_traduction_laisse_tout_en_francais():
    avec = [*PHRASES, "Une phrase ajoutée hier."]
    assert dire_dans_la_langue(avec, "en") == avec


def test_le_site_dit_la_meme_reserve_sous_ses_textes():
    """Le profil et l'inscription portent la leur : front et API ne partagent aucun fichier."""
    catalogue = (RACINE / "front/src/lib/i18n/en/profil.ts").read_text("utf-8")
    assert avis_de_traduction("en") in " ".join(catalogue.split())
