"""Les pixels d'une image se comptent dans son en-tête, avant de la décoder."""

from __future__ import annotations

import io

import pytest
from fastapi import HTTPException
from PIL import Image

from app.utils import images, images_moteur


@pytest.fixture
def plafond_bas(monkeypatch):
    """Le vrai plafond demanderait une image de 120 millions de pixels : on l'abaisse, dans CE
    process, où l'on appelle le moteur directement."""
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 5_000)


def _image(cote: int, format_: str = "PNG") -> bytes:
    sortie = io.BytesIO()
    Image.new("RGB", (cote, cote), (90, 30, 30)).save(sortie, format=format_)
    return sortie.getvalue()


def test_le_reglage_de_pillow_vient_du_plafond():
    assert images_moteur.Image.MAX_IMAGE_PIXELS * 2 == images.PIXELS_MAX
    assert images.PIXELS_MAX > 12_000 * 9_000, "une photo de téléphone de 108 Mpx passe"


@pytest.mark.parametrize("format_", ["PNG", "JPEG", "WEBP"])
def test_au_dela_l_image_n_est_pas_decodee(plafond_bas, monkeypatch, format_):
    assert images_moteur.reencoder(_image(99, format_), 50, 80)[:3] == b"\xff\xd8\xff"
    from PIL import ImageFile

    def charger(_self):
        raise AssertionError("les pixels ont été décodés")

    monkeypatch.setattr(ImageFile.ImageFile, "load", charger)
    assert images_moteur.reencoder(_image(101, format_), 50, 80) == images.TROP_GRANDE


def test_les_autres_gestes_la_tiennent_pour_illisible(plafond_bas):
    trop = _image(101)
    assert images_moteur.carres(trop, (16,)) is None
    assert images_moteur.mesurer((trop,)) == [None]
    assert images_moteur.reduire(trop, 10, ((50, 60),)) == trop


def test_le_refus_dit_quoi_faire(monkeypatch):
    monkeypatch.setattr(images, "_isole", lambda *_a, **_k: images.TROP_GRANDE)
    with pytest.raises(HTTPException) as refus:
        images.enregistrer_image_recue(_image(20), "photo.png", "image/png", "fichiers")
    assert (refus.value.status_code, refus.value.detail) == (400, images.IMAGE_TROP_GRANDE)


def test_un_grand_jpeg_se_decode_reduit_et_droit():
    """Assez grand pour se décoder à la moitié sans rien perdre du résultat ; il reste droit."""
    sortie = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6  # à tourner d'un quart de tour
    Image.new("RGB", (1600, 800), (90, 30, 30)).save(sortie, format="JPEG", exif=exif)
    ouverte = images_moteur._ouvrir_reduite(sortie.getvalue(), 200)
    assert ouverte.size == (400, 800)
    rendue = Image.open(io.BytesIO(images_moteur.reencoder(sortie.getvalue(), 200, 80)))
    assert rendue.size == (100, 200)


def test_une_file_pleine_ne_dit_pas_que_l_image_est_illisible(monkeypatch):
    """Le refus de la file traverse la porte des images tel quel : 429, jamais « illisible »."""
    from app.utils import tours

    monkeypatch.setattr(tours, "PREMIERES_MAX", 0)
    for geste in (
        lambda: images.reencoder_jpeg(_image(20)),
        lambda: images.dimensions([_image(20)]),
        lambda: images.carres_png(_image(20), (16,)),
    ):
        with tours.visite("192.0.2.7", None), pytest.raises(HTTPException) as refus:
            geste()
        assert refus.value.status_code == 429
