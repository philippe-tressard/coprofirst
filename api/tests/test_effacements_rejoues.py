"""Un fichier effacé sur le nœud qui sert part aussi de l'autre (#3878).

Deux nœuds, une base : la base est répliquée en flux, les volumes ne le sont pas — la
bascule les copie par un ajout sans retrait (`scripts/lib/lib-volumes.sh`), le failover
ne copie rien. Ce contrôle pose deux racines, A et B, sur la même base :

1. un effacement sur A, puis le rejeu de B quand il prend la main : le fichier part de B ;
2. **à blanc** tant que le rejeu n'est pas armé (`REJEU_EFFACEMENTS`) : il compte, il garde ;
3. jamais un fichier encore cité, réécrit depuis son effacement, ou jamais effacé ;
4. une valeur illisible en base suspend tout effacement ;
5. ni la base ni le journal ne gardent la clé — elle porte souvent un nom.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from sqlmodel import delete, select

from app import contexte
from app.config import get_settings
from app.models.fichiers_recus import FichierEfface, FichierRecu
from app.utils import effacements
from app.utils.effacements import empreinte, rejouer_effacements
from app.utils.stockage import stockage
from tests.aides_base import compte
from tests.aides_horloge import vieillir

CLE = "avatars/3878_essai_portrait.jpg"


def _poser(racine: Path, cle: str, age_secondes: int = 3600) -> Path:
    chemin = racine / cle
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes(b"\xff\xd8")
    vieillir(chemin, heures=age_secondes / 3600)
    return chemin


@pytest.fixture()
def deux_noeuds(monkeypatch, tmp_path):
    """A sert (la racine de `stockage()`), B est le pair ; la base est celle du processus."""
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    monkeypatch.setattr(get_settings(), "uploads_dir", str(a))
    monkeypatch.setattr(get_settings(), "rejeu_effacements", False)
    with contexte.nouvelle_session() as s:
        s.exec(delete(FichierEfface))
        s.exec(delete(FichierRecu).where(FichierRecu.cle.like("%3878%")))
        s.commit()
        yield s, a, b


def test_un_fichier_efface_sur_l_actif_part_du_pair_quand_il_prend_la_main(deux_noeuds):
    s, a, b = deux_noeuds
    _poser(a, CLE), _poser(b, CLE)
    stockage().supprimer(CLE)
    assert not (a / CLE).exists()

    rendu = rejouer_effacements(s, racine=b, appliquer=True)

    assert not (b / CLE).exists(), "le pair a gardé un fichier effacé sur l'actif"
    assert rendu["fichiers"] == {"avatars": 1}
    assert rendu["fichiers_effaces"] == 1


def test_a_blanc_tant_que_le_rejeu_n_est_pas_arme(deux_noeuds):
    s, a, b = deux_noeuds
    _poser(a, CLE), _poser(b, CLE)
    stockage().supprimer(CLE)

    rendu = rejouer_effacements(s, racine=b)

    assert rendu["mode"] == "à blanc"
    assert rendu["fichiers"] == {"avatars": 1}
    assert rendu["fichiers_effaces"] == 0
    assert (b / CLE).exists()


def test_rien_que_ce_qui_a_ete_efface_et_que_rien_ne_cite(deux_noeuds):
    s, a, b = deux_noeuds
    citee, reecrite, jamais = "avatars/3878_cite.jpg", "annonces/3878_reecrite.jpg", "logo/x.png"
    for cle in (CLE, citee, reecrite, jamais):
        _poser(a, cle), _poser(b, cle)
    for cle in (CLE, citee, reecrite):
        stockage().supprimer(cle)
    #  Cité de nouveau en base (une sauvegarde restaurée, une ligne qui l'a repris)…
    u = compte(s)
    u.photo_url = f"/uploads/{citee}"
    s.add(u)
    s.commit()
    #  … ou réécrit APRÈS son effacement : un nouveau fichier sous la même clé.
    _poser(b, reecrite, age_secondes=-60)

    rejouer_effacements(s, racine=b, appliquer=True)

    assert not (b / CLE).exists()
    assert (b / citee).exists(), "un fichier cité en base ne part jamais"
    assert (b / reecrite).exists(), "un fichier réécrit depuis son effacement ne part pas"
    assert (b / jamais).exists(), "un fichier jamais effacé ne part pas"


def test_une_valeur_illisible_suspend_tout_effacement(deux_noeuds, monkeypatch):
    s, a, b = deux_noeuds
    _poser(b, CLE)
    stockage().supprimer(CLE)
    monkeypatch.setattr(effacements, "citations", lambda _s: (set(), 1))

    rendu = rejouer_effacements(s, racine=b, appliquer=True)

    assert (b / CLE).exists()
    assert rendu["valeurs_illisibles"] == 1
    assert rendu["fichiers_effaces"] == 0


def test_ni_la_base_ni_le_journal_ne_gardent_la_cle(deux_noeuds, caplog):
    s, a, b = deux_noeuds
    _poser(a, CLE), _poser(b, CLE)
    caplog.set_level(logging.INFO)
    stockage().supprimer(CLE)
    rejouer_effacements(s, racine=b, appliquer=True)

    notes = s.exec(select(FichierEfface.empreinte)).all()
    assert notes == [empreinte(CLE)]
    assert "portrait" not in caplog.text
    assert any("effacements_rejoues" in r.getMessage() for r in caplog.records), (
        "chaque passage laisse sa ligne au journal de sécurité"
    )


def test_un_second_effacement_de_la_meme_cle_date_la_note_de_nouveau(deux_noeuds):
    s, a, b = deux_noeuds
    stockage().supprimer(CLE)
    premiere = s.exec(select(FichierEfface.efface_le)).one()
    stockage().supprimer(CLE)
    s.expire_all()
    assert s.exec(select(FichierEfface.efface_le)).one() >= premiere
    assert len(s.exec(select(FichierEfface)).all()) == 1


def test_un_fichier_a_la_racine_du_volume_ne_laisse_pas_son_nom_au_journal(deux_noeuds, caplog):
    s, a, b = deux_noeuds
    racine = "3878_proces_verbal_nominatif.pdf"
    _poser(a, racine), _poser(b, racine)
    caplog.set_level(logging.INFO)
    stockage().supprimer(racine)

    rendu = rejouer_effacements(s, racine=b, appliquer=True)

    assert not (b / racine).exists()
    assert rendu["fichiers"] == {"(racine)": 1}
    assert "nominatif" not in caplog.text


def test_un_fichier_efface_emporte_la_ligne_qui_garde_sa_cle(deux_noeuds):
    """#3888 : `fichier_recu` gardait la clé en clair d'un fichier effacé — souvent un nom."""
    s, a, b = deux_noeuds
    _poser(a, CLE)
    s.add(FichierRecu(cle=CLE))
    s.commit()

    stockage().supprimer(CLE)

    s.expire_all()
    assert not s.exec(select(FichierRecu).where(FichierRecu.cle == CLE)).all()


