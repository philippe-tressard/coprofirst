"""Une image versée comme document ne garde que ce qui l'affiche.

1. **Rien n'est réencodé** : les pixels sont identiques, l'orientation et le profil de
   couleurs aussi, dans chaque format accepté.
2. **Le reste part** : aucun octet des renseignements joints ne subsiste dans le fichier.
3. **Un versement ne se perd jamais** : une image que le nettoyage ne sait pas lire est gardée
   telle que reçue, avec une ligne au journal qui ne la nomme pas. Un PDF n'est jamais touché.

Les images sont fabriquées, les renseignements inventés (dépôt public).
"""

from __future__ import annotations

import io
import logging
import struct
import time
from pathlib import Path

import pytest
from PIL import Image, ImageCms, ImageOps
from pillow_heif import register_heif_opener
from starlette.datastructures import Headers, UploadFile

from app.utils.fichiers import FAMILLES, enregistrer_televersement
from app.utils.images import sans_metadonnees
from app.utils.images_metadonnees import ImageNonLue, nettoyer
from app.utils.stockage import stockage
from tests.aides_durees import CROISSANCE_ADMISE, croissance

register_heif_opener()

#: Ce que chaque voie de renseignement porte : introuvable après le nettoyage.
MARQUE = b"RenseignementInvente"
PROFIL = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
XMP = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><a b="' + MARQUE + b'"/></x:xmpmeta>'
TYPE_PAR_FORMAT = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "TIFF": "image/tiff",
    "AVIF": "image/avif",
}


def _dessin(taille=(48, 32)) -> Image.Image:
    """Asymétrique : une rotation ou un miroir se voit."""
    img = Image.effect_noise(taille, 60).convert("RGB")
    img.paste((220, 20, 20), (0, 0, 12, 8))
    return img


def _exif(orientation: int | None) -> Image.Exif:
    exif = Image.Exif()
    exif[271] = MARQUE.decode()
    exif.get_ifd(0x8825).update({1: "N", 2: (48.0, 51.0, 30.0), 29: MARQUE.decode()})
    exif.get_ifd(0x8769)[37500] = MARQUE  # la note du fabricant
    if orientation:
        exif[274] = orientation
    return exif


def _image(fmt: str, orientation: int | None = None) -> bytes:
    options: dict = {"exif": _exif(orientation), "icc_profile": PROFIL}
    if fmt in {"JPEG", "WEBP", "AVIF"}:
        options["xmp"] = XMP
    if fmt == "JPEG":
        options["comment"] = MARQUE
    if fmt == "PNG":
        from PIL.PngImagePlugin import PngInfo

        textes = PngInfo()
        textes.add_text("Comment", MARQUE.decode())
        textes.add_itxt("XML:com.adobe.xmp", XMP.decode())
        options["pnginfo"] = textes
    if fmt == "TIFF":
        options["tiffinfo"] = {270: MARQUE.decode(), 700: XMP}
    sortie = io.BytesIO()
    _dessin().save(sortie, format=fmt, **options)
    return sortie.getvalue()


def _vue(octets: bytes) -> tuple[tuple[int, int], bytes]:
    """Ce qu'on voit : l'image redressée selon son orientation."""
    img = Image.open(io.BytesIO(octets))
    img = (ImageOps.exif_transpose(img) or img).convert("RGBA")
    return img.size, img.tobytes()


def _brut(octets: bytes) -> bytes:
    return Image.open(io.BytesIO(octets)).tobytes()


@pytest.mark.parametrize("orientation", [None, 1, 3, 6, 8])
@pytest.mark.parametrize("fmt", sorted(TYPE_PAR_FORMAT))
def test_seul_ce_qui_affiche_l_image_reste(fmt, orientation):
    recu = _image(fmt, orientation)
    assert MARQUE in recu, "le témoin porte un renseignement"
    propre = nettoyer(recu)

    assert MARQUE not in propre
    assert _brut(propre) == _brut(recu), "aucun pixel réencodé"
    assert _vue(propre) == _vue(recu), "l'affichage ne tourne pas"
    apres = Image.open(io.BytesIO(propre))
    assert apres.info.get("icc_profile") == PROFIL
    exif = apres.getexif()
    assert not exif.get_ifd(0x8825) and not exif.get_ifd(0x8769) and 271 not in exif
    assert nettoyer(propre) == propre, "un second passage ne change plus rien"


