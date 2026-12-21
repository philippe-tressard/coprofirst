"""La migration 0388 insère les durées de #3803 dans la politique servie.

Test de transition : il se retire après la MEP qui applique la 0388
(`test_migrations_livrees_sans_test.py` le rappelle au train suivant).
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.seed.contenus_legaux_conservation_donnees import CONSERVATION_DONNEES
from app.seed.contenus_legaux_personnes_exterieures import CONSERVATION_PERSONNES_EXTERIEURES
from app.utils.textes_livres import forme_editeur
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

AVANT, APRES = "<p>Avant</p><ul>", "<li>Suite</li></ul>"


def _servi(moteur) -> str:
    with moteur.connect() as c:
        return c.execute(text("SELECT valeur FROM config_site")).scalar()


@pytest.mark.parametrize("editeur", [False, True], ids=["gabarit", "editeur"])
def test_les_trois_puces_entrent_apres_l_ancre_puis_repartent(editeur):
    ancre = CONSERVATION_PERSONNES_EXTERIEURES
    if editeur:
        ancre = forme_editeur(ancre) + "<li><p>Une&nbsp;autre</p></li>"
    initial = AVANT + ancre + APRES
    moteur = moteur_de_test(schema=False)
    with moteur.begin() as c:
        c.execute(text("CREATE TABLE config_site (cle VARCHAR PRIMARY KEY, valeur TEXT)"))
        c.execute(
            text("INSERT INTO config_site VALUES ('politique_confidentialite', :v)"),
            {"v": initial},
        )

    migration = charger_migration("0388")
    jouer_pas(moteur, migration.upgrade)
    jouer_pas(moteur, migration.upgrade)  # idempotente
    servi = _servi(moteur)

    assert servi.count("Réponses du syndic aux relances") == 1
    if editeur:
        assert "<li><p>Délégations à un aidant&nbsp;:" in servi
        assert "\xa0" not in servi
    else:
        assert CONSERVATION_PERSONNES_EXTERIEURES + CONSERVATION_DONNEES in servi

    jouer_pas(moteur, migration.downgrade)
    assert _servi(moteur) == initial


def test_un_texte_reecrit_sans_l_ancre_ne_change_pas():
    moteur = moteur_de_test(schema=False)
    with moteur.begin() as c:
        c.execute(text("CREATE TABLE config_site (cle VARCHAR PRIMARY KEY, valeur TEXT)"))
        c.execute(text("INSERT INTO config_site VALUES ('politique_confidentialite', '<p>x</p>')"))
    jouer_pas(moteur, charger_migration("0388").upgrade)
    assert _servi(moteur) == "<p>x</p>"