def _disque_qui_refuse(monkeypatch):
    def refuse(chemin, *_args, **_options):
        raise PermissionError(13, "refusé", str(chemin))

    monkeypatch.setattr(Path, "unlink", refuse)


def test_un_fichier_que_le_disque_garde_garde_aussi_sa_ligne(deux_noeuds, monkeypatch):
    """La ligne `fichier_recu` ne part qu'une fois le fichier parti : sans elle, un fichier
    resté sur le disque ne se retrouverait plus."""
    s, a, _b = deux_noeuds
    _poser(a, CLE)
    s.add(FichierRecu(cle=CLE))
    s.commit()

    with monkeypatch.context() as disque:
        _disque_qui_refuse(disque)
        with pytest.raises(PermissionError):
            stockage().supprimer(CLE)

    s.expire_all()
    assert (a / CLE).exists()
    assert s.exec(select(FichierRecu).where(FichierRecu.cle == CLE)).all()
    assert s.exec(select(FichierEfface.empreinte)).all() == [empreinte(CLE)], "noté avant"

    stockage().supprimer(CLE)
    s.expire_all()
    assert not (a / CLE).exists()
    assert not s.exec(select(FichierRecu).where(FichierRecu.cle == CLE)).all()


def test_le_rejeu_emporte_la_ligne_restee_apres_un_refus_du_disque(deux_noeuds, monkeypatch):
    s, a, b = deux_noeuds
    _poser(a, CLE), _poser(b, CLE)
    s.add(FichierRecu(cle=CLE))
    s.commit()
    with monkeypatch.context() as disque:
        _disque_qui_refuse(disque)
        with pytest.raises(PermissionError):
            stockage().supprimer(CLE)

    assert rejouer_effacements(s, racine=b, appliquer=True)["fichiers_effaces"] == 1

    s.expire_all()
    assert not s.exec(select(FichierRecu).where(FichierRecu.cle == CLE)).all()
