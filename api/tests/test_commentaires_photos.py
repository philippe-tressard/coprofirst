"""Une photo reçue ne garde rien de sa prise de vue, et le compte de celles d'avant (#4010).

1. **Le fichier écrit ne dit plus où la photo a été prise**, sous aucune forme (EXIF, XMP,
   commentaire), quel que soit le format reçu : Pillow recopiait le commentaire de lui-même.
2. **La commande de comptage** trouve les images d'avant, documents compris, qui portent
   encore des métadonnées ou une position ; elle ne change rien, et n'affiche ni nom de
   fichier ni contenu.

Les images sont fabriquées, le lieu inventé (dépôt public).
"""

from __future__ import annotations

import io
import os
import sys
import time

import pytest
from PIL import Image, TiffImagePlugin

from app.utils import commentaires_photos, images_moteur
from app.utils.commentaires_photos import _principal, compter, porte_un_commentaire
from app.utils.images_metadonnees.position import dit_une_position
from app.utils.stockage import stockage
from tests.aides_plan_niveaux import fixture_scene_du_plan  # noqa: F401 — la fixture `scene`

LIEU = b"48,51.5000N"


def _photo_localisee(fmt: str = "JPEG") -> bytes:
    """Une image qui dit où elle a été prise, par chaque voie que son format permet."""
    img = Image.new("RGB", (40, 20), "white")
    exif = img.getexif()
    exif[271] = "AppareilInventé"
    exif.get_ifd(0x8825).update({1: "N", 2: (48.0, 51.0, 30.0), 3: "E", 4: (2.0, 21.0, 0.0)})
    xmp = b'<x:xmpmeta xmlns:x="adobe:ns:meta/" GPSLatitude="' + LIEU + b'"/>'
    autres = {
        "JPEG": {"exif": exif, "xmp": xmp, "comment": LIEU},
        "GIF": {"comment": LIEU},
    }.get(fmt, {"exif": exif})
    sortie = io.BytesIO()
    img.save(sortie, format=fmt, **autres)
    return sortie.getvalue()


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP", "GIF"])
def test_le_fichier_ecrit_ne_dit_plus_ou_il_a_ete_pris(scene, disque_jetable, fmt):
    _, _, conseil, _, _ = scene
    recu = _photo_localisee(fmt)
    temoin = Image.open(io.BytesIO(recu))
    assert temoin.getexif().get_ifd(0x8825) or LIEU in recu, "le témoin porte un lieu"

    r = conseil.post(
        "/uploads/fichier", files={"file": (f"parking.{fmt}", recu, f"image/{fmt}".lower())}
    )
    assert r.status_code == 200, r.text
    ecrit = stockage().fichier_de_url(r.json()["url"]).read_bytes()
    image = Image.open(io.BytesIO(ecrit))
    assert image.format == "JPEG", "tout format est réencodé, aucun ne se garde tel quel"
    assert not dict(image.getexif())
    assert "xmp" not in image.info and "comment" not in image.info
    assert LIEU not in ecrit


def test_le_reencodage_ne_change_pas_l_image():
    """Les octets sont ceux que rendait le réencodage d'avant, pour une photo sans commentaire."""
    img = Image.effect_noise((60, 40), 80).convert("RGB")
    sans, avec = io.BytesIO(), io.BytesIO()
    img.save(sans, format="JPEG", dpi=(300, 300))
    img.save(avec, format="JPEG", dpi=(300, 300), comment=LIEU)
    attendu = io.BytesIO()
    Image.open(io.BytesIO(sans.getvalue())).convert("RGB").save(
        attendu, format="JPEG", quality=85, optimize=True
    )
    for recu in (sans, avec):
        assert images_moteur.reencoder(recu.getvalue(), 1600, 85) == attendu.getvalue()


# ── Le comptage ───────────────────────────────────────────────────────────────

#: Des noms comme en porte le volume : aucun ne doit paraître à la sortie.
NOM = "parking-de-quelquun"


@pytest.fixture
def volume(disque_jetable):
    """Deux dossiers, un fichier à la racine, un JPEG sous un autre nom, et du bruit."""
    localisee = _photo_localisee()
    propre = images_moteur.reencoder(localisee, 1600, 85)
    fichiers = {
        f"tickets/{NOM}-1.jpg": localisee,
        f"tickets/{NOM}-2.jpg": propre,
        f"prive/{NOM}.png": localisee,
        f"{NOM}-racine.JPEG": propre,
        f"prive/{NOM}.pdf": b"%PDF-1.7 " + LIEU,
        f"tickets/{NOM}-vide.jpg": b"",
    }
    for cle, octets in fichiers.items():
        stockage().ecrire(cle, octets)
    return disque_jetable


