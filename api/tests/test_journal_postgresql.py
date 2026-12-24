"""Le journal du serveur PostgreSQL ne cite pas la valeur d'une requête refusée de l'API, et
rien d'autre ne s'y perd (`app/erreurs_sql._taire_au_serveur`).

Le serveur n'écrit une ligne que si le réglage de la connexion l'admet : c'est ce réglage
qui se lit ici, sur les connexions de l'application et sur les autres.
"""

from __future__ import annotations

import logging
import re
import secrets
import threading

import psycopg
import pytest
from sqlalchemy import event, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app.database import creer_moteur
from tests.aides_base import url_des_tests
from tests.aides_compose import RACINE

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

LIB_BASES = RACINE / "deploiement" / "standard" / "lib-bases.sh"
TEMOIN = "temoin-48213@exemple.test"


def _url(**changes) -> str:
    url = make_url(url_des_tests()).set(**changes)
    return url.render_as_string(hide_password=False)


def _niveau(url: str) -> str:
    moteur = creer_moteur(url)
    try:
        with moteur.connect() as c:
            c.rollback()  # le réglage survit à une transaction annulée
            return c.execute(text("show log_min_messages")).scalar_one()
    finally:
        moteur.dispose()


@pytest.fixture
def serveur():
    """Une connexion qui n'est pas celle de l'application, comme `psql`."""
    with psycopg.connect(_url(drivername="postgresql"), autocommit=True) as c:
        yield c


@pytest.fixture
def role(serveur):
    nom, mdp = f"t_journal_{secrets.token_hex(6)}", secrets.token_hex(16)
    serveur.execute(f"CREATE ROLE {nom} WITH LOGIN NOSUPERUSER PASSWORD '{mdp}'")
    try:
        yield nom, _url(username=nom, password=mdp)
    finally:
        serveur.execute(f"REVOKE SET ON PARAMETER log_min_messages FROM {nom}")
        serveur.execute(f"DROP ROLE {nom}")


def test_seules_les_connexions_de_l_api_se_taisent(serveur):
    assert _niveau(_url()) == "log"
    #  Le serveur et toute autre connexion gardent leurs ERROR et leurs WARNING.
    assert serveur.execute("show log_min_messages").fetchone()[0] == "warning"


def test_un_role_sans_le_droit_se_connecte_quand_meme(role, caplog):
    with caplog.at_level(logging.WARNING):
        assert _niveau(role[1]) == "warning"
    assert "non réglé" not in caplog.text


def test_le_role_d_une_installation_recoit_le_droit(role, serveur):
    """La ligne même de `lib-bases.base_creer`, sous un vrai rôle."""
    (droit,) = re.findall(
        r'"(GRANT SET ON PARAMETER .* TO )\$util;"', LIB_BASES.read_text("utf-8")
    )[:1]
    assert "log_min_messages" in droit
    serveur.execute(droit + role[0])
    assert _niveau(role[1]) == "log"


def test_un_reglage_refuse_ne_coupe_pas_la_base(monkeypatch, caplog):
    """Un serveur qui refuse la question sert encore : la panne coûterait plus que le bavardage."""
    vraie = psycopg.Connection.execute

    def refuser(self, requete, *a, **k):
        if "set_config" in str(requete):
            requete = "select fonction_absente()"
        return vraie(self, requete, *a, **k)

    monkeypatch.setattr(psycopg.Connection, "execute", refuser)
    with caplog.at_level(logging.WARNING):
        assert _niveau(_url()) == "warning"
    assert "non réglé" in caplog.text


def test_une_connexion_rompue_pendant_le_reglage_reste_une_erreur_de_sqlalchemy(monkeypatch):
    """`database.get_session` attend l'`OperationalError` de SQLAlchemy pour purger le pool."""
    vraie = psycopg.Connection.execute

    def rompre(self, requete, *a, **k):
        if "set_config" in str(requete):
            self.close()
        return vraie(self, requete, *a, **k)

    monkeypatch.setattr(psycopg.Connection, "execute", rompre)
    with pytest.raises(SQLAlchemyError):
        _niveau(_url())


def test_un_refus_avale_par_le_code_reste_au_journal_de_l_api(caplog):
    """Le serveur le notait ; sans cette ligne, plus personne ne le saurait."""
    moteur = creer_moteur(_url())
    try:
        with caplog.at_level(logging.WARNING), moteur.connect() as c:
            with pytest.raises(SQLAlchemyError):
                c.execute(text("select cast(:v as integer)"), {"v": TEMOIN})
    finally:
        moteur.dispose()
    (ligne,) = [m for m in caplog.messages if "refusé" in m]
    assert "22P02" in ligne and "cast(" in ligne
    assert "temoin" not in caplog.text and "ERROR" not in caplog.text


def test_un_avertissement_du_serveur_passe_au_journal_de_l_api(caplog):
    moteur = creer_moteur(_url())
    try:
        with caplog.at_level(logging.WARNING), moteur.connect() as c:
            c.execute(text("do $$ begin raise notice 'rien'; end $$"))
            assert not caplog.messages
            c.execute(
                text(
                    "do $$ begin raise warning 'bloc 3 abime' using errcode = 'XX001'; "
                    f"raise warning 'refus de {TEMOIN}'; end $$"
                )
            )
    finally:
        moteur.dispose()
    assert "bloc 3 abime" in caplog.text, "une page abîmée se diagnostique"
    assert len(caplog.messages) == 2 and "temoin" not in caplog.text


def test_un_interblocage_dit_encore_qui_attendait_qui():
    """Le détail de la classe 40 ne porte que des numéros : il se garde."""
    moteur = creer_moteur(_url())
    table = f"t_interblocage_{secrets.token_hex(6)}"
    try:
        with moteur.begin() as c:
            c.execute(text(f"create table {table} (i int)"))
            c.execute(text(f"insert into {table} values (1), (2)"))
        prendre = text(f"select 1 from {table} where i = :i for update")
        with moteur.connect() as a, moteur.connect() as b:
            erreurs: list[str] = []

            def prendre_ou_noter(c, i):
                try:
                    c.execute(prendre, {"i": i})
                except SQLAlchemyError as exc:
                    erreurs.append(str(exc))
                    c.rollback()

            a.execute(prendre, {"i": 1})
            b.execute(prendre, {"i": 2})
            fil = threading.Thread(target=prendre_ou_noter, args=(a, 2))
            fil.start()
            prendre_ou_noter(b, 1)
            b.rollback()
            fil.join()
        assert len(erreurs) == 1 and "40P01" in erreurs[0] and "blocked by" in erreurs[0]
    finally:
        with moteur.begin() as c:
            c.execute(text(f"drop table if exists {table}"))
        moteur.dispose()


def test_le_reglage_ne_compte_pas_comme_une_requete():
    """Il part avant la première requête : aucun compteur de requêtes ne le voit."""
    moteur, vues = creer_moteur(_url()), []
    event.listen(moteur, "before_cursor_execute", lambda *a: vues.append(a[2]))
    try:
        with moteur.connect() as c:
            c.execute(text("select 1"))
    finally:
        moteur.dispose()
    assert not [v for v in vues if "log_min_messages" in v]
