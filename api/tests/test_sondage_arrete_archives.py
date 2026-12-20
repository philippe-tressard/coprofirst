"""Un sondage arrêté à la main rejoint les Archives comme les autres (#3795).

Arrêter un sondage ne posait que `cloture_forcee`, et les Archives ne lisent que
`cloture_le` (`utils/archivage.REGLES["sondage"]`) : arrêté sans échéance, il n'y
arrivait jamais ; arrêté avant la sienne, il attendait 30 jours après une date future.

Ce fichier passe par la ROUTE d'arrêt (`sondages/commun.arreter`), puis par la règle d'archivage elle-même : il ne
recopie ni l'une ni l'autre. Le délai se lit dans `ARCHIVAGE_DELAI_JOURS`.
"""

from datetime import timedelta

import pytest
from sqlmodel import Session

from app.models.core import Sondage
from app.routers.sondages.crud import cloturer_sondage, list_sondages
from app.utils import horloge
from app.utils.archivage import ARCHIVAGE_DELAI_JOURS, est_archivable
from tests.aides_base import compte
from tests.aides_horloge import il_y_a_jours
from tests.aides_sondage import base  # noqa: F401

pytestmark = pytest.mark.usefixtures("heure_hostile")


def _arreter(session: Session, question: str, **kw) -> Sondage:
    cs = compte(session, prefixe=f"cs-{question}", roles_json="conseil_syndical")
    s = Sondage(question=question, auteur_id=cs.id, **kw)
    session.add(s)
    session.commit()
    cloturer_sondage(s.id, session=session, user=cs)
    session.refresh(s)
    return s


def _archive_apres(s: Sondage, jours: int) -> bool:
    return est_archivable("sondage", s, maintenant=horloge.maintenant() + timedelta(days=jours))


def test_un_sondage_arrete_sans_echeance_rejoint_les_archives(base):
    s = _arreter(base, "sans-echeance")
    assert s.cloture_le is not None, "l'arrêt doit dater la clôture : les Archives la lisent"
    assert not _archive_apres(s, 0), "l'arrêt ne range pas le sondage tout de suite"
    assert _archive_apres(s, ARCHIVAGE_DELAI_JOURS + 1)


def test_un_sondage_arrete_avant_son_echeance_la_voit_avancee(base):
    prevue = il_y_a_jours(-90)
    s = _arreter(base, "avant-echeance", cloture_le=prevue)
    assert s.cloture_le < prevue
    assert _archive_apres(s, ARCHIVAGE_DELAI_JOURS + 1), (
        "arrêté aujourd'hui, il rejoint les Archives après le délai — pas 30 jours après "
        "une échéance qu'il n'atteindra jamais"
    )


def test_une_echeance_passee_n_est_pas_reecrite(base):
    passee = il_y_a_jours(3)
    s = _arreter(base, "echeance-passee", cloture_le=passee)
    assert s.cloture_le == passee, "un sondage déjà clos garde la date où il l'a été"


def test_la_liste_dit_clos_et_pas_encore_archive(base):
    s = _arreter(base, "liste")
    cs = compte(base, prefixe="lecteur", roles_json="conseil_syndical")
    servi = {d.id: d for d in list_sondages(session=base, user=cs)}[s.id]
    assert servi.cloture is True
    assert servi.archivee is False
