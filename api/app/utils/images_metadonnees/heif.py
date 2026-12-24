"""HEIF et AVIF s'indexent par position : on y écrit sur place, à taille constante."""

from __future__ import annotations

import struct

from app.utils.images_metadonnees.exif import ImageNonLue, exif_neuf, orientation_dite

#: Les boîtes de premier niveau d'un HEIF ou d'un AVIF ; une autre (vidéo jointe, bloc d'un
#: fabricant) devient une boîte vide de même taille.
_HEIF_GARDEES = frozenset({b"ftyp", b"meta", b"mdat", b"idat", b"free", b"skip"})
_XMP_VIDE = b'<x:xmpmeta xmlns:x="adobe:ns:meta/"/>'


def _boites(data: bytes, debut: int, fin: int):
    """`(genre, début, début du contenu, fin)` de chaque boîte entre deux positions."""
    while debut < fin:
        taille, genre = struct.unpack_from(">I4s", data, debut)
        contenu = debut + 8
        if taille == 1:
            (taille,) = struct.unpack_from(">Q", data, contenu)
            contenu += 8
        elif taille == 0:
            taille = fin - debut
        if debut + taille > fin or contenu > debut + taille:
            raise ImageNonLue("HEIF")
        yield genre, debut, contenu, debut + taille
        debut += taille


class _Lecteur:
    """Des entiers de tailles variables, l'un après l'autre."""

    def __init__(self, data: bytes, position: int):
        self.data, self.position = data, position

    def entier(self, taille: int) -> int:
        self.position += taille
        if self.position > len(self.data):
            raise ImageNonLue("HEIF")
        return int.from_bytes(self.data[self.position - taille : self.position], "big")


def _heif_renseignements(data: bytes, debut: int, fin: int) -> dict[int, bytes]:
    """Les éléments de `iinf` qui ne sont pas des images : `{numéro: genre}`."""
    lecteur = _Lecteur(data, debut)
    version = lecteur.entier(4) >> 24
    lecteur.entier(4 if version else 2)
    trouves = {}
    for genre, _debut, contenu, _fin in _boites(data, lecteur.position, fin):
        lecteur = _Lecteur(data, contenu)
        version = lecteur.entier(4) >> 24
        if genre != b"infe" or version < 2:
            raise ImageNonLue("HEIF")
        numero = lecteur.entier(2 if version == 2 else 4)
        lecteur.entier(2)
        element = data[lecteur.position : lecteur.position + 4]
        if element in (b"Exif", b"mime"):
            trouves[numero] = element
    return trouves


def _heif_places(data: bytes, debut: int, idat: int | None, numeros) -> dict[int, list]:
    """Où `iloc` range chacun des `numeros` : `{numéro: [(début, fin), …]}`."""
    lecteur = _Lecteur(data, debut)
    version = lecteur.entier(4) >> 24
    tailles = lecteur.entier(2)
    t_position, t_longueur, t_base, t_index = (tailles >> d & 0xF for d in (12, 8, 4, 0))
    if not t_longueur:  # des morceaux sans longueur se liraient sans avancer, sans fin
        raise ImageNonLue("HEIF")
    places = {}
    for _ in range(lecteur.entier(2 if version < 2 else 4)):
        numero = lecteur.entier(2 if version < 2 else 4)
        methode = lecteur.entier(2) & 0xF if version else 0
        ailleurs = lecteur.entier(2)
        base = lecteur.entier(t_base)
        morceaux = []
        for _ in range(lecteur.entier(2)):
            lecteur.entier(t_index if version else 0)
            position, longueur = lecteur.entier(t_position), lecteur.entier(t_longueur)
            morceaux.append((base + position, longueur))
        if numero not in numeros:
            continue
        origine = {0: 0, 1: idat}.get(methode)
        if ailleurs or origine is None:
            raise ImageNonLue("HEIF")
        places[numero] = [(origine + p, origine + p + n) for p, n in morceaux]
        if any(d == f or f > len(data) for d, f in places[numero]):
            raise ImageNonLue("HEIF")
    return places


def _heif_vider(propre: bytearray, debut: int, contenu: int, fin: int) -> None:
    propre[debut + 4 : debut + 8] = b"free"
    propre[contenu:fin] = bytes(fin - contenu)


def _heif_sequence(data: bytes, propre: bytearray, debut: int, fin: int) -> None:
    """Une rafale range ses renseignements dans `moov`, et dans chacune de ses pistes."""
    for genre, d, contenu, f in _boites(data, debut, fin):
        if genre in (b"udta", b"meta", b"uuid"):
            _heif_vider(propre, d, contenu, f)
        elif genre == b"trak":
            _heif_sequence(data, propre, contenu, f)


def heif(data: bytes) -> bytes:
    propre, metas, touches = bytearray(data), [], 0
    for genre, debut, contenu, fin in _boites(data, 0, len(data)):
        if genre == b"meta":
            metas.append({g: (c, f) for g, _d, c, f in _boites(data, contenu + 4, fin)})
        elif genre == b"moov":
            _heif_sequence(data, propre, contenu, fin)
        elif genre not in _HEIF_GARDEES:
            _heif_vider(propre, debut, contenu, fin)
    if not metas:
        raise ImageNonLue("HEIF")
    for boites in metas:
        if b"iinf" not in boites:
            continue
        elements = _heif_renseignements(data, *boites[b"iinf"])
        if not elements:
            continue
        if b"iloc" not in boites:
            raise ImageNonLue("HEIF")
        idat = boites[b"idat"][0] if b"idat" in boites else None
        places = _heif_places(data, boites[b"iloc"][0], idat, elements)
        for numero, morceaux in places.items():
            longueur = sum(f - d for d, f in morceaux)
            touches += longueur
            if touches > len(data):  # des éléments superposés
                raise ImageNonLue("HEIF")
            if elements[numero] == b"Exif":
                recu = b"".join(data[d:f] for d, f in morceaux)
                saut = 4 + int.from_bytes(recu[:4], "big")
                neuf = b"\x00" * 4 + exif_neuf(orientation_dite(recu[saut:]))
                neuf = neuf if len(neuf) <= longueur else b""
                neuf = neuf.ljust(longueur, b"\x00")
            else:
                neuf = _XMP_VIDE if len(_XMP_VIDE) <= longueur else b""
                neuf = neuf.ljust(longueur)
            for d, f in morceaux:
                propre[d:f], neuf = neuf[: f - d], neuf[f - d :]
    return bytes(propre)
