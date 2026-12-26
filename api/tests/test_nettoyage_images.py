"""Le retrait des métadonnées des images stockées avant la v4.36.0.

1. **À blanc par défaut** : la commande juge, et ne touche ni au volume ni à la base.
2. **Appliquée**, elle ne réécrit que les images à nettoyer des dossiers nommés, à l'affichage
   identique, avec leurs droits, et corrige la taille que la base en dit.
3. **Dans le doute, rien** : affichage changé ou non vérifiable, sauvegarde absente ou vieille,
   dossier mal nommé — le fichier reste tel quel.
4. **Reprise** : tuée en route, elle laisse des fichiers entiers et se relance.
5. Ni la sortie ni le journal ne disent un nom de fichier.

⚠️ Test de rattrapage : il se retire avec la commande, une fois le nettoyage appliqué partout
où il devait l'être (`standards/06` §3).
"""

from __future__ import annotations

import io
import itertools
import logging
import os
from datetime import timedelta
from types import SimpleNamespace

import pytest
from PIL import Image, PngImagePlugin
from sqlmodel import Session

from app import contexte
from app.auth.deps import get_current_user
from app.main import app
from app.models.core import RoleUtilisateur
from app.models.documents import Document
from app.models.sauvegarde import StatutSauvegarde
from app.utils import commentaires_photos, nettoyage_images
from app.utils.images import meme_affichage
from app.utils.backup import SAUVEGARDE_MAX_HEURES
from app.utils.backup import SauvegardeRequise
from app.utils.nettoyage_images import (
    DejaEnCours,
    DemandeRefusee,
    etat_du_nettoyage,
    lancer_le_nettoyage,
)
from app.utils.stockage import StockageDisque, stockage
from tests.aides_base import client, compte, entetes_cle, sauvegarde_reussie  # noqa: F401 — fixtures

ROUTE = "/admin/maintenance/images"
ROUTE_CLE = "/admin/maintenance/compte-images"

#: Un nom comme en porte le volume : il ne doit paraître ni à la sortie ni au journal.
NOM = "plan-de-quelquun"
DOC, PNG = f"prive/{NOM}.jpg", f"prive/{NOM}.png"
PROPRE, AILLEURS = f"prive/{NOM}-propre.jpg", f"tickets/{NOM}.jpg"
PDF = f"prive/{NOM}.pdf"


def _image(fmt: str = "JPEG", *, metadonnees: bool = True) -> bytes:
    img = Image.effect_noise((48, 32), 60).convert("RGB")
    exif = img.getexif()
    exif[271], exif[274] = "AppareilInventé", 6
    exif.get_ifd(0x8825).update({1: "N", 2: (48.0, 51.0, 30.0), 3: "E", 4: (2.0, 21.0, 0.0)})
    sortie = io.BytesIO()
    img.save(sortie, format=fmt, **({"exif": exif} if metadonnees else {}))
    return sortie.getvalue()


@pytest.fixture
def volume(disque_jetable, session, monkeypatch):
    """Quatre images dont une propre, un PDF, et la commande branchée sur la base du test."""
    monkeypatch.setattr(contexte, "nouvelle_session", lambda: Session(session.get_bind()))
    fichiers = {
        DOC: _image(),
        PNG: _image("PNG"),
        PROPRE: _image(metadonnees=False),
        AILLEURS: _image(),
        PDF: b"%PDF-1.7 GPSLatitude",
    }
    for cle, octets in fichiers.items():
        stockage().ecrire(cle, octets)
    session.add(Document(titre="Plan", fichier_nom="plan", fichier_cle=DOC, taille_octets=1))
    session.commit()
    return disque_jetable


@pytest.fixture
def sauvegarde(session):
    return sauvegarde_reussie(session)


def _etat(volume) -> dict:
    return {
        f.relative_to(volume).as_posix(): (f.read_bytes(), f.stat().st_mtime_ns)
        for f in volume.rglob("*")
        if f.is_file()
    }


def _vue(octets: bytes) -> tuple:
    from PIL import ImageOps

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(octets)))
    return img.size, img.tobytes()


