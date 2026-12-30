"""L'effacement des fichiers envoyés que rien ne cite : au moindre doute, le fichier reste.

1. Part ce que le relevé a listé — et lui seul —, noté pour le pair et consigné sans nom.
2. Rien ne part : relevé inconnu, pas de sauvegarde récente, hors de la référence.
3. Cité entre le relevé et l'effacement, le fichier reste ; un doute à ce moment arrête tout.
4. Au plus `PLAFOND` par nuit, les plus anciens d'abord ; une erreur du disque arrête tout.
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.models.communaute import PetiteAnnonce
from app.models.fichiers_recus import FichierEfface, FichierRecu
from app.utils import effacement_non_rattaches as module
from app.utils import fichiers_non_rattaches
from app.utils.effacements import empreinte
from app.utils.fichiers_non_rattaches import AGE_JOURS, Releve, relever
from app.utils.stockage import stockage
from tests.aides_base import compte, moteur_de_test, sauvegarde_reussie
from tests.aides_horloge import il_y_a_jours

pytestmark = pytest.mark.usefixtures("heure_hostile")

NOM = "releve-de-quelquun"


@pytest.fixture(name="s")
def session_du_processus(monkeypatch, disque_jetable):
    """La base que le contexte sert (l'effacement ouvre ses sessions), sur la référence, avec
    une sauvegarde d'il y a une heure : le cas où tout est permis."""
    moteur = moteur_de_test()
    monkeypatch.setattr("app.database.engine", moteur)
    monkeypatch.setattr(module.installation, "est_reference", lambda: True)
    with Session(moteur) as s:
        sauvegarde_reussie(s)
        yield s


def _envoi(s, jours: int = AGE_JOURS + 1) -> str:
    cle = f"fichiers/{uuid.uuid4().hex}_{NOM}.jpg"
    s.add(FichierRecu(cle=cle, cree_le=il_y_a_jours(jours)))
    s.commit()
    stockage().ecrire(cle, b"12345")
    return cle


def _citer(s, cle: str) -> None:
    auteur = compte(s)
    texte = f'<img src="/uploads/{cle}">'
    s.add(PetiteAnnonce(titre="Vélo", description=texte, auteur_id=auteur.id))
    s.commit()


def test_seul_part_le_vieil_envoi_que_rien_ne_cite(s, caplog):
    vieux, recent, cite = _envoi(s), _envoi(s, AGE_JOURS - 1), _envoi(s)
    _citer(s, cite)
    ancien = "fichiers/" + uuid.uuid4().hex + "_ancien.jpg"  # d'avant la table : aucune note
    stockage().ecrire(ancien, b"x")
    ligne = s.exec(select(FichierRecu).where(FichierRecu.cle == vieux)).one()
    dit = f"{ligne.id}:{ligne.cree_le:%Y-%m-%d}:fichiers/jpg:5"

    with caplog.at_level(logging.INFO):
        bilan = module.passer_chaque_nuit()

    assert (bilan.a_effacer, bilan.effaces, bilan.gardes, bilan.arret) == (1, 1, 0, "")
    assert not stockage().existe(vieux)
    assert all(stockage().existe(c) for c in (recent, cite, ancien))
    s.expire_all()
    assert {f.cle for f in s.exec(select(FichierRecu))} == {recent, cite}
    assert [e.empreinte for e in s.exec(select(FichierEfface))] == [empreinte(vieux)]
    assert f"securite fichier_non_rattache_efface acteur=- cible=- {dit}" in caplog.text
    assert "1 effacé(s) sur 1" in caplog.text
    assert NOM not in caplog.text and vieux[9:41] not in caplog.text


def _sans_sauvegarde(monkeypatch):
    monkeypatch.setattr(module, "sauvegarde_recente", lambda _s: False)


def _ailleurs(monkeypatch):
    monkeypatch.setattr(module.installation, "est_reference", lambda: False)


def _illisible(monkeypatch):
    monkeypatch.setattr(fichiers_non_rattaches, "citations", lambda _s: (set(), 1))


@pytest.mark.parametrize(
    "empecher, dit",
    [
        (_sans_sauvegarde, "aucune sauvegarde récente"),
        (_ailleurs, "hors de la résidence de référence"),
        (_illisible, "relevé inconnu"),
    ],
)
def test_un_empechement_garde_tout_et_se_dit(s, monkeypatch, caplog, empecher, dit):
    cle = _envoi(s)
    empecher(monkeypatch)
    with caplog.at_level(logging.INFO):
        bilan = module.passer_chaque_nuit()
    assert bilan.effaces == 0 and bilan.arret == dit and stockage().existe(cle)
    assert f"passage arrêté : {dit}" in caplog.text


def test_un_releve_inconnu_n_efface_rien_meme_s_il_porte_une_liste(s):
    cle = _envoi(s)
    releve = Releve(etat="inconnu", fichiers=relever(s).fichiers)
    assert releve.fichiers and module.effacer(releve).effaces == 0
    assert stockage().existe(cle)


def test_un_fichier_cite_apres_le_releve_reste(s):
    cle, autre = _envoi(s), _envoi(s)
    releve = relever(s)
    _citer(s, cle)
    bilan = module.effacer(releve)
    assert (bilan.effaces, bilan.gardes) == (1, 1)
    assert stockage().existe(cle) and not stockage().existe(autre)


def test_un_doute_juste_avant_un_effacement_arrete_tout_le_passage(s, monkeypatch):
    cles = [_envoi(s), _envoi(s), _envoi(s)]
    releve = relever(s)
    vrai, passages = module.relever, []

    def douter_au_deuxieme(session, **options):
        passages.append(options)
        return Releve(etat="inconnu") if len(passages) == 2 else vrai(session, **options)

    monkeypatch.setattr(module, "relever", douter_au_deuxieme)
    bilan = module.effacer(releve)
    assert bilan.effaces == 1 and "juste avant" in bilan.arret and len(passages) == 2
    assert [stockage().existe(c) for c in cles] == [False, True, True]


def test_une_erreur_du_disque_arrete_le_passage_sans_dire_de_nom(s, monkeypatch, caplog):
    """Le vrai `supprimer`, un disque qui refuse : rien ne part, le second n'est pas même
    tenté, et les deux gardent leur note d'envoi — la nuit suivante les reprend."""
    premier, second = _envoi(s), _envoi(s)
    vrai = Path.unlink

    def refuse(chemin, *args, **options):
        if NOM in chemin.name:
            raise PermissionError(13, "refusé", str(chemin))
        return vrai(chemin, *args, **options)

    with monkeypatch.context() as disque:
        disque.setattr(Path, "unlink", refuse)
        with caplog.at_level(logging.INFO):
            bilan = module.passer_chaque_nuit()
    assert (bilan.effaces, bilan.arret) == (0, "PermissionError")
    assert stockage().existe(premier) and stockage().existe(second)
    s.expire_all()
    assert {f.cle for f in s.exec(select(FichierRecu))} == {premier, second}
    assert NOM not in caplog.text and "fichier_non_rattache_efface" not in caplog.text
    assert module.passer_chaque_nuit().effaces == 2


def test_le_plafond_borne_une_nuit_et_la_suivante_reprend(s, monkeypatch):
    monkeypatch.setattr(module, "PLAFOND", 2)
    cles = [_envoi(s) for _ in range(3)]
    assert module.passer_chaque_nuit().effaces == 2
    assert [stockage().existe(c) for c in cles] == [False, False, True]
    assert module.passer_chaque_nuit().effaces == 1
    assert module.passer_chaque_nuit().a_effacer == 0


def test_la_tache_passe_hors_de_la_bascule():
    from apscheduler.schedulers.background import BackgroundScheduler

    planificateur = BackgroundScheduler(timezone="Europe/Paris")
    module.enregistrer(planificateur)
    champs = {
        c.name: str(c) for c in planificateur.get_job("fichiers_non_rattaches").trigger.fields
    }
    minutes = int(champs["hour"]) * 60 + int(champs["minute"])
    assert not 90 <= minutes <= 270, "la bascule copie les fichiers de 01:30 à 04:30"
