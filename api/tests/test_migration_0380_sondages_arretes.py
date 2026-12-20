"""La 0380 date les sondages déjà arrêtés à la main, pour qu'ils rejoignent les Archives (#3795).

Seul un sondage arrêté dont l'échéance est absente ou future la reçoit ; une échéance passée
et un sondage ouvert ne bougent pas. Rejouée, elle ne déplace rien. À supprimer après la MEP
qui l'applique (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

from datetime import timedelta

import sqlalchemy as sa
from sqlmodel import Session

from app.models.core import Sondage
from app.utils import horloge

from tests import aides_migrations
from tests.aides_base import moteur_de_test

_0380 = aides_migrations.charger_migration("0380")


def _echeances(moteur) -> dict:
    with moteur.connect() as conn:
        lignes = conn.execute(sa.text("SELECT question, cloture_le FROM sondage")).all()
    return dict(lignes)


def test_seuls_les_sondages_arretes_sans_echeance_passee_sont_dates():
    maintenant = horloge.maintenant()
    passee, future = maintenant - timedelta(days=3), maintenant + timedelta(days=60)
    moteur = moteur_de_test()
    with Session(moteur) as s:
        for question, forcee, cloture_le in (
            ("arrete-sans", True, None),
            ("arrete-futur", True, future),
            ("arrete-passe", True, passee),
            ("ouvert-sans", False, None),
            ("ouvert-futur", False, future),
        ):
            s.add(Sondage(question=question, cloture_forcee=forcee, cloture_le=cloture_le))
        s.commit()

    aides_migrations.jouer_pas(moteur, _0380.upgrade)
    apres = _echeances(moteur)
    for question in ("arrete-sans", "arrete-futur"):
        assert apres[question] is not None
        assert abs(apres[question] - maintenant) < timedelta(minutes=5), question
    assert apres["arrete-passe"] == passee
    assert apres["ouvert-sans"] is None
    assert apres["ouvert-futur"] == future

    aides_migrations.jouer_pas(moteur, _0380.upgrade)  # un redémarrage la rejoue
    assert _echeances(moteur) == apres
    moteur.dispose()
