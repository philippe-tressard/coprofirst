"""Les copies restées à la racine du volume (#4142) : au moindre doute, le fichier reste.

1. **À blanc par défaut** : la commande compte, et ne change rien.
2. **Appliquée**, elle retire le seul fichier qui a un jumeau IDENTIQUE au privé et que rien ne
   désigne ; le jumeau reste ; relancée, elle ne trouve plus rien.
3. **Gardé** : sans jumeau, jumeau différent d'un octet, adresse ou clé écrite en base ; une
   valeur illisible garde tout ; sans sauvegarde récente, `--appliquer` refuse.
4. La sortie et le journal disent des nombres, jamais un nom de fichier.
"""

from __future__ import annotations

import logging

import pytest
from sqlmodel import Session

from app import contexte
from app.models.communaute import PetiteAnnonce
from app.models.fichiers_recus import FichierRecu
from app.utils.rangement_racine import _principal, ranger_la_racine
from app.utils.stockage import stockage
from tests.aides_base import compte, sauvegarde_reussie

#: Des noms comme en porte le volume : ils ne doivent paraître ni à la sortie ni au journal.
DOUBLE, SEUL, PRESQUE = "plan-de-quelquun.pdf", "releve-seul.pdf", "bail-presque.pdf"


def _volume() -> dict[str, bytes]:
    return {
        cle: stockage().lire(cle)
        for cle in sorted(
            p.relative_to(stockage().racine).as_posix()
            for p in stockage().racine.rglob("*")
            if p.is_file()
        )
    }


def _poser(nom: str, racine: bytes, prive: bytes | None) -> None:
    stockage().ecrire(nom, racine)
    if prive is not None:
        stockage().ecrire(f"prive/{nom}", prive)


@pytest.fixture
def volume(disque_jetable, session, monkeypatch):
    """Un double fidèle, un fichier seul, un double d'un octet différent — et la base du test."""
    monkeypatch.setattr(contexte, "nouvelle_session", lambda: Session(session.get_bind()))
    _poser(DOUBLE, b"contenu-A", b"contenu-A")
    _poser(SEUL, b"contenu-B", None)
    _poser(PRESQUE, b"contenu-C", b"contenu-D")
    return disque_jetable


def test_a_blanc_compte_sans_rien_changer(volume, session):
    avant = _volume()
    rendu = ranger_la_racine(session)
    assert (rendu["fichiers"], rendu["retirables"], rendu["sans_jumeau"]) == (3, 1, 2)
    assert rendu["retires"] == 0 and _volume() == avant


def test_applique_retire_le_seul_double_fidele(volume, session, capsys, caplog):
    sauvegarde_reussie(session)
    avant = _volume()
    with caplog.at_level(logging.INFO):
        assert _principal(["--appliquer"]) == 1, "deux fichiers restent : il faut le dire"
    assert set(avant) - set(_volume()) == {DOUBLE}
    assert stockage().lire(f"prive/{DOUBLE}") == b"contenu-A"
    assert ranger_la_racine(session, appliquer=True)["retires"] == 0
    dit = capsys.readouterr()
    assert "racine_rangee" in caplog.text
    for nom in (DOUBLE, SEUL, PRESQUE):
        assert nom not in dit.out + dit.err + caplog.text


@pytest.mark.parametrize(
    "citation",
    ["texte riche", "texte encodé", "adresse", "clé"],
)
def test_un_fichier_designe_en_base_reste(volume, session, citation):
    fichier = "vue de cour.jpg"
    _poser(fichier, b"image", b"image")
    auteur = compte(session)
    if citation == "adresse":
        auteur.photo_url = stockage().url(fichier)
        session.add(auteur)
    elif citation == "clé":
        session.add(FichierRecu(cle=fichier))
    else:
        ecrit = fichier.replace(" ", "%20") if citation == "texte encodé" else fichier
        session.add(
            PetiteAnnonce(
                titre="Vélo",
                description=f'<img src="/uploads/{ecrit}">',
                auteur_id=auteur.id,
                perimetre_cible=None,
            )
        )
    session.commit()
    rendu = ranger_la_racine(session, appliquer=True)
    assert sum(rendu["cites"].values()) == 1
    assert stockage().existe(fichier) and not stockage().existe(DOUBLE)


def test_un_nom_nu_hors_colonne_de_cle_n_est_qu_un_libelle(volume, session):
    auteur = compte(session)
    session.add(
        PetiteAnnonce(titre=DOUBLE, description="", auteur_id=auteur.id, perimetre_cible=None)
    )
    session.commit()
    assert ranger_la_racine(session)["retirables"] == 1


def test_une_valeur_illisible_garde_tout(volume, session):
    compte(session, photo_url="/uploads/../hors-racine.webp")
    avant = _volume()
    rendu = ranger_la_racine(session, appliquer=True)
    assert rendu["valeurs_illisibles"] == 1 and rendu["retires"] == 0
    assert _volume() == avant


def test_un_dossier_prive_qui_est_un_lien_ne_prouve_rien(disque_jetable, session):
    """`prive` → la racine : le « jumeau » serait le fichier lui-même."""
    stockage().ecrire(DOUBLE, b"seule copie")
    (stockage().racine / "prive").symlink_to(stockage().racine, target_is_directory=True)
    rendu = ranger_la_racine(session, appliquer=True)
    assert rendu["retires"] == 0 and stockage().existe(DOUBLE)


def test_sans_sauvegarde_recente_elle_refuse(volume, capsys):
    avant = _volume()
    assert _principal(["--appliquer"]) == 2
    assert "REFUS" in capsys.readouterr().err and _volume() == avant


def test_une_racine_vide_ou_un_argument_inconnu(disque_jetable, session, monkeypatch):
    monkeypatch.setattr(contexte, "nouvelle_session", lambda: Session(session.get_bind()))
    assert _principal([]) == 0
    assert _principal(["--appliqer"]) == 2