def _taille(session) -> int:
    session.expire_all()
    return session.query(Document).filter_by(fichier_cle=DOC).one().taille_octets


def _partir(session, *dossiers, appliquer=True) -> list[tuple]:
    """Le lancement seul : la tâche est mise de côté, comme le fait la réponse 202."""
    taches: list[tuple] = []
    lancer_le_nettoyage(session, lambda *t: taches.append(t), dossiers, appliquer=appliquer)
    return taches


def _lancer(session, *dossiers, appliquer=True) -> dict:
    tache, *arguments = _partir(session, *dossiers, appliquer=appliquer)[0]
    tache(*arguments)
    return etat_du_nettoyage()


@pytest.fixture(autouse=True)
def etat_neuf():
    contexte.etat(nettoyage_images._ETAT).clear()


def test_a_blanc_elle_juge_et_n_ecrit_rien(volume, session, caplog):
    avant = _etat(volume)
    with caplog.at_level(logging.INFO):
        rendu = _lancer(session, appliquer=False)
    assert rendu["total"] == {"image(s)": 4, "à nettoyer": 3, "déjà propre(s)": 1}
    assert rendu["mode"] == "à blanc" and not rendu["partiel"]
    assert _etat(volume) == avant and _taille(session) == 1
    assert "images_nettoyees" in caplog.text and "à blanc" in caplog.text
    assert NOM not in str(rendu) + caplog.text


def test_appliquee_elle_ne_touche_que_le_dossier_nomme(volume, session, sauvegarde, caplog):
    avant = _etat(volume)
    os.chmod(volume / DOC, 0o640)
    with caplog.at_level(logging.INFO):
        rendu = _lancer(session, "prive")
    assert rendu["dossiers"] == {"prive": {"image(s)": 3, "nettoyée(s)": 2, "déjà propre(s)": 1}}
    apres = _etat(volume)
    assert apres.keys() == avant.keys(), "aucun fichier de plus, aucun de moins"
    assert {c for c in avant if apres[c] != avant[c]} == {DOC, PNG}
    for cle in (DOC, PNG):
        assert _vue(apres[cle][0]) == _vue(avant[cle][0]), "l'affichage n'a pas bougé"
        assert not Image.open(io.BytesIO(apres[cle][0])).getexif().get_ifd(0x8825)
    assert (volume / DOC).stat().st_mode & 0o777 == 0o640
    assert _taille(session) == len(apres[DOC][0])
    assert NOM not in str(rendu) + caplog.text and "appliqué" in caplog.text
    #  Le compte de l'autre commande et celui-ci disent la même chose.
    assert commentaires_photos.compter()["prive"]["métadonnées"] == 0

    _lancer(session, "prive")
    assert _etat(volume) == apres, "relancée, elle ne réécrit rien"


@pytest.mark.parametrize("meme,etat", [(False, "affichage changé"), (None, "non vérifiable")])
def test_dans_le_doute_le_fichier_reste(volume, session, sauvegarde, monkeypatch, meme, etat):
    monkeypatch.setattr(nettoyage_images, "meme_affichage", lambda *_: meme)
    avant = _etat(volume)
    rendu = _lancer(session, "prive")
    assert sum(n for nom, n in rendu["total"].items() if etat in nom) == 2
    assert _etat(volume) == avant and rendu["partiel"]


def test_ce_qui_suit_l_image_ne_compte_pas_dans_l_affichage(volume, session, sauvegarde):
    """Photo HDR ou en relief : la seconde image part, la première est la même."""
    img = Image.effect_noise((48, 32), 60).convert("RGB")
    sortie = io.BytesIO()
    img.save(sortie, format="MPO", save_all=True, append_images=[img.rotate(180)])
    stockage().ecrire(DOC, sortie.getvalue())
    assert Image.open(io.BytesIO(sortie.getvalue())).n_frames == 2, "le témoin en porte deux"
    assert not _lancer(session, "prive")["partiel"]
    assert len(stockage().lire(DOC)) < len(sortie.getvalue())


