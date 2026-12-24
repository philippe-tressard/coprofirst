"""Une photo fabriquée qui dit où elle a été prise (#3856, #4010) : le lieu est inventé."""

from __future__ import annotations

import io

from PIL import Image

LIEU = b"48,51.5000N"


def photo_localisee(fmt: str = "JPEG") -> bytes:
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
