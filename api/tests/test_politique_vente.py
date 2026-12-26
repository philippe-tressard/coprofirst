"""La politique et le texte remis à l'acheteur disent la vente d'un lot, mot pour mot (#4129)."""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.models.ventes import Vente
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.utils import vente_information
from tests import aides_textes_vente as acceptes

CLE = "politique_confidentialite"
POLITIQUES = {"fr": DEFAULT_LEGAL[CLE], "en": DEFAULT_LEGAL_EN[CLE]}


def _puces(html: str) -> list[str]:
    """Le texte de chaque puce et de chaque paragraphe, comme il se lit."""
    blocs = re.split(r"</?(?:li|p|ul|h2)[^>]*>", html)
    return [re.sub(r"<[^>]+>", "", b).replace("\xa0", " ").strip() for b in blocs]


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_la_politique_sert_les_textes_acceptes(langue):
    puces = _puces(POLITIQUES[langue])
    #  Deux puces entières, et trois passages posés dans une phrase publiée.
    for accepte in (acceptes.COLLECTE, acceptes.CONSERVATION):
        assert puces.count(accepte[langue]) == 1
    sans_compte = [p for p in puces if acceptes.PERSONNE_SANS_COMPTE[langue] in p]
    assert [p.split(":")[0].strip() for p in sans_compte] == [
        {"fr": "Personnes sans compte", "en": "People without an account"}[langue]
    ]
    historique = [p for p in puces if p.endswith(acceptes.HISTORIQUE_DU_BAIL[langue])]
    assert [p.split(":")[0].strip() for p in historique] == [
        {"fr": "Historique des baux et des lots loués", "en": "Lease history"}[langue]
    ]
    apres = {"fr": "effacement (art. 17), ", "en": "erasure (Art. 17), "}[langue]
    suite = {"fr": " portabilité (art. 20)", "en": " portability (Art. 20)"}[langue]
    attendu = apres + acceptes.LIMITATION[langue] + suite
    assert sum(attendu in p for p in puces) == 1


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_texte_remis_a_l_acheteur_est_celui_accepte(langue, monkeypatch):
    monkeypatch.setattr(vente_information, "adresse_du_site", lambda: "https://5hostachy.fr")
    vente = Vente(date_vente=date(2026, 12, 26))
    servi = vente_information._texte(vente, "contact@5hostachy.fr", langue)
    assert servi.replace("\xa0", " ") == acceptes.REMISE[langue]