@pytest.mark.parametrize("fmt", ["GIF", "PNG", "WEBP"])
def test_une_seule_vue_qui_change_se_voit(fmt):
    """L'empreinte lit toutes les vues d'une animation, pas la première."""
    vues = [Image.new("RGB", (20, 10), c) for c in ("white", "red", "blue")]
    rendus = []
    for suite in (vues[1:], [vues[1], vues[1].rotate(180), vues[0]]):
        sortie = io.BytesIO()
        vues[0].save(sortie, format=fmt, save_all=True, append_images=suite, duration=80)
        rendus.append(sortie.getvalue())
    assert meme_affichage(rendus[0], rendus[0]) is True
    assert meme_affichage(*rendus) is False


def test_une_image_de_la_racine_se_nettoie_sous_le_nom_du_compte(volume, session, sauvegarde):
    """Le compte la dit dans « (racine) » : ce nom doit pouvoir s'appliquer, et rien d'autre."""
    stockage().ecrire(f"{NOM}.jpg", _image())
    avant = _etat(volume)
    _lancer(session, "(racine)")
    apres = _etat(volume)
    assert {c for c in avant if apres[c] != avant[c]} == {f"{NOM}.jpg"}


def test_une_image_coupee_est_gardee(volume, sauvegarde, session):
    """Elle se nettoierait, mais son affichage ne se compare pas."""
    coupe = _image()[:-200]
    stockage().ecrire(DOC, coupe)
    comptes = _lancer(session, "prive")["dossiers"]
    assert comptes["prive"]["gardée(s), affichage non vérifiable"] == 1
    assert stockage().lire(DOC) == coupe


@pytest.mark.parametrize("dossiers", [[], ["inconnu"], [".."]])
def test_un_usage_douteux_est_refuse(volume, session, sauvegarde, dossiers):
    avant = _etat(volume)
    with pytest.raises(DemandeRefusee):
        _lancer(session, *dossiers)
    assert _etat(volume) == avant


def test_un_seul_nettoyage_a_la_fois(volume, session, sauvegarde, caplog):
    avant = _etat(volume)
    with caplog.at_level(logging.INFO):
        tache, *arguments = _partir(session, "prive")[0]
    assert etat_du_nettoyage()["statut"] == "en cours" and etat_du_nettoyage()["partiel"]
    assert "images_nettoyage_lance" in caplog.text, "un redémarrage laisse une trace"
    with pytest.raises(DejaEnCours):
        _partir(session, "prive")
    assert _etat(volume) == avant
    tache(*arguments)
    assert etat_du_nettoyage()["statut"] == "terminé"
    assert not _lancer(session, "prive")["partiel"], "le verrou se rend"


def test_interrompu_il_le_dit_et_rend_la_main(volume, session, monkeypatch, caplog):
    def casser(_dossiers):
        raise PermissionError(f"/volume/{NOM}")

    monkeypatch.setattr(nettoyage_images, "images_du_volume", casser)
    with caplog.at_level(logging.INFO):
        rendu = _lancer(session, appliquer=False)
    assert rendu["statut"] == "interrompu" and rendu["partiel"]
    assert "PermissionError" in caplog.text and NOM not in caplog.text
    monkeypatch.undo()
    contexte.etat(nettoyage_images._ETAT).clear()
    assert etat_du_nettoyage()["statut"] == "inconnu" and etat_du_nettoyage()["partiel"]
    assert not nettoyage_images._EN_COURS.locked()


def test_la_route_repond_avant_le_travail_et_le_resultat_se_lit(
    volume, session, sauvegarde, client
):
    qui = compte(session, roles_json=RoleUtilisateur.admin.value)
    app.dependency_overrides[get_current_user] = lambda: qui
    avant = _etat(volume)
    assert client.get(ROUTE).json()["statut"] == "inconnu"
    r = client.post(ROUTE)
    assert r.status_code == 202
    assert (r.json()["statut"], r.json()["mode"]) == ("en cours", "à blanc")
    lu = client.get(ROUTE)
    assert lu.json()["statut"] == "terminé" and lu.json()["total"]["à nettoyer"] == 3
    assert _etat(volume) == avant
    assert client.post(f"{ROUTE}?appliquer=true").status_code == 400, "sans dossier nommé"
    assert client.post(f"{ROUTE}?appliquer=true&dossiers=prive").status_code == 202
    applique = client.get(ROUTE)
    assert applique.json()["total"]["nettoyée(s)"] == 2 and _etat(volume) != avant
    assert NOM not in lu.text + applique.text


