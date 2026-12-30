"""La 0450 pose trois unicités, et n'arrête jamais le site sur un doublon déjà là (#4368)."""

import logging

from sqlalchemy import text
from sqlmodel import Session

from app.models.communaute import Idee, VoteIdee
from app.utils.colonnes_presentes import nb_doublons, unicites_presentes
from tests.aides_base import compte, moteur_de_test
from tests.aides_migrations import charger_migration, jouer_pas


def _posees(moteur, unicites) -> set[str]:
    with moteur.connect() as conn:
        return {nom for table, nom, _ in unicites if nom in unicites_presentes(conn, table)}


def test_un_doublon_retient_sa_seule_contrainte_et_se_dit(caplog):
    moteur = moteur_de_test()
    migration = charger_migration("0450")
    toutes = {nom for _, nom, _ in migration.UNICITES}
    assert _posees(moteur, migration.UNICITES) == toutes  # une base neuve les a du modèle
    jouer_pas(moteur, migration.downgrade)
    assert _posees(moteur, migration.UNICITES) == set()
    with Session(moteur) as s:
        votant = compte(s, prefixe="votant").id
        idee = Idee(titre="T", description="D")
        s.add(idee)
        s.flush()
        s.add_all([VoteIdee(idee_id=idee.id, user_id=u) for u in (votant, votant, None, None)])
        s.commit()

    with caplog.at_level(logging.WARNING, logger="alembic.0450"):
        jouer_pas(moteur, migration.upgrade)

    assert _posees(moteur, migration.UNICITES) == toutes - {"uq_vote_idee"}
    #  Ses avertissements à elle : le journal d'Alembic parle aussi, selon l'ordre des tests.
    dits = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert dits == ["vote_idee : 1 doublon(s), uq_vote_idee n'est pas posée"]
    with moteur.begin() as conn:
        #  Rien n'est retiré ; les votes sans auteur ne sont pas des doublons.
        assert conn.execute(text("select count(*) from vote_idee")).scalar_one() == 4
        assert nb_doublons(conn, "vote_idee", ("idee_id", "user_id")) == 1
        conn.execute(
            text(
                "delete from vote_idee where id = (select max(id) from vote_idee"
                " where user_id is not null)"
            )
        )
    jouer_pas(moteur, migration.upgrade)
    assert _posees(moteur, migration.UNICITES) == toutes
