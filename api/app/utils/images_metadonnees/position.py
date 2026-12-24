"""Une image dit-elle où elle a été prise ? — pour COMPTER, jamais pour nettoyer.

Le nettoyage n'en a pas besoin : il retire tout ce qui n'affiche pas l'image. Le comptage
des images déjà stockées, lui, doit dire combien portent un lieu.

On cherche des coordonnées, où qu'elles soient dans le fichier et quel que soit son format :
le répertoire GPS d'un EXIF — chaque EXIF commence par l'en-tête d'un TIFF —, celles d'un
XMP, et celles d'une vidéo jointe à une photo animée.

**Limite** : des coordonnées rangées dans un bloc compressé (texte d'un PNG) ou dites en
toutes lettres dans un commentaire ne se voient pas. Le compte est un minimum ; l'image, elle,
compte toujours parmi celles qui portent des métadonnées.
"""

from __future__ import annotations

import re
import struct
from itertools import islice

_EN_TETE = re.compile(rb"II\*\x00|MM\x00\*")
_COORDONNEES_ECRITES = (b"GPSLatitude", b"\xa9xyz", b"location.ISO6709")
_GPS, _LATITUDE, _LONGITUDE = 0x8825, 2, 4
#: Un fichier forgé pour en porter des millions ne retient pas la commande.
_EN_TETES_MAX, _ENTREES_MAX = 1_000, 1_000


def dit_une_position(data: bytes) -> bool:
    return any(c in data for c in _COORDONNEES_ECRITES) or any(
        _gps(data, en_tete.start()) for en_tete in islice(_EN_TETE.finditer(data), _EN_TETES_MAX)
    )


def _gps(data: bytes, origine: int) -> bool:
    """Le TIFF qui commence à `origine` a-t-il une latitude et une longitude ?"""
    ordre = "<" if data[origine : origine + 2] == b"II" else ">"

    def entrees(ou: int) -> dict[int, int]:
        """`{balise: valeur}` d'un répertoire."""
        (nombre,) = struct.unpack_from(ordre + "H", data, origine + ou)
        lues = (
            struct.unpack_from(ordre + "HHII", data, origine + ou + 2 + 12 * rang)
            for rang in range(min(nombre, _ENTREES_MAX))
        )
        return {balise: valeur for balise, _genre, _n, valeur in lues}

    try:
        gps = entrees(struct.unpack_from(ordre + "I", data, origine + 4)[0]).get(_GPS)
        return gps is not None and {_LATITUDE, _LONGITUDE} <= entrees(gps).keys()
    except struct.error:
        return False
