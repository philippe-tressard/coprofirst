"""Les copies restées à la racine du volume (#4142) : au moindre doute, le fichier reste.

1. **À blanc par défaut** : la route compte, et ne change rien.
2. **Appliquée**, elle retire le seul fichier qui a un jumeau IDENTIQUE au privé et que rien ne
   désigne ; le jumeau reste ; relancée, elle ne trouve plus rien.
3. **Gardé** : sans jumeau, jumeau différent d'un octet, adresse ou clé écrite en base ; une
   valeur illisible garde tout ; sans sauvegarde récente, `appliquer` est refusé.
4. La réponse et le journal disent des nombres, jamais un nom de fichier.
5. La clé de maintenance COMPTE et ne sait rien effacer ; la session d'administrateur seule retire.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from app.auth.deps import get_current_user
from app.config import get_settings
from app.database import get_session
from app.main import app
from app.models.communaute import PetiteAnnonce
from app.models.fichiers_recus import FichierRecu
from app.models.core import RoleUtilisateur
from app.utils.rangement_racine import ranger_la_racine
from app.utils.stockage import stockage
from tests.aides_base import compte, sauvegarde_reussie

ROUTE = "/admin/maintenance/racine"
ROUTE_CLE = "/admin/maintenance/compte-racine"
CLE = "cle-de-test-du-compte-de-trente-deux-caracteres"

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
def volume(disque_jetable, session):
    """Un double fidèle, un fichier seul, un double d'un octet différent."""
    _poser(DOUBLE, b"contenu-A", b"contenu-A")
    _poser(SEUL, b"contenu-B", None)
    _poser(PRESQUE, b"contenu-C", b"contenu-D")
    return disque_jetable


def test_a_blanc_compte_sans_rien_changer(volume, session):
    avant = _volume()
    rendu = ranger_la_racine(session)
    assert (rendu["fichiers"], rendu["retirables"], rendu["sans_jumeau"]) == (3, 1, 2)
    assert rendu["retires"] == 0 and _volume() == avant


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def _connecter(session, role: RoleUtilisateur):
    qui = compte(session, roles_json=role.value)
    app.dependency_overrides[get_current_user] = lambda: qui
    return qui


def test_la_route_compte_par_defaut_et_retire_sur_demande(volume, session, client, caplog):
    sauvegarde_reussie(session)
    _connecter(session, RoleUtilisateur.admin)
    avant = _volume()
    r = client.post(ROUTE)
    assert r.status_code == 200 and r.json()["retirables"] == 1 and _volume() == avant

    with caplog.at_level(logging.INFO):
        applique = client.post(f"{ROUTE}?appliquer=true")
    assert applique.json()["retires"] == 1
    assert set(avant) - set(_volume()) == {DOUBLE}
    assert stockage().lire(f"prive/{DOUBLE}") == b"contenu-A"
    assert client.post(f"{ROUTE}?appliquer=true").json()["retires"] == 0
    assert "racine_rangee" in caplog.text
    for nom in (DOUBLE, SEUL, PRESQUE):
        assert nom not in r.text + applique.text + caplog.text


def test_sans_sauvegarde_recente_la_route_refuse(volume, session, client):
    _connecter(session, RoleUtilisateur.admin)
    avant = _volume()
    r = client.post(f"{ROUTE}?appliquer=true")
    assert r.status_code == 409 and "REFUS" in r.text and _volume() == avant


def test_une_erreur_disque_ne_dit_aucun_chemin(volume, session, client, monkeypatch):
    def casse(_session, **_):
        raise OSError(13, "refusé", f"/app/uploads/{DOUBLE}")

    monkeypatch.setattr("app.utils.rangement_racine.ranger_la_racine", casse)
    _connecter(session, RoleUtilisateur.admin)
    r = client.post(ROUTE)
    assert r.status_code == 500 and "Rangement interrompu" in r.text
    assert DOUBLE not in r.text and "uploads" not in r.text


def test_un_resident_n_entre_pas(volume, session, client):
    _connecter(session, RoleUtilisateur.résident)
    assert client.post(ROUTE).status_code == 403


def test_la_cle_de_maintenance_compte_et_n_efface_rien(volume, session, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "maintenance_key", CLE)
    sauvegarde_reussie(session)
    avant = _volume()
    assert client.post(ROUTE_CLE).status_code in (401, 403)
    r = client.post(f"{ROUTE_CLE}?appliquer=true", headers={"x-maintenance-key": CLE})
    assert r.json() == {"comptes": {"fichiers": 3, "retirables": 1}, "erreurs": []}
    assert _volume() == avant
    assert client.post(ROUTE, headers={"x-maintenance-key": CLE}).status_code in (401, 403)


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
    sauvegarde_reussie(session)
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
    sauvegarde_reussie(session)
    rendu = ranger_la_racine(session, appliquer=True)
    assert rendu["valeurs_illisibles"] == 1 and rendu["retires"] == 0
    assert _volume() == avant


def test_un_dossier_prive_qui_est_un_lien_ne_prouve_rien(disque_jetable, session):
    """`prive` → la racine : le « jumeau » serait le fichier lui-même."""
    stockage().ecrire(DOUBLE, b"seule copie")
    (stockage().racine / "prive").symlink_to(stockage().racine, target_is_directory=True)
    sauvegarde_reussie(session)
    rendu = ranger_la_racine(session, appliquer=True)
    assert rendu["retires"] == 0 and stockage().existe(DOUBLE)


def test_une_racine_vide(disque_jetable, session):
    assert ranger_la_racine(session)["fichiers"] == 0
