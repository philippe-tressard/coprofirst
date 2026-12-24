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
import logging
import os
from datetime import timedelta

import pytest
from PIL import Image, PngImagePlugin
from sqlmodel import Session

from app import contexte
from app.models.documents import Document
from app.models.sauvegarde import HistoriqueSauvegarde, StatutSauvegarde
from app.utils import commentaires_photos, horloge, nettoyage_images
from app.utils.images import meme_affichage
from app.utils.nettoyage_images import SAUVEGARDE_MAX_HEURES, _principal, nettoyer_le_volume
from app.utils.stockage import StockageDisque, stockage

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
    ligne = HistoriqueSauvegarde(
        statut=StatutSauvegarde.reussie, terminee_le=horloge.maintenant() - timedelta(hours=1)
    )
    session.add(ligne)
    session.commit()
    return ligne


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


def test_a_blanc_elle_juge_et_n_ecrit_rien(volume, session, capsys, caplog):
    avant = _etat(volume)
    with caplog.at_level(logging.INFO):
        assert _principal([]) == 0
    sortie = capsys.readouterr()
    assert "À blanc" in sortie.out
    assert "TOTAL : 4 image(s), 3 à nettoyer, 1 déjà propre(s)" in sortie.out
    assert _etat(volume) == avant and _taille(session) == 1
    assert "images_nettoyees" in caplog.text and "à blanc" in caplog.text
    assert NOM not in sortie.out + sortie.err + caplog.text


def test_appliquee_elle_ne_touche_que_le_dossier_nomme(volume, session, sauvegarde, capsys, caplog):
    avant = _etat(volume)
    os.chmod(volume / DOC, 0o640)
    with caplog.at_level(logging.INFO):
        assert _principal(["prive", "--appliquer"]) == 0
    sortie = capsys.readouterr()
    assert "prive : 3 image(s), 2 nettoyée(s), 1 déjà propre(s)" in sortie.out
    apres = _etat(volume)
    assert apres.keys() == avant.keys(), "aucun fichier de plus, aucun de moins"
    assert {c for c in avant if apres[c] != avant[c]} == {DOC, PNG}
    for cle in (DOC, PNG):
        assert _vue(apres[cle][0]) == _vue(avant[cle][0]), "l'affichage n'a pas bougé"
        assert not Image.open(io.BytesIO(apres[cle][0])).getexif().get_ifd(0x8825)
    assert (volume / DOC).stat().st_mode & 0o777 == 0o640
    assert _taille(session) == len(apres[DOC][0])
    assert NOM not in sortie.out + sortie.err + caplog.text and "appliqué" in caplog.text
    #  Le compte de l'autre commande et celui-ci disent la même chose.
    assert commentaires_photos.compter()["prive"]["métadonnées"] == 0

    assert _principal(["prive", "--appliquer"]) == 0
    assert _etat(volume) == apres, "relancée, elle ne réécrit rien"


@pytest.mark.parametrize("meme,etat", [(False, "affichage changé"), (None, "non vérifiable")])
def test_dans_le_doute_le_fichier_reste(volume, sauvegarde, monkeypatch, capsys, meme, etat):
    monkeypatch.setattr(nettoyage_images, "meme_affichage", lambda *_: meme)
    avant = _etat(volume)
    assert _principal(["prive", "--appliquer"]) == 1
    sortie = capsys.readouterr()
    assert f"2 gardée(s), {'affichage ' if meme is None else ''}{etat}" in sortie.out
    assert _etat(volume) == avant and "PARTIEL" in sortie.err


def test_ce_qui_suit_l_image_ne_compte_pas_dans_l_affichage(volume, sauvegarde):
    """Photo HDR ou en relief : la seconde image part, la première est la même."""
    img = Image.effect_noise((48, 32), 60).convert("RGB")
    sortie = io.BytesIO()
    img.save(sortie, format="MPO", save_all=True, append_images=[img.rotate(180)])
    stockage().ecrire(DOC, sortie.getvalue())
    assert Image.open(io.BytesIO(sortie.getvalue())).n_frames == 2, "le témoin en porte deux"
    assert _principal(["prive", "--appliquer"]) == 0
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