def test_la_donnee_compressee_du_jpeg_est_gardee_a_l_octet():
    recu = _image("JPEG", 6)
    debut = recu.index(b"\xff\xdb")  # les tables de quantification, puis l'image
    assert nettoyer(recu).endswith(
        recu[debut:].replace(b"\xff\xfe" + struct.pack(">H", len(MARQUE) + 2) + MARQUE, b"")
    )


def test_un_jpeg_progressif_et_ce_qui_suit_l_image():
    """Une photo « animée » de téléphone porte une vidéo après l'image, avec son lieu."""
    sortie = io.BytesIO()
    _dessin((200, 120)).save(sortie, format="JPEG", progressive=True, exif=_exif(6))
    propre = nettoyer(sortie.getvalue() + b"ftypmp42" + MARQUE)
    assert propre.endswith(b"\xff\xd9") and MARQUE not in propre
    assert _vue(propre) == _vue(sortie.getvalue())


def test_un_jpeg_quadri_garde_ses_couleurs():
    """Le marqueur Adobe dit que les encres sont inversées : sans lui, l'image est en négatif."""
    sortie = io.BytesIO()
    _dessin().convert("CMYK").save(sortie, format="JPEG", comment=MARQUE)
    assert b"Adobe" in sortie.getvalue()
    propre = nettoyer(sortie.getvalue())
    assert MARQUE not in propre and _vue(propre) == _vue(sortie.getvalue())


def test_un_jpeg_tronque_reste_ce_qu_il_etait():
    recu = _image("JPEG")
    coupe = recu[: len(recu) - 40]
    propre = nettoyer(coupe)
    assert MARQUE not in propre and coupe.endswith(propre[-200:])


@pytest.mark.parametrize("fmt", ["GIF", "WEBP", "PNG"])
def test_une_animation_reste_animee(fmt):
    images = [_dessin().convert("P" if fmt == "GIF" else "RGB") for _ in range(3)]
    sortie = io.BytesIO()
    options = {"comment": MARQUE} if fmt == "GIF" else {"exif": _exif(None)}
    images[0].save(
        sortie, format=fmt, save_all=True, append_images=images[1:], duration=80, loop=0, **options
    )
    recu = sortie.getvalue()
    propre = nettoyer(recu)
    assert MARQUE in recu and MARQUE not in propre
    avant, apres = Image.open(io.BytesIO(recu)), Image.open(io.BytesIO(propre))
    assert apres.n_frames == avant.n_frames == 3 and apres.info.get("loop") == 0
    for rang in range(3):
        avant.seek(rang)
        apres.seek(rang)
        assert apres.convert("RGB").tobytes() == avant.convert("RGB").tobytes()


def test_un_tiff_de_plusieurs_pages():
    pages = [_dessin() for _ in range(3)]
    sortie = io.BytesIO()
    pages[0].save(
        sortie,
        format="TIFF",
        save_all=True,
        append_images=pages[1:],
        compression="tiff_lzw",
        tiffinfo={270: MARQUE.decode(), 315: MARQUE.decode()},
    )
    propre = nettoyer(sortie.getvalue())
    assert MARQUE in sortie.getvalue() and MARQUE not in propre
    lu = Image.open(io.BytesIO(propre))
    assert lu.n_frames == 3
    for rang, page in enumerate(pages):
        lu.seek(rang)
        assert lu.convert("RGB").tobytes() == page.tobytes()


# ── HEIC : aucun encodeur dans l'image de l'API, le conteneur se fabrique ─────


def _boite(genre: bytes, contenu: bytes) -> bytes:
    return struct.pack(">I", len(contenu) + 8) + genre + contenu


