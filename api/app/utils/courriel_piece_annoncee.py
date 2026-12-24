"""Une pièce ANNONCÉE par un message, et absente du courriel reçu (#2515, 04/11/2026).

Une réponse cite le message d'origine SANS sa pièce jointe : transférer la réponse du
syndic ne transfère pas le PV que le premier message joignait. Un message qui annonce
une pièce (« ci-joint », « en annexe »…) quand le courriel n'en porte aucune le dit dans
sa Suite : sans cela, la pièce semblait perdue par le site.

## Quand la mention tombe (#3989, 24/12/2026)

Elle invitait encore à transférer un message déjà revenu avec sa pièce. Elle tombe quand
CE message revient avec une pièce jointe, versée au dossier ou déjà là. Elle reste dans
le doute (`courriel_pieces_jointes.joindre`) :

- la pièce est venue avec un AUTRE message, ou d'un autre dossier par une réaffectation ;
- c'est une image posée dans le corps : peut-être une signature ;
- une pièce du courriel n'a pas été reprise : c'est peut-être elle qu'on annonçait.
"""

from __future__ import annotations

import re
from datetime import datetime

#: « Ci-joint », « en annexe », « en pièce jointe », « en PJ » : le message
#: annonce une pièce.
ANNONCE_DE_PIECE = re.compile(
    r"\b(ci-?joint(e|s|es)?|en annexe|en pi[eè]ces? jointes?|en p\.?\s?j\b\.?)", re.I
)

#: Ce que dit la Suite d'un message qui annonce une pièce que le courriel ne porte pas.
PIECE_ABSENTE = (
    "<p><em>Ce message annonce une pièce jointe que le courriel reçu ne portait pas "
    "(une réponse cite le message d'origine sans ses pièces). Pour la verser, "
    "transférez le message qui la contient à l'adresse des dossiers.</em></p>"
)


def dire_les_pieces_absentes(suites) -> None:
    for suite in suites:
        if suite is not None and ANNONCE_DE_PIECE.search(suite.contenu or ""):
            if PIECE_ABSENTE not in suite.contenu:
                suite.contenu += PIECE_ABSENTE


def meme_minute(a: datetime, b: datetime) -> bool:
    """Un en-tête cité par un transfert ne dit pas les secondes."""
    return a.replace(second=0, microsecond=0) == b.replace(second=0, microsecond=0)


def lever_la_mention(suite) -> None:
    suite.contenu = (suite.contenu or "").replace(PIECE_ABSENTE, "")


__all__ = ["PIECE_ABSENTE", "dire_les_pieces_absentes", "lever_la_mention", "meme_minute"]
