"""Le REGISTRE d'un élément du Fil — urgent, épinglé ou fil. Une règle, écrite ici (#3169).

## Les trois registres du fil

Chaque élément appartient à UN registre :

1. 🔴 `urgent` — « qu'est-ce qui brûle ? » ;
2. 📌 `epingle` — « qu'est-ce qu'il ne faut pas perdre de vue ? » ;
3. `fil` — « quoi de neuf ? ».

Le plus grave l'emporte : un élément urgent ET épinglé n'est qu'urgent. L'épinglé n'est
pas fondu dans les urgences : l'urgence s'auto-périme, l'épinglage non.

## La règle — celle des trois clients, retenue par la règle majoritaire (28/11/2026)

Elle était écrite QUATRE fois : le site (`estUrgent`, `estEpingle` de `#lib/flux.ts`),
l'app iOS (`ElementDuFil.urgent`), l'app Android (`ElementDuFil.kt`), et l'écran de hall
(`ecran_fil.registre_de`, v3.129.0), qui divergeait sur deux points. La plus déployée
prévaut (`standards/02` §4 bis), enrichie d'un cas :

- **urgent** : priorité haute, et soit une actualité, soit une affaire SANS SUITE — la
  carte « Nouvelle affaire » du Fil (`ticket_ouvert`), qu'aucune Suite n'a encore suivie
  (`TYPES_DE_SUITE`). Une réponse du conseil, un changement d'état la font sortir du
  bandeau : elle reste au fil.
  *Enrichi* : une affaire CLOSE n'est jamais urgente. Le site voulait l'écrire pour une
  actualité (`statut !== 'resolu'`) mais comparait un mot sans accent qu'aucun statut ne
  porte (`résolu`) : la condition ne servait jamais.
- **épinglé** : une actualité épinglée. Une affaire suivie épinglée reste au fil, comme sur
  le site, où seule l'actualité porte `meta.epingle`.

`registre_de` est PURE ; ses deux lecteurs lui fournissent ce qu'ils savent :
`routers/flux.get_flux` depuis la carte (`registre_de_la_carte`), l'écran de hall depuis
l'affaire (`utils/ecran_fil`). Le plafond (3 urgences) n'est PAS la règle : c'est la taille
d'un bandeau, propre à chaque écran (l'accueil du site, le hall).

🔒 `test_registre_fil.py` : la table de vérité, l'écran de hall et le Fil d'un même objet
rendent le même registre, et `TYPES_DE_SUITE` est ce que le Fil compte comme une suite.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from sqlmodel import Session, select

from app.models.tickets import TicketEvolution
from app.utils.corrections import est_correction

Registre = Literal["urgent", "epingle", "fil"]

#: Les entrées d'historique qui font qu'une affaire n'est plus « nouvelle » au Fil : un
#: changement d'état, une réponse du conseil, un commentaire — jamais une correction.
#: Ce sont celles que lit `routers/flux/tickets.collecter` (`"etat"` et `_MISES_A_JOUR`).
TYPES_DE_SUITE = ("etat", "reponse", "commentaire")


def registre_de(
    *, actualite: bool, priorite_haute: bool, close: bool, epingle: bool, sans_suite: bool
) -> Registre:
    """Le registre d'un élément du Fil. PURE."""
    if priorite_haute and not close and (actualite or sans_suite):
        return "urgent"
    return "epingle" if actualite and epingle else "fil"


def affaires_avec_suite(session: Session, ids: set[int], depuis: datetime) -> set[int]:
    """Les affaires de `ids` qu'une suite (`TYPES_DE_SUITE`, hors correction) a suivies
    depuis `depuis` — la même question que le Fil se pose pour choisir sa carte."""
    if not ids:
        return set()
    entrees = session.exec(
        select(TicketEvolution).where(
            TicketEvolution.ticket_id.in_(ids),  # type: ignore[attr-defined]
            TicketEvolution.type.in_(TYPES_DE_SUITE),  # type: ignore[attr-defined]
            TicketEvolution.cree_le >= depuis,
        )
    ).all()
    return {e.ticket_id for e in entrees if e.type == "etat" or not est_correction(e)}
