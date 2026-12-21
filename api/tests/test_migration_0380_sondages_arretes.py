"""La 0380 date les sondages déjà arrêtés à la main, pour qu'ils rejoignent les Archives (#3795).

Un sondage arrêté dont l'échéance est absente ou future reçoit son dernier vote, ou sa
création s'il n'en a aucun — jamais l'instant de la migration. Une échéance passée et un
sondage ouvert ne bougent pas. Rejouée, elle ne déplace rien. À supprimer après la MEP qui
l'applique (`test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from sqlmodel import Session

from app.models.communaute import Sondage, VoteSondage

from tests import aides_migrations
from tests.aides_base import moteur_de_test
from tests.aides_horloge import il_y_a_jours

pytestmark = pytest.mark.usefixtures("heure_hostile")

_0380 = aides_migrations.charger_migration("0380")


def _echeances(moteur) -> dict:
    with moteur.connect() as conn:
        lignes = conn.execute(sa.text("SELECT question, cloture_le FROM sondage")).all()
    return dict(lignes)


def test_un_sondage_arrete_recoit_son_dernier_vote_ou_sa_creation():
    cree, vote_1, vote_2, passee = (
        il_y_a_jours(80),
        il_y_a_jours(70),
        il_y_a_jours(60),
        il_y_a_jours(3),
    )
    future = il_y_a_jours(-30)
    moteur = moteur_de_test()
    with Session(moteur) as s:
        sondages = {}
        for question, forcee, cloture_le in (
            ("arrete-vote", True, None),
            ("arrete-futur", True, future),
            ("arrete-sans-vote", True, None),
            ("arrete-passe", True, passee),
            ("ouvert-sans", False, None),
            ("ouvert-futur", False, future),
        ):
            sondages[question] = Sondage(
                question=question, cloture_forcee=forcee, cloture_le=cloture_le, cree_le=cree
            )
            s.add(sondages[question])
        s.flush()
        for question in ("arrete-vote", "arrete-futur", "arrete-passe"):
            for quand in (vote_1, vote_2):
                s.add(VoteSondage(sondage_id=sondages[question].id, option_id=1, cree_le=quand))
        s.commit()

    aides_migrations.jouer_pas(moteur, _0380.upgrade)
    apres = _echeances(moteur)
    assert apres["arrete-vote"] == vote_2, "le dernier vote, pas le premier"
    assert apres["arrete-futur"] == vote_2, "une échéance future est avancée"
    assert apres["arrete-sans-vote"] == cree, "sans vote, la création"
    assert apres["arrete-passe"] == passee, "une échéance passée est gardée"
    assert apres["ouvert-sans"] is None
    assert apres["ouvert-futur"] == future

    aides_migrations.jouer_pas(moteur, _0380.upgrade)  # un redémarrage la rejoue
    assert _echeances(moteur) == apres
    moteur.dispose()
