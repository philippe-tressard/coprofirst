"""Compter les images stockées qui portent encore des métadonnées (#4010, documents compris).

Une photo reçue perdait déjà EXIF et XMP au réencodage, mais gardait le **commentaire** de
l'original (#4010) ; une image versée comme **document** se gardait telle que reçue jusqu'à la
v4.36.0. Cette commande dit combien de fichiers d'avant en portent encore, et combien disent
une position, pour décider s'il faut les reprendre (`nettoyage_images`).

```bash
docker compose run --rm --no-deps -T -u app --entrypoint python api -m app.utils.commentaires_photos
```

Dans un conteneur jetable : un interpréteur n'entre pas dans celui qui sert (`standards/06` §1).
Forme non éprouvée sur le serveur.

**Lecture seule** : elle n'écrit ni sur le volume ni en base, et n'ouvre pas la base. Elle ne
décode aucune image, et n'affiche que des nombres par dossier : jamais un nom de fichier, qui
porte souvent celui d'une personne, ni le contenu d'une métadonnée.

Par dossier :

- **image(s)** : les fichiers reconnus à leurs octets, ou à leur extension ;
- **avec métadonnées** : ce que le nettoyage retirerait — la même fonction en juge
  (`images_metadonnees.nettoyer`), les deux ne peuvent donc pas se contredire ;
- **avec position** : un minimum, dont `images_metadonnees.position` dit la limite ;
- **avec commentaire** : un commentaire JPEG avant l'image, la question de #4010 ;
- **illisible(s)** : ce qu'on ne sait pas lire. Jamais compté comme propre.

Code de sortie : 0 quand tout est lu ; 1 quand le compte est INCONNU ou partiel ; 2 pour un
usage refusé. 🔒 `test_commentaires_photos.py`.
"""

from __future__ import annotations

import collections
import io
import os
import sys
from collections.abc import Collection, Iterator
from pathlib import PurePosixPath
from typing import BinaryIO

from app.utils.fichiers import FAMILLES, signature_incoherente
from app.utils.fichiers_sans_porteur import dossier, fichiers_du_volume
from app.utils.images_metadonnees import ImageNonLue, nettoyer
from app.utils.images_metadonnees.position import dit_une_position
from app.utils.stockage import stockage

_COMMENTAIRE, _DEBUT_IMAGE, _FIN = 0xFE, 0xDA, 0xD9
#: Les marqueurs sans longueur : `TEM`, et les reprises `RST0` à `RST7`.
_SANS_LONGUEUR = frozenset({0x01, *range(0xD0, 0xD8)})
#: Un volume sans image ne vaut pas zéro : il est peut-être mal monté.
AUCUNE_IMAGE = "INCONNU : aucune image lue."
#: Ce qu'il faut lire d'un fichier pour y reconnaître une image.
_TETE = 16


def porte_un_commentaire(jpeg: BinaryIO) -> bool | None:
    """Un segment de commentaire avant l'image ? `None` si l'en-tête ne se lit pas."""
    jpeg.seek(2)
    while jpeg.read(1) == b"\xff":
        marqueur = jpeg.read(1)
        while marqueur == b"\xff":  # des octets de remplissage, permis avant un marqueur
            marqueur = jpeg.read(1)
        if not marqueur or marqueur[0] == _FIN:
            return None
        if marqueur[0] in (_COMMENTAIRE, _DEBUT_IMAGE):
            return marqueur[0] == _COMMENTAIRE
        if marqueur[0] in _SANS_LONGUEUR:
            continue
        longueur = int.from_bytes(jpeg.read(2), "big")
        if longueur < 2:
            return None
        jpeg.seek(longueur - 2, 1)
    return None


def _est_une_image(cle: str, tete: bytes) -> bool:
    """D'après ses octets, ou son extension : un fichier nommé `.jpg` qui ne se lit pas est une
    image illisible, pas un fichier sans rapport."""
    extensions = FAMILLES["image"].extensions
    return PurePosixPath(cle).suffix.lower() in {*extensions, ".jpeg", ".tif"} or any(
        signature_incoherente(tete, e) is None for e in extensions
    )


def images_du_volume(dossiers: Collection[str] = ()) -> Iterator[tuple[str, bytes | None]]:
    """Chaque image stockée — ou celles de ces `dossiers`, « (racine) » compris — : sa clé et ses octets, `None` si le
    fichier ne s'ouvre pas. Un fichier vide n'en est pas une."""
    for cle, chemin, _ecrit in fichiers_du_volume(stockage().racine):
        if dossiers and dossier(cle) not in dossiers:
            continue
        try:
            with chemin.open("rb") as fichier:
                tete = fichier.read(_TETE)
                if not tete or not _est_une_image(cle, tete):
                    continue
                octets = tete + fichier.read()
        except OSError:
            octets = None
        yield cle, octets


def _etats(octets: bytes | None) -> list[str]:
    """Ce qu'on dit d'une image."""
    if octets is None:
        return ["illisible"]
    commentaire = False
    if octets.startswith(b"\xff\xd8\xff"):
        commentaire = porte_un_commentaire(io.BytesIO(octets))
    try:
        propre = nettoyer(octets) == octets
    except ImageNonLue:
        return ["illisible"]
    if commentaire is None:
        return ["illisible"]
    if propre:
        return []
    return [
        "métadonnées",
        *(["position"] if dit_une_position(octets) else []),
        *(["commentaire"] if commentaire else []),
    ]


def compter() -> dict[str, collections.Counter]:
    """Par dossier : `images`, `métadonnées`, `position`, `commentaire`, `illisible`."""
    comptes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for cle, octets in images_du_volume():
        comptes[dossier(cle)].update(["images", *_etats(octets)])
    return dict(comptes)


def dossiers_illisibles() -> int:
    """Les dossiers que le parcours saute sans un mot, faute de pouvoir les ouvrir."""
    refus: list[OSError] = []
    for _ in os.walk(stockage().racine, onerror=refus.append):
        pass
    return len(refus)


def _principal(arguments: list[str]) -> int:
    if arguments:
        print(f"usage : python -m {__spec__.name}", file=sys.stderr)
        return 2
    try:
        comptes, fermes = compter(), dossiers_illisibles()
    except OSError as exc:  # son message porte le chemin : seul son type se dit
        print(f"INCONNU : parcours interrompu ({type(exc).__name__}), à relancer.", file=sys.stderr)
        return 1
    total = sum(comptes.values(), collections.Counter())
    if not total:
        print(AUCUNE_IMAGE, file=sys.stderr)
        return 1
    for nom, n in [*sorted(comptes.items()), ("TOTAL", total)]:
        print(
            f"{nom} : {n['images']} image(s), {n['métadonnées']} avec métadonnées, "
            f"{n['position']} avec position, {n['commentaire']} avec commentaire, "
            f"{n['illisible']} illisible(s)"
        )
    if total["illisible"] or fermes:
        print(
            f"Compte PARTIEL : illisibles INCONNUS, {fermes} dossier(s) fermé(s).", file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    from app.utils import commande

    sys.exit(commande.lancer(_principal))