def test_une_image_de_la_racine_se_nettoie_sous_le_nom_du_compte(volume, sauvegarde):
    """Le compte la dit dans « (racine) » : ce nom doit pouvoir s'appliquer, et rien d'autre."""
    stockage().ecrire(f"{NOM}.jpg", _image())
    avant = _etat(volume)
    assert _principal(["(racine)", "--appliquer"]) == 0
    apres = _etat(volume)
    assert {c for c in avant if apres[c] != avant[c]} == {f"{NOM}.jpg"}


def test_une_image_coupee_est_gardee(volume, sauvegarde, session):
    """Elle se nettoierait, mais son affichage ne se compare pas."""
    coupe = _image()[:-200]
    stockage().ecrire(DOC, coupe)
    comptes = nettoyer_le_volume(session, ["prive"], appliquer=True)
    assert comptes["prive"]["gardée(s), affichage non vérifiable"] == 1
    assert stockage().lire(DOC) == coupe


@pytest.mark.parametrize(
    "arguments",
    [["--appliquer"], ["inconnu", "--appliquer"], ["--appliqer"], ["..", "--appliquer"]],
)
def test_un_usage_douteux_est_refuse(volume, sauvegarde, arguments):
    avant = _etat(volume)
    assert _principal(arguments) == 2
    assert _etat(volume) == avant


@pytest.mark.parametrize("cas", ["aucune", "vieille", "échouée"])
def test_sans_sauvegarde_recente_elle_refuse(volume, session, sauvegarde, capsys, cas):
    if cas == "aucune":
        session.delete(sauvegarde)
    elif cas == "vieille":
        sauvegarde.terminee_le -= timedelta(hours=SAUVEGARDE_MAX_HEURES)
    else:
        sauvegarde.statut = StatutSauvegarde.echouee
    session.commit()
    avant = _etat(volume)
    assert _principal(["prive", "--appliquer"]) == 2
    assert "REFUS" in capsys.readouterr().err and _etat(volume) == avant
    assert _principal(["prive"]) == 0, "à blanc, elle n'en a pas besoin"


def test_tuee_en_route_elle_se_relance(volume, session, sauvegarde, monkeypatch):
    """Coupée entre la base et le fichier : l'image d'avant est entière, et tout se rattrape."""
    avant = _etat(volume)
    vrai = os.replace

    def coupure(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", coupure)
    with pytest.raises(KeyboardInterrupt):
        _principal(["prive", "--appliquer"])
    assert _etat(volume) == avant, "aucune moitié de fichier, aucun reste"
    assert _taille(session) != 1, "la base d'abord : l'inverse ne se rattraperait jamais"

    monkeypatch.setattr(os, "replace", vrai)
    reste = volume / "prive" / ".0a1b.provisoire"  # ce que laisserait une coupure de courant
    reste.write_bytes(b"\xff\xd8\xff")
    assert _principal(["prive", "--appliquer"]) == 0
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
    volume, session, sauvegarde, monkeypatch, capsys
):
    vrai, octets_d_avant = StockageDisque.remplacer, len(stockage().lire(DOC))

    def remplacer(self, cle, octets):
        if cle == DOC:
            raise PermissionError(cle)
        vrai(self, cle, octets)

    monkeypatch.setattr(StockageDisque, "remplacer", remplacer)
    assert _principal(["prive", "--appliquer"]) == 1
    sortie = capsys.readouterr()
    assert "1 en échec" in sortie.out and "1 nettoyée(s)" in sortie.out
    assert _taille(session) == octets_d_avant, "la base dit la taille du fichier resté là"
    assert NOM not in sortie.out + sortie.err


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
