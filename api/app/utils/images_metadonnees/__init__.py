"""Ne garder d'une image que ce qui l'affiche — **sans la réencoder**.

Un document de la copropriété peut être une image : un plan, un relevé, un scan. Elle garde
sa qualité au pixel près (`fichiers.enregistrer_televersement`), là où une photo jointe est
réencodée (`images.reencoder_jpeg`). Ce module retire donc le reste **dans le conteneur**.

- **Liste blanche** : on nomme ce qui sert à l'affichage — données de l'image, tables, profil
  de couleurs, transparence, animation —, et tout le reste part, connu ou non.
- **L'orientation reste**, seule, dans un EXIF neuf : sans elle, une photo prise de travers
  se retournerait à l'écran.
- **Ce qui suit l'image part aussi** : la vidéo d'une photo animée, l'image de complément HDR.
  Un écran HDR montre alors l'image ordinaire. De même, un espace de couleurs dit par le seul
  EXIF, sans profil joint, ne se lit plus — un navigateur ne le lisait pas.
- Deux conteneurs s'indexent par position (TIFF, HEIF et AVIF) : on y écrit **sur place**, à
  taille constante, sans rien déplacer.

Aucun décodeur, aucune bibliothèque C : des octets lus par Python, en un temps borné par la
taille du fichier. La règle « aucune image décodée dans le process de l'API » tient (#2396).
Ce qui ne se lit pas lève `ImageNonLue`, et l'appelant décide. 🔒 `test_images_metadonnees.py`.
"""

from __future__ import annotations

import struct

from app.utils.images_metadonnees.blocs import gif, jpeg, png, webp
from app.utils.images_metadonnees.exif import ImageNonLue
from app.utils.images_metadonnees.heif import heif
from app.utils.images_metadonnees.tiff import Tiff

__all__ = ["ImageNonLue", "nettoyer"]


def _format(data: bytes):
    """`(nom, fonction)` d'après les premiers octets."""
    if data[4:8] == b"ftyp":
        return "HEIF", heif
    for marque, nom, fonction in (
        (b"\xff\xd8\xff", "JPEG", jpeg),
        (b"\x89PNG\r\n\x1a\n", "PNG", png),
        (b"RIFF", "WebP", webp),
        (b"GIF8", "GIF", gif),
        (b"II*\x00", "TIFF", lambda d: Tiff(d).allege()),
        (b"MM\x00*", "TIFF", lambda d: Tiff(d).allege()),
        (b"BM", "BMP", lambda d: d),  # ce format n'a pas de place pour un renseignement
    ):
        if data.startswith(marque):
            return nom, fonction
    raise ImageNonLue("inconnu")


def nettoyer(data: bytes) -> bytes:
    """L'image sans ce qui ne sert pas à l'afficher. Lève `ImageNonLue` si elle ne se lit pas."""
    nom, fonction = _format(data)
    try:
        return fonction(data)
    except (struct.error, IndexError, RecursionError) as exc:
        raise ImageNonLue(nom) from exc
