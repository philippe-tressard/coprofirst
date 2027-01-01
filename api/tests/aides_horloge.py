"""Dater un objet « il y a N jours » comme l'application compte les jours (#2257).

L'application compte l'ancienneté en **jours civils de Paris** : `aujourd_hui() -
jour_civil(cree_le)`. Un test qui pose `maintenant() - timedelta(days=N)` pose N × 24 h
en UTC naïf, et ce n'est pas N jours civils : entre 22 h et 23 h UTC, l'instant d'il y a
N × 24 h tombe, de l'autre côté d'un changement d'heure, le lendemain à Paris — N − 1 jours
(ou N + 1 dans l'autre sens). Quatre tests d'ancienneté ont échoué ainsi chaque soir entre
23 h et minuit, sans qu'aucun code ne change.

`il_y_a_jours(N)` pose midi de Paris, N jours civils avant aujourd'hui : aucun changement
d'heure ne le déplace d'un jour. Pour une ancienneté que l'application compte en jours
civils, c'est la seule écriture admise (`test_anciennete_jours_civils.py`).
"""

import os
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

from app.utils import horloge

#: L'année qui suit celle de l'horloge RÉELLE : un instant hostile reste dans le futur.
#: Écrit en date absolue, le soir d'hiver (15/12/2026) a expiré : un jeton émis à l'heure
#: figée est jugé par PyJWT sur l'heure réelle, et naissait expiré (🔒
#: `test_instants_hostiles.py`). L'hostilité tient au mois et à l'heure, jamais à l'année.
_ANNEE = datetime.now(UTC).year + 1

#: Les deux instants où 24 h × N et N jours civils diffèrent : le soir d'hiver (23 h 30 à
#: Paris, 22 h 30 UTC) devant un passé d'été, et la nuit d'été (0 h 30) devant un passé d'hiver.
INSTANTS_HOSTILES = {
    "hiver-23h30": datetime(_ANNEE, 12, 15, 22, 30),
    "ete-00h30": datetime(_ANNEE, 7, 15, 22, 30),
}


def figer(monkeypatch, instant: datetime) -> None:
    """L'horloge de l'application figée à `instant`, dates par défaut des modèles comprises.

    `Field(default_factory=horloge.maintenant)` garde la FONCTION lue à l'import : remplacer
    l'attribut du module laissait les lignes créées par un test datées de l'heure réelle, sous
    une application à l'heure figée. L'écart passait inaperçu tant qu'il restait sous un an
    (#4462, 01/01/2027) ; c'est donc le corps de la fonction qui change, et toutes ses
    références le suivent. 🔒 `test_instants_hostiles.py`.
    """
    monkeypatch.setattr(horloge, "_INSTANT_FIGE", instant, raising=False)
    monkeypatch.setattr(horloge.maintenant, "__code__", (lambda: _INSTANT_FIGE).__code__)  # noqa: F821


def il_y_a_jours(jours: int) -> datetime:
    """Midi de Paris, `jours` jours civils avant aujourd'hui — en UTC naïf, comme la base."""
    jour = horloge.aujourd_hui() - timedelta(days=jours)
    return horloge.de_paris(datetime.combine(jour, time(12)))


def vieillir(chemin: Path, *, heures: float) -> None:
    """La date d'écriture d'un fichier, `heures` avant l'heure de l'APPLICATION : c'est à elle
    que l'âge d'un fichier se juge. Prise à l'horloge de la machine, elle ne vaut plus rien dès
    que l'une des deux est figée ou avancée (#4464)."""
    instant = (horloge.maintenant() - timedelta(hours=heures)).replace(tzinfo=UTC).timestamp()
    os.utime(chemin, (instant, instant))
