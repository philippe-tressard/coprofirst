"""Les conteneurs en suite de blocs (JPEG, PNG, WebP, GIF) : on recopie ceux qu'on garde."""

from __future__ import annotations

import re
import struct
import zlib

from app.utils.images_metadonnees.exif import ImageNonLue, exif_neuf, orientation_dite

#: Après une donnée compressée, le prochain marqueur : ni octet échappé, ni reprise.
_MARQUEUR = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")
#: Les segments d'application qui servent à l'affichage : JFIF, profil de couleurs, et le
#: marqueur Adobe, sans lequel une image en quatre encres s'affiche en négatif.
_APP_GARDES = {0xE0: b"JFIF\x00", 0xE2: b"ICC_PROFILE\x00", 0xEE: b"Adobe"}


def jpeg(data: bytes) -> bytes:
    garde, i, exif_lu = [data[:2]], 2, False
    while True:
        if data[i] != 0xFF:
            raise ImageNonLue("JPEG")
        while data[i + 1] == 0xFF:  # remplissage
            i += 1
        marqueur = data[i + 1]
        if marqueur == 0xD9:
            return b"".join([*garde, b"\xff\xd9"])
        fin = i + 2 + struct.unpack_from(">H", data, i + 2)[0]
        if fin < i + 4 or fin > len(data):
            raise ImageNonLue("JPEG")
        if marqueur == 0xDA:
            suite = _MARQUEUR.search(data, fin)
            if suite is None:  # tronquée : elle s'affiche en partie, comme avant
                return b"".join([*garde, data[i:]])
            fin = suite.start()
        corps = data[i + 4 : fin]
        if marqueur == 0xE1:
            if corps.startswith(b"Exif\x00\x00") and not exif_lu:
                exif_lu = True
                if orientation := orientation_dite(corps):
                    exif = b"Exif\x00\x00" + exif_neuf(orientation)
                    garde.append(b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif)
        elif not (0xE0 <= marqueur <= 0xEF or marqueur == 0xFE) or (
            marqueur in _APP_GARDES and corps.startswith(_APP_GARDES[marqueur])
        ):
            garde.append(data[i:fin])
        i = fin


#: Les blocs facultatifs d'un PNG qui changent son affichage. Un bloc critique (initiale
#: majuscule) se garde toujours.
_PNG_GARDES = frozenset(
    b"tRNS gAMA cHRM sRGB iCCP cICP mDCV cLLI sBIT bKGD hIST pHYs sPLT acTL fcTL fdAT".split()
)


def png(data: bytes) -> bytes:
    garde, i = [data[:8]], 8
    while True:
        longueur, genre = struct.unpack_from(">I4s", data, i)
        fin = i + 12 + longueur
        if fin > len(data):
            if genre != b"IDAT":
                raise ImageNonLue("PNG")
            return b"".join([*garde, data[i:]])  # tronquée : affichée en partie, comme avant
        if genre == b"eXIf":
            if orientation := orientation_dite(data[i + 8 : fin - 4]):
                bloc = genre + exif_neuf(orientation)
                garde.append(
                    struct.pack(">I", len(bloc) - 4) + bloc + struct.pack(">I", zlib.crc32(bloc))
                )
        elif genre[:1].isupper() or genre in _PNG_GARDES:
            garde.append(data[i:fin])
        if genre == b"IEND":
            return b"".join(garde)
        i = fin


_WEBP_IMAGE = frozenset({b"VP8 ", b"VP8L", b"ALPH", b"ANMF"})
_WEBP_GARDES = _WEBP_IMAGE | {b"VP8X", b"ANIM", b"ICCP"}
_WEBP_A_EXIF, _WEBP_A_XMP = 0x08, 0x04


def webp(data: bytes) -> bytes:
    if data[8:12] != b"WEBP":
        raise ImageNonLue("WebP")
    limite = min(len(data), 8 + struct.unpack_from("<I", data, 4)[0])
    garde, i, orientation = [], 12, None
    while i + 8 <= limite:
        genre, longueur = struct.unpack_from("<4sI", data, i)
        fin = i + 8 + longueur
        if fin > limite and genre not in _WEBP_IMAGE:
            raise ImageNonLue("WebP")
        if genre == b"EXIF":
            orientation = orientation or orientation_dite(data[i + 8 : fin])
        elif genre in _WEBP_GARDES:
            garde.append(bytearray(data[i : min(fin, limite)]))
            if longueur % 2 and fin <= limite:
                garde[-1] += b"\x00"
        i = fin + longueur % 2
    if not garde:
        raise ImageNonLue("WebP")
    if garde[0][:4] == b"VP8X":
        garde[0][8] &= ~(_WEBP_A_EXIF | _WEBP_A_XMP)
        if orientation:
            exif = exif_neuf(orientation)
            garde[0][8] |= _WEBP_A_EXIF
            garde.append(bytearray(b"EXIF" + struct.pack("<I", len(exif)) + exif))
    corps = b"WEBP" + b"".join(garde)
    return b"RIFF" + struct.pack("<I", len(corps)) + corps


#: Les extensions d'application d'un GIF qui servent à l'affichage : la boucle, le profil.
_GIF_APPLICATIONS = frozenset({b"NETSCAPE2.0", b"ANIMEXTS1.0", b"ICCRGBG1012"})
_GIF_TEXTE, _GIF_REGLAGE, _GIF_APPLICATION = 0x01, 0xF9, 0xFF


def gif(data: bytes) -> bytes:
    def palette(drapeaux: int) -> int:
        return 3 << ((drapeaux & 7) + 1) if drapeaux & 0x80 else 0

    i = 13 + palette(data[10])
    garde = [data[:i]]
    while data[i] != 0x3B:
        image = data[i] == 0x2C
        if not image and data[i] != 0x21:
            raise ImageNonLue("GIF")
        fin = i + 11 + palette(data[i + 9]) if image else i + 2
        while fin < len(data) and data[fin]:
            fin += 1 + data[fin]
        fin += 1
        if fin > len(data):
            if not image:
                raise ImageNonLue("GIF")
            return b"".join([*garde, data[i:]])  # tronquée : affichée en partie, comme avant
        if (
            image
            or data[i + 1] in (_GIF_TEXTE, _GIF_REGLAGE)
            or (data[i + 1] == _GIF_APPLICATION and data[i + 3 : i + 14] in _GIF_APPLICATIONS)
        ):
            garde.append(data[i:fin])
        i = fin
        if i == len(data):  # sans marque de fin : bien des lecteurs l'acceptent
            return b"".join(garde)
    return b"".join([*garde, b"\x3b"])
