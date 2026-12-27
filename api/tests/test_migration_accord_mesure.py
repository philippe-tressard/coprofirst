"""La 0434 : un refus déjà posé vaut réponse, tout autre compte reste à interroger ; la 0435 :
la politique le dit (#4226)."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from sqlmodel import Session

from app.models.core import ConfigSite, Utilisateur
from app.seed.contenus_legaux_accord import PASSAGES_GABARIT, PASSAGES_SITE
from app.utils.textes_livres import forme_editeur, lire_texte, selon_forme_servie
from tests.aides_base import compte, moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas

CLE = {"cle": "politique_confidentialite"}


def test_un_refus_est_date_et_les_autres_comptes_restent_a_interroger():
    moteur = moteur_de_test()
    migration = charger_migration("0434_*.py")
    with Session(moteur) as s:
        refus = compte(s, opt_out_telemetrie=True).id
        muet = compte(s, opt_out_telemetrie=False).id
    with moteur.begin() as conn:
        conn.execute(sa.text("ALTER TABLE utilisateur DROP COLUMN telemetrie_repondu_le"))
    for _ in range(2):  # rejouée : le second passage ne change rien
        jouer_pas(moteur, migration.upgrade)
        with Session(moteur) as s:
            assert s.get(Utilisateur, refus).telemetrie_repondu_le is not None
            assert s.get(Utilisateur, muet).telemetrie_repondu_le is None
            assert s.get(Utilisateur, muet).opt_out_telemetrie is True
    jouer_pas(moteur, migration.downgrade)
    with moteur.connect() as conn:
        lus = dict(conn.execute(sa.text("SELECT id, opt_out_telemetrie FROM utilisateur")).all())
    assert lus == {refus: True, muet: False}


@pytest.mark.parametrize("passages", [PASSAGES_GABARIT, PASSAGES_SITE], ids=["gabarit", "site"])
@pytest.mark.parametrize("editeur", [False, True], ids=["brut", "éditeur"])
def test_chaque_passage_se_remplace_une_fois_et_se_defait(editeur, passages):
    puces = [a if a.startswith("<li>") else f"<li>{a} suite\xa0.</li>" for a, _ in passages]
    avant = "".join(forme_editeur(p) if editeur else p for p in puces)
    moteur = moteur_de_test()
    migration = charger_migration("0435_*.py")
    with Session(moteur) as s:
        s.add(ConfigSite(cle=CLE["cle"], valeur=avant))
        s.commit()

    def servi() -> str:
        with moteur.connect() as conn:
            return lire_texte(conn, "config_site", CLE, "valeur")

    jouer_pas(moteur, migration.upgrade)
    apres = servi()
    for ancien, nouveau in passages:
        assert selon_forme_servie(avant, nouveau) in apres
        assert selon_forme_servie(avant, ancien) not in apres
    jouer_pas(moteur, migration.upgrade)
    assert servi() == apres
    jouer_pas(moteur, migration.downgrade)
    assert servi() == avant