@pytest.mark.parametrize("methode", ["get", "post"])
def test_un_resident_n_entre_pas(volume, session, client, methode):
    qui = compte(session, roles_json=RoleUtilisateur.résident.value)
    app.dependency_overrides[get_current_user] = lambda: qui
    assert getattr(client, methode)(ROUTE).status_code == 403


@pytest.mark.parametrize("cas", ["aucune", "vieille", "échouée"])
def test_sans_sauvegarde_recente_elle_refuse(volume, session, sauvegarde, cas):
    if cas == "aucune":
        session.delete(sauvegarde)
    elif cas == "vieille":
        sauvegarde.terminee_le -= timedelta(hours=SAUVEGARDE_MAX_HEURES)
    else:
        sauvegarde.statut = StatutSauvegarde.echouee
    session.commit()
    avant = _etat(volume)
    with pytest.raises(SauvegardeRequise):
        _lancer(session, "prive")
    assert _etat(volume) == avant
    assert _lancer(session, "prive", appliquer=False)["total"], "à blanc, elle n'en a pas besoin"


def test_tuee_en_route_elle_se_relance(volume, session, sauvegarde, monkeypatch):
    """Coupée entre la base et le fichier : l'image d'avant est entière, et tout se rattrape."""
    avant = _etat(volume)
    vrai = os.replace

    def coupure(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", coupure)
    with pytest.raises(KeyboardInterrupt):
        _lancer(session, "prive")
    assert _etat(volume) == avant, "aucune moitié de fichier, aucun reste"
    assert _taille(session) != 1, "la base d'abord : l'inverse ne se rattraperait jamais"

    monkeypatch.setattr(os, "replace", vrai)
    reste = volume / "prive" / ".0a1b.provisoire"  # ce que laisserait une coupure de courant
    reste.write_bytes(b"\xff\xd8\xff")
    assert not _lancer(session, "prive")["partiel"], "coupé, le verrou est rendu"
    assert not reste.exists()
    assert _taille(session) == len(stockage().lire(DOC))


def test_un_fichier_efface_entre_temps_ne_revient_pas(volume, monkeypatch):
    vrai = os.fsync

    def effacer(descripteur):
        (volume / DOC).unlink()
        vrai(descripteur)

    monkeypatch.setattr(os, "fsync", effacer)
    with pytest.raises(FileNotFoundError):
        stockage().remplacer(DOC, b"x")
    assert not (volume / DOC).exists() and not list(volume.rglob("*.provisoire"))


def test_un_fichier_qui_resiste_se_dit_et_les_autres_partent(
    volume, session, sauvegarde, monkeypatch
):
    vrai, octets_d_avant = StockageDisque.remplacer, len(stockage().lire(DOC))

    def remplacer(self, cle, octets):
        if cle == DOC:
            raise PermissionError(cle)
        vrai(self, cle, octets)

    monkeypatch.setattr(StockageDisque, "remplacer", remplacer)
    rendu = _lancer(session, "prive")
    assert rendu["total"]["en échec"] == 1 and rendu["total"]["nettoyée(s)"] == 1
    assert _taille(session) == octets_d_avant, "la base dit la taille du fichier resté là"
    assert rendu["partiel"] and NOM not in str(rendu)


def test_un_gamma_perdu_est_un_affichage_change():
    """Un navigateur l'applique : le perdre change les couleurs, à pixels égaux."""
    img, rendus = Image.new("RGB", (20, 10), "gray"), []
    for gamma in (None, 45455):
        blocs = PngImagePlugin.PngInfo()
        if gamma:
            blocs.add(b"gAMA", gamma.to_bytes(4, "big"))
        sortie = io.BytesIO()
        img.save(sortie, format="PNG", pnginfo=blocs)
        rendus.append(sortie.getvalue())
    assert meme_affichage(*rendus) is False


#  ── Le compte sans décodage, à clé, de la maintenance (#4159) ──────────────


def _interdit(*_a, **_k):
    raise AssertionError("ce geste n'a pas lieu dans un compte")


def test_le_compte_a_cle_ne_decode_rien_et_rend_un_maximum(
    volume, client, entetes_cle, monkeypatch
):
    monkeypatch.setattr(nettoyage_images, "meme_affichage", _interdit)
    r = client.post(ROUTE_CLE, headers=entetes_cle)
    assert r.json() == {
        "comptes": {"images_lues": 4, "images_a_nettoyer_au_plus": 3, "images_illisibles": 0},
        "erreurs": [],
    }


def test_la_route_a_cle_ne_peut_pas_appliquer(
    volume, session, sauvegarde, client, entetes_cle, monkeypatch
):
    monkeypatch.setattr(nettoyage_images, "_remplacer", _interdit)
    avant = _etat(volume)
    r = client.post(
        f"{ROUTE_CLE}?appliquer=true&dossiers=prive", headers=entetes_cle, json={"appliquer": True}
    )
    assert r.status_code == 200 and r.json()["comptes"]["images_a_nettoyer_au_plus"] == 3
    assert _etat(volume) == avant and _taille(session) == 1
    #  Et la clé n'ouvre pas la route qui, elle, sait appliquer.
    r = client.post(f"{ROUTE}?appliquer=true&dossiers=prive", headers=entetes_cle)
    assert r.status_code in (401, 403) and _etat(volume) == avant


@pytest.mark.parametrize("entetes", [{}, {"x-maintenance-key": "une-autre"}])
def test_sans_la_cle_le_compte_ne_lit_rien(volume, client, entetes_cle, monkeypatch, entetes):
    monkeypatch.setattr(nettoyage_images, "images_du_volume", _interdit)
    assert client.post(ROUTE_CLE, headers=entetes).status_code in (401, 403)


def test_le_compte_ne_dit_aucun_nom_de_fichier(volume, client, entetes_cle, monkeypatch, caplog):
    stockage().ecrire(f"prive/{NOM}-casse.png", _image("PNG")[:20])
    with caplog.at_level(logging.INFO):
        r = client.post(ROUTE_CLE, headers=entetes_cle)
    assert r.json()["comptes"]["images_illisibles"] == 1
    assert NOM not in r.text + caplog.text

    def casse(*_a):
        raise OSError(f"/volume/prive/{NOM}.jpg")

    monkeypatch.setattr(nettoyage_images, "images_du_volume", casse)
    with caplog.at_level(logging.INFO):
        r = client.post(ROUTE_CLE, headers=entetes_cle)
    assert r.json() == {"comptes": {"images_lues": 0}, "erreurs": ["parcours interrompu"]}
    assert NOM not in r.text + caplog.text


def test_la_limite_de_duree_atteinte_ne_rend_aucun_total(volume, client, entetes_cle, monkeypatch):
    #  L'horloge avance de 40 s à chaque lecture : la troisième image passe la limite.
    heures = itertools.count(0, 40)
    monkeypatch.setattr(nettoyage_images, "time", SimpleNamespace(monotonic=lambda: next(heures)))
    r = client.post(ROUTE_CLE, headers=entetes_cle)
    assert r.json() == {"comptes": {"images_lues": 2}, "erreurs": ["limite de durée atteinte"]}


def test_un_dossier_ferme_ne_rend_aucun_total(volume, client, entetes_cle, monkeypatch):
    monkeypatch.setattr(nettoyage_images, "dossiers_illisibles", lambda: 1)
    r = client.post(ROUTE_CLE, headers=entetes_cle)
    assert r.json() == {"comptes": {"images_lues": 4}, "erreurs": ["un dossier est fermé"]}


def test_aucune_image_lue_ne_rend_aucun_total(volume, client, entetes_cle, monkeypatch):
    monkeypatch.setattr(nettoyage_images, "images_du_volume", lambda: iter(()))
    r = client.post(ROUTE_CLE, headers=entetes_cle)
    assert r.json() == {"comptes": {"images_lues": 0}, "erreurs": ["aucune image lue"]}
