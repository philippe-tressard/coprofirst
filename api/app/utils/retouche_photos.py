"""Ajouter et retirer des photos sur UNE ligne de la base, sans effacer celles des autres.

L'écran envoie ce qu'il AJOUTE et ce qu'il RETIRE, jamais la liste entière : ouvert depuis ce
matin, il effacerait sinon la photo qu'un autre vient de déposer. Écrit pour les sous-sols
(#3856, `plan/photos`), partagé avec le matériel et les clés (#4362).

Le fichier est déjà entré par la porte commune (`POST /uploads/fichier`) : réencodé, sans aucune
métadonnée. Ici, on ne manipule que des adresses.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlmodel import Session

from app.utils.fichiers import est_image
from app.utils.fichiers_sans_porteur import effacer_apres_validation
from app.utils.photos import parse_photos, photos_internes, photos_json

#: Une ligne garde dix photos au plus — ce que l'écran annonce (`#lib/fichiers.MAX_FICHIERS`).
PHOTOS_MAX = 10


class TropDePhotos(Exception):
    """La ligne en porterait plus de `PHOTOS_MAX`."""


def retoucher(session: Session, ligne, ajouter: Iterable[str], retirer: Iterable[str]) -> list[str]:
    """Retire puis ajoute, et valide. Lève `TropDePhotos` sans rien écrire.

    ⚠️ `ligne` est VERROUILLÉE par l'appelant (`with_for_update`, relue) : deux envois à la même
    cible s'attendent, et le second lit ce que le premier a posé.
    """
    avant = parse_photos(ligne.photos_urls)
    ecartees = set(retirer)
    gardees = [u for u in avant if u not in ecartees]
    neuves = [u for u in photos_internes(list(ajouter)) if est_image(u) and u not in gardees]
    photos = gardees + list(dict.fromkeys(neuves))
    if len(photos) > PHOTOS_MAX:
        session.rollback()
        raise TropDePhotos
    #  Seulement ce que CETTE ligne portait : une adresse étrangère n'efface rien (#3832).
    effacer_apres_validation(session, [u for u in avant if u not in photos])
    ligne.photos_urls = photos_json(photos)
    session.add(ligne)
    session.commit()
    return photos


__all__ = ["PHOTOS_MAX", "TropDePhotos", "retoucher"]
