"""Le début d'un texte trop long pour l'endroit où il se lit — la seule coupe (#4173).

Une notification finissait au milieu d'un mot, sans rien qui le dise (« … votre
logiciel ? U ») : `texte[:200]` était recopié partout où un texte sort en extrait.
Ici, la coupe tombe à la fin d'un mot et se dit par « … », sans jamais dépasser la
longueur demandée, points de suspension compris ; seul un mot démesuré se coupe.

Le texte peut être du HTML riche (la description d'un dossier) : une balise ou une
entité ne se coupe pas en deux. Ce qui reste ouvert le reste, comme avant : les rendus
assainissent et referment (`html_sur`, `#lib/sanitize`).

🔒 `tests/test_extrait_texte.py`, qui refuse une nouvelle coupe nette.
"""

from __future__ import annotations

import re

SUITE = "…"

#: Une balise entière, ou un mot : ce qui n'est ni espace ni balise. Un `<` isolé
#: (« a < b ») est un mot comme un autre.
_MORCEAU = re.compile(r"(?P<balise><[^<>]*>)|(?:[^\s<]|<(?![^<>]*>))+")

#: Le début d'une entité que la coupe d'un mot trop long laisserait sans son `;`.
_ENTITE_COUPEE = re.compile(r"&#?\w{0,8}$")


def couper_au_mot(texte: str | None, maximum: int) -> str:
    """PURE. Le texte s'il tient en `maximum` caractères ; sinon ses premiers mots et « … »."""
    from app.utils.annonce_hall import texte_brut

    texte = texte or ""
    if len(texte) <= maximum:
        return texte
    place = maximum - len(SUITE)
    fin, long = 0, None
    for morceau in _MORCEAU.finditer(texte):
        if morceau.end() > place:
            long = morceau if not morceau["balise"] else None
            break
        if not morceau["balise"]:
            fin = morceau.end()
    #  Un mot si long que le retirer viderait l'extrait de plus de moitié (une adresse, un
    #  texte sans espace) : il se coupe, lui, à la longueur.
    if long and long.start() < place and fin < place / 2:
        return _ENTITE_COUPEE.sub("", texte[:place]) + SUITE
    if fin:
        return texte[:fin] + SUITE
    #  Rien de lisible avant la limite : une balise la dépasse à elle seule (l'adresse d'un
    #  lien). Son texte se lit quand même.
    brut = texte_brut(texte)
    return couper_au_mot(brut, maximum) if len(brut) < len(texte) else ""
