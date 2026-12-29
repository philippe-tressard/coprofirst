"""Une sauvegarde ou un export demandé deux fois ne part qu'une fois (`demandes_uniques`)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import BackgroundTasks
from sqlmodel import select

from app.models.core import HistoriqueSauvegarde
from app.routers.admin import exploitation, export_copropriete
from app.utils import backup, demandes_uniques, tours

ADMIN = SimpleNamespace(id=None)


@pytest.fixture(autouse=True)
def aucune_demande():
    demandes_uniques._demandes().clear()
    yield
    demandes_uniques._demandes().clear()


def _jouer(taches: BackgroundTasks) -> None:
    for t in taches.tasks:
        t.func(*t.args, **t.kwargs)


def test_une_seconde_sauvegarde_nomme_celle_qui_attend(session, monkeypatch):
    faites: list = []
    monkeypatch.setattr(exploitation, "run_backup", faites.append)
    premiere, seconde, troisieme = BackgroundTasks(), BackgroundTasks(), BackgroundTasks()
    a = exploitation.backup_now(premiere, session, ADMIN)
    assert exploitation.backup_now(seconde, session, ADMIN) == a
    assert len(session.exec(select(HistoriqueSauvegarde)).all()) == 1
    assert not seconde.tasks
    _jouer(premiere)
    assert faites == [a["id"]]
    b = exploitation.backup_now(troisieme, session, ADMIN)
    assert b["id"] != a["id"], "finie, la sauvegarde se redemande"


def test_un_second_export_nomme_celui_qui_attend(monkeypatch, tmp_path):
    exports: list = []
    monkeypatch.setattr(export_copropriete.contexte, "dossier_des_sauvegardes", lambda: tmp_path)
    monkeypatch.setattr(export_copropriete, "journaliser_securite", lambda *_a, **_k: None)

    def exporter(_moteur, chemin, *, fichiers):
        #  Pendant l'écriture : la demande est en cours, et l'export tient la file.
        exports.append([d.file for d in tours._etat.demandes if d.en_cours])
        assert export_copropriete.lancer_export(BackgroundTasks(), ADMIN) == premier
        chemin.write_bytes(b"x")

    monkeypatch.setattr(export_copropriete.ex, "exporter", exporter)
    taches, seconde = BackgroundTasks(), BackgroundTasks()
    premier = export_copropriete.lancer_export(taches, ADMIN)
    assert export_copropriete.lancer_export(seconde, ADMIN) == premier
    assert not seconde.tasks
    _jouer(taches)
    assert exports == [[tours.ARCHIVE]]
    assert (tmp_path / premier.archive).exists()
    assert demandes_uniques._demandes() == {}


def test_une_tache_jamais_partie_ne_bloque_pas_la_suivante(monkeypatch):
    instant = [1000.0]
    monkeypatch.setattr(demandes_uniques.time, "monotonic", lambda: instant[0])
    assert demandes_uniques.une_seule_fois("x", lambda: 1) == 1
    instant[0] += demandes_uniques.DEMARRAGE_MAX_S / 2
    assert demandes_uniques.une_seule_fois("x", lambda: 2) == 1
    instant[0] += demandes_uniques.DEMARRAGE_MAX_S
    assert demandes_uniques.une_seule_fois("x", lambda: 3) == 3


def test_un_traitement_long_commence_ne_se_relance_pas(monkeypatch):
    instant = [1000.0]
    monkeypatch.setattr(demandes_uniques.time, "monotonic", lambda: instant[0])
    demandes_uniques.une_seule_fois("x", lambda: 1)
    with demandes_uniques.en_traitement("x"):
        instant[0] += 10 * demandes_uniques.DEMARRAGE_MAX_S
        assert demandes_uniques.une_seule_fois("x", lambda: 2) == 1
    assert demandes_uniques.une_seule_fois("x", lambda: 3) == 3


def test_un_echec_libere_la_demande():
    demandes_uniques.une_seule_fois("x", lambda: 1)
    with pytest.raises(RuntimeError), demandes_uniques.en_traitement("x"):
        raise RuntimeError
    assert demandes_uniques.une_seule_fois("x", lambda: 2) == 2


def test_la_sauvegarde_planifiee_attend_la_file_des_archives(monkeypatch):
    """Elle passe par la même fonction que la sauvegarde manuelle, et n'est jamais refusée."""
    vues: list = []

    def ouvrir():
        vues.extend(d.file for d in tours._etat.demandes if d.en_cours)
        raise RuntimeError("assez vu")

    monkeypatch.setattr(backup.contexte, "nouvelle_session", ouvrir)
    with pytest.raises(RuntimeError, match="assez vu"):
        backup.run_backup()
    assert vues == [tours.ARCHIVE]


def test_l_epreuve_de_restauration_attend_la_meme_file(monkeypatch):
    vues: list = []

    def verifier(*_a):
        vues.extend(d.file for d in tours._etat.demandes if d.en_cours)
        raise export_copropriete.im.ImportRefuse("essai")

    monkeypatch.setattr(export_copropriete.im, "verifier_restauration", verifier)
    assert export_copropriete.verifier_restauration(ADMIN).restaurable is False
    assert vues == [tours.ARCHIVE]