def _heic(exif: bytes, xmp: bytes, dans_idat: bool = False) -> bytes:
    """Une image factice, son EXIF et son XMP, dans un conteneur HEIF minimal."""
    contenus = [b"IMAGE" * 9, b"\x00\x00\x00\x00" + exif, xmp]
    entetes = b"".join(
        _boite(b"infe", b"\x02\x00\x00\x00" + struct.pack(">HH", n, 0) + genre)
        for n, genre in (
            (1, b"hvc1\x00"),
            (2, b"Exif\x00"),
            (3, b"mime\x00application/rdf+xml\x00"),
        )
    )
    iinf = _boite(b"iinf", b"\x00" * 4 + struct.pack(">H", 3) + entetes)
    ftyp = _boite(b"ftyp", b"heic\x00\x00\x00\x00mif1heic")

    def meta(base: int) -> bytes:
        lignes, position = b"", base
        for n, contenu in enumerate(contenus, 1):
            lignes += struct.pack(">HHHHII", n, int(dans_idat), 0, 1, position, len(contenu))
            position += len(contenu)
        iloc = _boite(b"iloc", b"\x01\x00\x00\x00\x44\x00" + struct.pack(">H", 3) + lignes)
        idat = _boite(b"idat", b"".join(contenus)) if dans_idat else b""
        return _boite(b"meta", b"\x00" * 4 + iinf + iloc + idat)

    if dans_idat:
        return ftyp + meta(0)
    return ftyp + meta(len(ftyp) + len(meta(0)) + 8) + _boite(b"mdat", b"".join(contenus))


@pytest.mark.parametrize("dans_idat", [False, True])
def test_un_heic_garde_sa_place_et_son_image(dans_idat):
    recu = _heic(_exif(6).tobytes().removeprefix(b"Exif\x00\x00"), XMP, dans_idat)
    assert recu.count(MARQUE) >= 2
    propre = nettoyer(recu)
    assert len(propre) == len(recu) and MARQUE not in propre
    assert b"IMAGE" * 9 in propre, "l'image n'a pas bougé"
    debut = propre.index(b"MM\x00*")
    exif = Image.Exif()
    exif.load(b"Exif\x00\x00" + propre[debut:])
    assert dict(exif) == {274: 6}


def test_un_vrai_heic_s_affiche_a_l_identique():
    recu = (Path(__file__).parent / "donnees" / "photo.heic").read_bytes()
    assert _vue(nettoyer(recu)) == _vue(recu)


# ── Un versement ne se perd jamais ────────────────────────────────────────────


def _verser(octets: bytes, type_mime: str, nom: str) -> bytes:
    recu = UploadFile(
        io.BytesIO(octets), filename=nom, headers=Headers({"content-type": type_mime})
    )
    return stockage().chemin(enregistrer_televersement(recu, nom)).read_bytes()


@pytest.mark.parametrize("fmt", sorted(TYPE_PAR_FORMAT))
def test_le_versement_nettoie(disque_jetable, fmt):
    recu = _image(fmt, 6)
    ecrit = _verser(recu, TYPE_PAR_FORMAT[fmt], f"plan.{fmt.lower()}")
    assert MARQUE not in ecrit and _vue(ecrit) == _vue(recu)


def test_un_type_que_le_poste_ignore_se_nettoie_aussi(disque_jetable):
    assert MARQUE not in _verser(_image("JPEG"), "application/octet-stream", "plan.jpg")


def test_un_document_n_est_pas_touche(disque_jetable):
    pdf = b"%PDF-1.4\n" + MARQUE + _image("JPEG") + b"\n%%EOF\n"
    assert _verser(pdf, "application/pdf", "pv.pdf") == pdf


#: Un nom de fichier porte souvent celui d'une personne : jamais au journal.
NOM = "piece-de-quelquun"


@pytest.mark.parametrize(
    "octets,type_mime",
    [
        (b"\xff\xd8\xff\xe1\x00", "image/jpeg"),
        (b"\x89PNG\r\n\x1a\n\x00\x00", "image/png"),
        (b"RIFF\x00\x00", "image/webp"),
        (b"GIF89a", "image/gif"),
        (b"II*\x00\xff\xff\xff\x7f", "image/tiff"),
        (b"\x00\x00\x00\x18ftypheic" + b"\x00" * 20, "image/heic"),
    ],
)
def test_une_image_illisible_se_verse_comme_avant(disque_jetable, caplog, octets, type_mime):
    with caplog.at_level(logging.WARNING):
        assert _verser(octets, type_mime, f"{NOM}{FAMILLES['image'].types[type_mime]}") == octets
    (ligne,) = [r.getMessage() for r in caplog.records if "gardée telle que reçue" in r.message]
    assert NOM not in ligne


def test_un_bitmap_n_a_rien_a_retirer(caplog):
    sortie = io.BytesIO()
    _dessin().save(sortie, format="BMP")
    assert sans_metadonnees(sortie.getvalue()) == sortie.getvalue()
    assert not caplog.records


