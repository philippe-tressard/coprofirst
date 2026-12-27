"""Le texte d'un contenu riche — la seule façon de retirer ses balises.

Elle s'écrivait à six endroits, sous deux formes (#4230). Ce module n'importe rien du
projet : tout module peut l'appeler sans cycle.

Le texte rendu est du TEXTE : chaque rendu l'échappe à nouveau.

🔒 `tests/test_texte_brut.py` refuse une nouvelle écriture dans `app/`.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from html import unescape

#: `[^<>]`, pas `[^>]` (#2882) : le temps reste proportionnel à la longueur du texte. Un `<`
#: qui n'ouvre rien (« a < b », « <> ») est du texte.
_BALISE = re.compile(r"<[^<>]+>")


def sans_balises(texte: str, remplacement: str) -> str:
    """PURE. Le texte sans ses balises ; ses entités et ses espaces restent."""
    return _BALISE.sub(remplacement, texte)


def _entre_les_balises(html: str) -> Iterator[str]:
    fin = 0
    for balise in _BALISE.finditer(html):
        yield html[fin : balise.start()]
        fin = balise.end()
    yield html[fin:]


def texte_brut(html: str | None, assez: int | None = None) -> str:
    """PURE. HTML riche → texte sur une ligne (pendant serveur de `stripHtml` côté front).

    TOUTES les entités se décodent, en une passe : la liste des cinq nommées
    qu'on remplaçait laissait les numériques — l'éditeur écrit l'apostrophe
    `&#x27;`, et « L&#x27;Art des toits » s'affichait au Suivi des entretiens
    (17/10/2026). Une passe unique ne décode pas deux fois (`&amp;lt;` reste
    `&lt;`).

    `assez` : combien de caractères suffisent à l'appelant, pour un résumé. La lecture
    s'arrête à la balise qui suit — jamais dedans : une image en ligne compte des
    milliers de caractères avant le premier mot, et une coupe du HTML la laisserait
    ouverte. Un `<` écrit en toutes lettres (`&lt;`) fait lire jusqu'au bout : pour
    `couper_au_mot`, il ouvre une balise si un `>` le suit, si loin soit-il.
    """
    mots: list[str] = []
    lus = 0
    for morceau in _entre_les_balises(html or ""):
        nouveaux = unescape(morceau).split()
        mots += nouveaux
        lus += sum(map(len, nouveaux))
        assez = None if any("<" in mot for mot in nouveaux) else assez
        if assez is not None and lus >= assez:
            break
    return " ".join(mots)
