"""La grammaire d'un constat de réception (`Authentication-Results`, RFC 8601).

Ce que le serveur qui a reçu un message dit de ses signatures. Ce module le LIT ; ce qu'on
en croit se juge dans `courriel_authenticite`.
"""

from __future__ import annotations

import re

from app.utils.courriel_expediteur import ExpediteurIllisible, masquer

#: `dkim=<résultat>` en tête d'un segment d'`Authentication-Results`, et ses propriétés :
#: `header.d` (le domaine signataire), `header.b` (le début de la signature, RFC 6008).
_DKIM_RESULTAT = re.compile(r"^\s*dkim\s*=\s*([a-z]+)", re.I)
_DKIM_PROPRIETE = re.compile(r"(?<![\w.-])header\.([db])\s*=\s*", re.I)
#: Leur valeur, nue ou entre guillemets : un « / » la fait citer (RFC 8601 §2.2).
_DKIM_VALEUR = re.compile(r'"([\w.+/=-]+)"|([\w.+/=-]+)')


def resultats_dkim(constat: str) -> list[tuple[bool, str, str]]:
    """Les résultats DKIM d'un constat : `(valide, domaine, début de la signature)`.

    Un point-virgule entre guillemets ou en commentaire ne sépare rien : c'est du texte. Un
    constat dont les guillemets ne se ferment pas ne dit rien.

    La structure se lit sur le texte masqué, et seule la VALEUR d'une propriété trouvée là se
    relit dans le constat, à la même place. Une valeur illisible vaut "" : elle ne désigne
    rien, et compte quand même comme une propriété.
    """
    try:
        masque = masquer(constat)
    except ExpediteurIllisible:
        return []
    resultats = []
    for segment in re.finditer(r"[^;]+", masque):
        resultat = _DKIM_RESULTAT.match(segment[0])
        if not resultat:
            continue
        lues: dict[str, list[str]] = {"d": [], "b": []}
        for propriete in _DKIM_PROPRIETE.finditer(segment[0]):
            valeur = _DKIM_VALEUR.match(constat, segment.start() + propriete.end())
            lues[propriete[1].lower()].append((valeur[1] or valeur[2]) if valeur else "")
        domaines = [v.lower().rstrip(".") for v in lues["d"]]
        if len(domaines) == 1 and domaines[0]:
            debut = next(iter(lues["b"]), "")
            resultats.append((resultat[1].lower() == "pass", domaines[0], debut))
    return resultats
