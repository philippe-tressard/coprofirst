"""Une clé privée posée dans `.env` : le fichier entier en base64, sur une ligne.

Un `.env` ne porte pas de saut de ligne : les clés `.p8` d'Apple (notifications, connexion)
y sont donc en base64. La lecture vivait dans `utils/push/relais` seul avant que la
connexion par Apple n'en ait besoin (#3775).
"""

from __future__ import annotations

import base64
import binascii


def octets_du_reglage(valeur: str) -> bytes | None:
    """PURE. Ce que porte le réglage, ou `None` : vide ou illisible."""
    if not valeur:
        return None
    try:
        return base64.b64decode(valeur, validate=True)
    except (ValueError, binascii.Error):
        return None


def pem_du_reglage(valeur: str) -> str | None:
    """PURE. La clé privée (PEM) que porte le réglage, ou `None` : vide ou illisible."""
    octets = octets_du_reglage(valeur)
    try:
        pem = octets.decode("ascii") if octets else ""
    except UnicodeDecodeError:
        return None
    return pem if "PRIVATE KEY" in pem else None
