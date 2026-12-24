"""Compter les photos stockées qui portent encore un commentaire JPEG (#4010).

Jusqu'à #4010, le réencodage d'une image reçue recopiait le commentaire de l'original, qui
peut dire un lieu ou un nom (`images_moteur.reencoder`). Cette commande dit combien de
fichiers déjà stockés en portent un, pour décider s'il faut les reprendre.

```bash
docker compose exec -T -u app api python -m app.utils.commentaires_photos
```

**Lecture seule** : elle n'écrit ni sur le volume ni en base, et n'ouvre pas la base. Elle
lit l'en-tête de chaque JPEG, reconnu à ses octets et non à son nom, sans décoder l'image.
Elle n'affiche que des nombres par dossier : jamais un nom de fichier, qui porte souvent
celui d'une personne, ni le texte d'un commentaire.

**Limite** : un commentaire écrit après le début de l'image n'est pas vu. Le réencodage n'en
écrit pas là ; un fichier gardé tel que reçu (bibliothèque documentaire) le pourrait.

Code de sortie : 0 quand tout est lu ; 1 quand le compte est INCONNU ou partiel ; 2 pour un
usage refusé. 🔒 `test_commentaires_photos.py`.
"""

from __future__ import annotations

import collections
import os
import sys
from typing import BinaryIO

from app.utils.fichiers_sans_porteur import dossier, fichiers_du_volume
from app.utils.signatures_fichiers import signature_incoherente
from app.utils.stockage import stockage

_COMMENTAIRE, _DEBUT_IMAGE, _FIN = 0xFE, 0xDA, 0xD9
#: Les marqueurs sans longueur : `TEM`, et les reprises `RST0` à `RST7`.
_SANS_LONGUEUR = frozenset({0x01, *range(0xD0, 0xD8)})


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


def compter() -> dict[str, collections.Counter]:
    """Par dossier : `avec` et `sans` commentaire, et `illisible`."""
    comptes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for cle, chemin, _ecrit in fichiers_du_volume(stockage().racine):
        try:
            with chemin.open("rb") as fichier:
                if signature_incoherente(fichier.read(3), ".jpg"):
                    continue
                trouve = porte_un_commentaire(fichier)
        except OSError:
            trouve = None
        etat = "illisible" if trouve is None else "avec" if trouve else "sans"
        comptes[dossier(cle)][etat] += 1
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
        print("INCONNU : aucun JPEG lu.", file=sys.stderr)
        return 1
    for nom, n in [*sorted(comptes.items()), ("TOTAL", total)]:
        print(
            f"{nom} : {n['avec']} avec commentaire sur {n.total()}, {n['illisible']} illisible(s)"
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
