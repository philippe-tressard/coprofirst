"""La 0434 : un refus déjà posé vaut réponse, tout autre compte reste à interroger (#4226)."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from sqlmodel import Session

from app.models.core import ConfigSite, Utilisateur
from app.seed.contenus_legaux_accord import PASSAGES
from app.utils.textes_livres import forme_editeur, lire_texte, remplacer_passages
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


@pytest.mark.parametrize("editeur", [False, True], ids=["gabarit", "éditeur"])
def test_chaque_passage_se_remplace_une_fois_et_se_defait(editeur):
    puces = [a if a.startswith("<li>") else f"<li>{a} suite\xa0.</li>" for a, _ in PASSAGES]
    avant = "".join(forme_editeur(p) if editeur else p for p in puces)
    with Session(moteur_de_test()) as s:
        s.add(ConfigSite(cle=CLE["cle"], valeur=avant))
        s.commit()
        conn = s.connection()
        for faits in (len(PASSAGES), 0):
            assert remplacer_passages(conn, "config_site", CLE, "valeur", PASSAGES) == faits
        apres = lire_texte(conn, "config_site", CLE, "valeur")
        assert "consentement" in apres and "qui utilise le site et quels comptes" not in apres
        remplacer_passages(conn, "config_site", CLE, "valeur", [(b, a) for a, b in PASSAGES])
        assert lire_texte(conn, "config_site", CLE, "valeur") == avant