def test_le_compte_par_dossier_sans_nom_ni_contenu(volume, capsys):
    assert _principal([]) == 0
    sortie = capsys.readouterr()
    assert sortie.out.splitlines() == [
        f"{dossier} avec commentaire, 0 illisible(s)"
        for dossier in (
            "(racine) : 1 image(s), 0 avec métadonnées, 0 avec position, 0",
            "prive : 1 image(s), 1 avec métadonnées, 1 avec position, 1",
            "tickets : 2 image(s), 1 avec métadonnées, 1 avec position, 1",
            "TOTAL : 4 image(s), 2 avec métadonnées, 2 avec position, 2",
        )
    ]
    assert NOM not in sortie.out + sortie.err and LIEU.decode() not in sortie.out + sortie.err


def test_un_compte_qui_n_a_pas_pu_se_faire_n_est_pas_zero(volume, disque_jetable, capsys):
    stockage().ecrire(f"tickets/{NOM}-coupe.jpg", _photo_localisee()[:30])
    assert _principal([]) == 1
    sortie = capsys.readouterr()
    assert "TOTAL : 5 image(s), 2 avec métadonnées" in sortie.out
    assert sortie.out.endswith("1 illisible(s)\n")
    assert "PARTIEL" in sortie.err and NOM not in sortie.err
    assert _principal(["--appliquer"]) == 2, "aucune option : rien ne se corrige ici"


def _document(fmt: str, position: bool) -> bytes:
    """Une image comme en portait la bibliothèque : l'appareil, et le lieu ou pas."""
    img = Image.new("RGB", (40, 20), "white")
    exif = img.getexif()
    exif[271] = "AppareilInventé"
    gps = {1: "N", 2: (48.0, 51.0, 30.0), 3: "E", 4: (2.0, 21.0, 0.0)} if position else {0: b"2300"}
    exif.get_ifd(0x8825).update(gps)
    options: dict = {"exif": exif}
    if fmt == "TIFF":  # Pillow n'y recopie pas le répertoire GPS d'un EXIF : on le lui donne
        balises = TiffImagePlugin.ImageFileDirectory_v2()
        balises[271], balises[0x8825] = "AppareilInventé", gps
        options = {"tiffinfo": balises}
    sortie = io.BytesIO()
    img.save(sortie, format=fmt, **options)
    return sortie.getvalue()


@pytest.mark.parametrize("position", [True, False])
@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP", "TIFF", "AVIF"])
def test_chaque_format_de_document_se_compte(disque_jetable, fmt, position):
    """Un répertoire GPS sans coordonnées n'est pas une position."""
    stockage().ecrire(f"prive/{NOM}.x", _document(fmt, position))
    attendu = {"images": 1, "métadonnées": 1} | ({"position": 1} if position else {})
    assert compter() == {"prive": attendu}


def test_une_image_heic_se_compte(disque_jetable):
    """Celle d'un iPhone : le format le plus probable d'une photo versée comme document."""
    from pillow_heif import from_pillow

    img = Image.open(io.BytesIO(_document("JPEG", True)))
    sortie = io.BytesIO()
    from_pillow(img).save(sortie, exif=img.getexif().tobytes())
    stockage().ecrire(f"prive/{NOM}.heic", sortie.getvalue())
    assert compter() == {"prive": {"images": 1, "métadonnées": 1, "position": 1}}


@pytest.mark.parametrize(
    "octets,attendu",
    [
        (b"xmp exif:GPSLatitude=", True),
        (b"moov udta \xa9xyz +48.8", True),
        (b"II*\x00" + b"\xff" * 40, False),  # un répertoire hors du fichier
        (b"MM\x00*", False),
        (b"rien", False),
    ],
)
def test_une_position_se_lit_ou_qu_elle_soit(octets, attendu):
    assert dit_une_position(octets) is attendu


def test_un_fichier_forge_ne_retient_pas_la_commande():
    debut = time.monotonic()
    assert dit_une_position(b"II*\x00\x00\x00\x00\x00" * 1_000_000) is False
    assert time.monotonic() - debut < 5