def test_aucune_coupure_ne_plante_ni_ne_s_eternise():
    """Chaque image, coupée partout et brouillée : un résultat ou `ImageNonLue`, jamais autre chose."""
    debut = time.monotonic()
    exemples = [_image(f, 6) for f in TYPE_PAR_FORMAT] + [_heic(b"MM\x00*", XMP)]
    for recu in exemples:
        for rang in range(0, len(recu), 7):
            for octets in (recu[:rang], recu[:rang] + b"\xff" * 4 + recu[rang + 4 :]):
                try:
                    nettoyer(octets)
                except ImageNonLue:
                    pass
    assert time.monotonic() - debut < 30


def test_un_tiff_qui_se_mord_la_queue():
    """Des répertoires qui se renvoient l'un à l'autre, et des milliers d'entrées superposées."""
    boucle = b"II*\x00" + struct.pack("<IHI", 8, 0, 8)
    assert nettoyer(boucle) == boucle
    repertoires = b"".join(struct.pack("<H", 60000) for _ in range(400_000))
    debut = time.monotonic()
    with pytest.raises(ImageNonLue):
        nettoyer(b"II*\x00" + struct.pack("<I", 8) + repertoires)
    assert time.monotonic() - debut < 5


def test_un_heic_aux_tailles_nulles_ne_boucle_pas():
    """Des morceaux qui se lisent sans avancer : 65 535 tours par élément, sans fin utile."""
    infe = _boite(b"infe", b"\x02\x00\x00\x00" + struct.pack(">HH", 1, 0) + b"Exif\x00")
    iinf = _boite(b"iinf", b"\x00" * 4 + struct.pack(">H", 1) + infe)

    def refuser(tours: int) -> None:
        elements = struct.pack(">HHHH", 9, 0, 0, tours) * 50
        iloc = _boite(b"iloc", b"\x01\x00\x00\x00\x00\x00" + struct.pack(">H", 50) + elements)
        with pytest.raises(ImageNonLue):
            nettoyer(_boite(b"ftyp", b"heic") + _boite(b"meta", b"\x00" * 4 + iinf + iloc))

    #  Seize fois plus de tours annoncés, le même refus au même prix : ils ne se jouent pas.
    assert croissance(refuser, 0x0FFF, 0xFFFF) < CROISSANCE_ADMISE


def test_un_tiff_ne_deplie_pas_des_millions_de_positions():
    n = 1_000_000
    entree = struct.pack("<HHII", 330, 4, n, 26)
    positions = struct.pack(f"<{n}I", *range(26 + 4 * n, 26 + 6 * n, 2))
    forge = b"II*\x00" + struct.pack("<IH", 8, 1) + entree + b"\x00" * 4 + positions
    with pytest.raises(ImageNonLue):
        nettoyer(forge + b"\x00" * (2 * n + 6))


def test_une_sequence_ne_garde_que_ses_images():
    """Une rafale range ses renseignements dans `moov` et dans chaque piste."""
    renseignement = _boite(b"udta", MARQUE) + _boite(b"uuid", MARQUE) + _boite(b"meta", MARQUE)
    piste = _boite(b"trak", _boite(b"tkhd", b"PISTE") + renseignement)
    moov = _boite(b"moov", _boite(b"mvhd", b"FILM") + piste + renseignement)
    recu = _heic(b"MM\x00*", XMP) + moov
    propre = nettoyer(recu)
    assert len(propre) == len(recu) and MARQUE not in propre
    assert b"mvhdFILM" in propre and b"tkhdPISTE" in propre


def test_une_vraie_sequence_reste_animee():
    images = [_dessin((64, 64)) for _ in range(3)]
    sortie = io.BytesIO()
    #  Sans EXIF ni XMP : l'encodeur de Pillow 13.0.0 plante quand une rafale en porte.
    images[0].save(sortie, format="AVIF", save_all=True, append_images=images[1:])
    recu = sortie.getvalue()
    propre = nettoyer(recu)
    assert b"moov" in recu
    avant, apres = Image.open(io.BytesIO(recu)), Image.open(io.BytesIO(propre))
    assert apres.n_frames == avant.n_frames == 3
    for rang in range(3):
        avant.seek(rang)
        apres.seek(rang)
        assert apres.tobytes() == avant.tobytes()
