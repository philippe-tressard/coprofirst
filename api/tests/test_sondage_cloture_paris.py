"""La clôture d'un sondage se lit au jour de Paris, au fil d'activité (#3474).

`Sondage.cloture_le` est un instant UTC naïf. Une clôture à 23 h 30 UTC tombe le
lendemain à Paris (00 h 30 l'hiver, 01 h 30 l'été) : le fil disait la veille, alors que
la liste des sondages disait le bon jour.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

import pytest

from app.models.communaute import Sondage
from app.models.core import RoleUtilisateur
from app.utils import horloge
from app.utils.dates_fr import jour_mois
from tests.aides_base import poser
from tests.aides_http import base_http, client_http


@pytest.fixture()
def moteur():
    with base_http() as m:
        yield m


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_la_cloture_au_fil_est_le_jour_de_paris(moteur, langue):
    jour_utc = horloge.maintenant().date() + timedelta(days=30)
    cloture = datetime.combine(jour_utc, time(23, 30))
    poser(moteur, Sondage(question="Peinture du hall ?", cloture_le=cloture))
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire, langue=langue)

    (carte,) = [i for i in http.get("/flux").json()["items"] if i["type"] == "sondage_ouvert"]

    lendemain = jour_utc + timedelta(days=1)
    assert horloge.a_paris(cloture).date() == lendemain
    assert carte["detail"].endswith(jour_mois(lendemain, langue)), carte["detail"]
