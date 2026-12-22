"""La politique dit le fichier effacé qui attend sur le serveur de secours (#3878).

Le rejeu des effacements est armé le 22/12/2026 (`REJEU_EFFACEMENTS`, accord écrit de
l'administrateur) : la puce `SERVEUR_DE_SECOURS` dit la borne — au plus jusqu'au relais
de la nuit suivante. Le gabarit la porte après les sauvegardes, la 0395 la pose dans le
texte servi sous sa forme (gabarit ou éditeur), une fois, et la retire au retour arrière.
"""

from __future__ import annotations

import sqlalchemy as sa
import pytest

from app.seed.contenus_legaux_sauvegardes import (
    SAUVEGARDES,
    SERVEUR_DE_SECOURS,
    SERVEUR_DE_SECOURS_EN,
)
from app.utils.textes_livres import forme_editeur, selon_forme_servie
from tests.aides_base import moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas


def test_le_gabarit_porte_la_puce_apres_les_sauvegardes():
    from app.seed.contenus_legaux import DEFAULT_LEGAL
    from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN

    assert SAUVEGARDES + SERVEUR_DE_SECOURS in DEFAULT_LEGAL["politique_confidentialite"]
    assert SERVEUR_DE_SECOURS_EN in DEFAULT_LEGAL_EN["politique_confidentialite"]


def test_la_forme_servie_suit_la_marque_de_l_editeur():
    assert selon_forme_servie("sans marque", SERVEUR_DE_SECOURS) == SERVEUR_DE_SECOURS
    assert selon_forme_servie("a&nbsp;b", SERVEUR_DE_SECOURS) == forme_editeur(SERVEUR_DE_SECOURS)
    assert selon_forme_servie("a&nbsp;b", "fin\xa0d'une puce.</li>") == (
        "fin&nbsp;d'une puce.</p></li>"
    )


def _texte(moteur) -> str:
    with moteur.connect() as conn:
        return conn.execute(
            sa.text("SELECT valeur FROM config_site WHERE cle = 'politique_confidentialite'")
        ).scalar_one()


@pytest.mark.avec_base
@pytest.mark.parametrize("editeur", [False, True], ids=["gabarit", "editeur"])
def test_la_0395_pose_la_puce_une_fois_et_la_retire(editeur):
    m = charger_migration("0395")
    sauvegardes = forme_editeur(SAUVEGARDES) if editeur else SAUVEGARDES
    attendu = forme_editeur(SERVEUR_DE_SECOURS) if editeur else SERVEUR_DE_SECOURS
    suite = "<li><p>Mesure&nbsp;: …</p></li>" if editeur else "<li>Mesure\xa0: …</li>"
    avant = f"<ul>{sauvegardes}</ul><ul>{suite}</ul>"
    moteur = moteur_de_test(schema=False)
    with moteur.begin() as conn:
        conn.execute(sa.text("CREATE TABLE config_site (cle TEXT, valeur TEXT)"))
        conn.execute(
            sa.text("INSERT INTO config_site VALUES ('politique_confidentialite', :v)"),
            {"v": avant},
        )
    jouer_pas(moteur, m.upgrade)
    jouer_pas(moteur, m.upgrade)  # rejouée : rien de plus
    assert _texte(moteur) == avant.replace(sauvegardes, sauvegardes + attendu)
    jouer_pas(moteur, m.downgrade)
    assert _texte(moteur) == avant


@pytest.mark.avec_base
def test_la_0395_ne_touche_pas_une_puce_des_sauvegardes_reecrite():
    m = charger_migration("0395")
    reecrit = "<ul><li><p>Sauvegardes&nbsp;: réécrites par le conseil.</p></li></ul>"
    moteur = moteur_de_test(schema=False)
    with moteur.begin() as conn:
        conn.execute(sa.text("CREATE TABLE config_site (cle TEXT, valeur TEXT)"))
        conn.execute(
            sa.text("INSERT INTO config_site VALUES ('politique_confidentialite', :v)"),
            {"v": reecrit},
        )
    jouer_pas(moteur, m.upgrade)
    assert _texte(moteur) == reecrit
