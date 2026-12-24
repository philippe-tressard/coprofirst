"""L'EXIF : y lire l'orientation, en écrire un qui ne dit qu'elle."""

from __future__ import annotations

import struct

ORIENTATION = 0x0112


class ImageNonLue(ValueError):
    """Un conteneur que ce module ne sait pas lire. Le message nomme le format, jamais le fichier."""


def exif_neuf(orientation: int | None) -> bytes:
    """Un EXIF qui ne dit que l'orientation — ou rien."""
    entrees = struct.pack(">HHIHH", ORIENTATION, 3, 1, orientation, 0) if orientation else b""
    return b"MM\x00*" + struct.pack(">IH", 8, len(entrees) // 12) + entrees + b"\x00" * 4


def orientation_dite(exif: bytes) -> int | None:
    """L'orientation que dit un EXIF, si elle change l'affichage (2 à 8)."""
    exif = exif.removeprefix(b"Exif\x00\x00")
    ordre = {b"II*\x00": "<", b"MM\x00*": ">"}.get(exif[:4])
    try:
        if ordre is None:
            return None
        (debut,) = struct.unpack_from(ordre + "I", exif, 4)
        (nombre,) = struct.unpack_from(ordre + "H", exif, debut)
        for rang in range(nombre):
            balise, genre, _n, valeur = struct.unpack_from(
                ordre + "HHIH", exif, debut + 2 + 12 * rang
            )
            if balise == ORIENTATION:
                return valeur if genre == 3 and 2 <= valeur <= 8 else None
    except struct.error:
        pass
    return None
