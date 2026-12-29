"""Le réseau d'une adresse : ce par quoi se compte un visiteur qu'aucun compte ne nomme.

En IPv4, une adresse est une box. En IPv6, une box reçoit un préfixe `/64` et chacun de ses
appareils en change à volonté : compter par adresse n'y compterait personne.
"""

from __future__ import annotations

import ipaddress

PREFIXE_IPV6 = 64


def reseau(adresse: str) -> str:
    """`2001:db8::1` → `2001:db8::/64` ; une adresse IPv4 (même écrite en IPv6), telle quelle ;
    ce qui n'est pas une adresse, aussi."""
    try:
        ip = ipaddress.ip_address(adresse)
    except ValueError:
        return adresse
    if ip.version == 4:
        return str(ip)
    if ip.ipv4_mapped:
        return str(ip.ipv4_mapped)
    return str(ipaddress.ip_network((int(ip), PREFIXE_IPV6), strict=False))