def test_une_image_qui_ment_sur_son_nom_n_est_pas_dite_propre(disque_jetable, capsys):
    """Un `.jpg` qui n'en est pas un, un HEIC coupé : illisibles, jamais zéro."""
    stockage().ecrire(f"prive/{NOM}.jpg", b"<html>une page</html>")
    stockage().ecrire(f"prive/{NOM}.heic", b"\x00\x00\x00\x18ftypheic")
    assert _principal([]) == 1
    sortie = capsys.readouterr()
    assert "prive : 2 image(s), 0 avec métadonnées" in sortie.out
    assert "2 illisible(s)" in sortie.out and "PARTIEL" in sortie.err


def test_un_volume_vide_est_inconnu(disque_jetable, capsys):
    assert _principal([]) == 1
    assert "INCONNU" in capsys.readouterr().err


ECRITURE = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_gestes: list[str] | None = None


def _ecoute(evenement: str, arguments: tuple) -> None:
    """Ce que Python demande au système : une ouverture en écriture, un geste de fichier, une
    connexion. Un crochet d'audit ne se retire pas : il dort hors de ce test."""
    if _gestes is None:
        return
    if evenement == "open":
        if (arguments[2] or 0) & ECRITURE:
            _gestes.append(evenement)
    elif evenement.split(".")[0] in {"os", "shutil", "socket", "subprocess", "sqlite3"}:
        if evenement not in {"os.listdir", "os.scandir"}:
            _gestes.append(evenement)


def test_la_commande_ne_fait_que_lire(volume, monkeypatch):
    """🔴 Elle se joue en production : aucune écriture, aucune connexion, rien n'a bougé."""

    def etat():
        return {
            f: (f.read_bytes(), f.stat().st_mtime_ns, f.stat().st_mode)
            for f in volume.rglob("*")
            if f.is_file()
        }

    avant = etat()
    sys.addaudithook(_ecoute)
    monkeypatch.setitem(globals(), "_gestes", [])
    compter()
    assert _gestes == []
    (volume / "temoin").write_bytes(b"")  # cas zéro : le crochet voit bien une écriture
    assert _gestes == ["open"]
    monkeypatch.setitem(globals(), "_gestes", None)
    (volume / "temoin").unlink()
    assert etat() == avant


@pytest.mark.parametrize(
    "segments,attendu",
    [
        (b"\xff\xfe\x00\x04ab", True),
        (b"\xff\xe0\x00\x04ab\xff\xff\xfe\x00\x02", True),  # remplissage avant le marqueur
        (b"\xff\x01\xff\xfe\x00\x02", True),  # un marqueur sans longueur
        (b"\xff\xda\x00\x02\xff\xfe", False),  # après le début de l'image : hors de portée
        (b"\xff\xe1\x00\x06\xff\xfeab\xff\xda", False),  # un FF FE DANS un autre segment
        (b"\xff\xe0\x00\x00", None),
        (b"\xff\xd9", None),
        (b"ab", None),
        (b"", None),
    ],
)
def test_l_en_tete_se_lit_segment_par_segment(segments, attendu):
    assert porte_un_commentaire(io.BytesIO(b"\xff\xd8" + segments)) is attendu


def test_un_dossier_illisible_rend_le_compte_partiel(volume, capsys):
    """`rglob` saute un dossier interdit sans un mot : le compte passerait pour complet."""
    ferme = volume / "prive"
    ferme.chmod(0)
    try:
        assert _principal([]) == 1
    finally:
        ferme.chmod(0o700)
    sortie = capsys.readouterr()
    assert "TOTAL : 3 image(s), 1 avec métadonnées" in sortie.out and "PARTIEL" in sortie.err


def test_un_fichier_efface_pendant_le_comptage_ne_dit_pas_son_nom(volume, monkeypatch, capsys):
    def parcours(_racine, _dossiers):
        raise FileNotFoundError(2, "No such file or directory", f"/app/uploads/tickets/{NOM}.jpg")
        yield

    monkeypatch.setattr(commentaires_photos, "fichiers_du_volume", parcours)
    assert _principal([]) == 1
    sortie = capsys.readouterr()
    assert "INCONNU" in sortie.err and NOM not in sortie.out + sortie.err
