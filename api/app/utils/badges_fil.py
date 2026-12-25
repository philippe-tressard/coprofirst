"""Les badges d'une carte du fil : leur texte dans la langue du lecteur, et leur teinte (#3325).

Les collecteurs du fil (`routers/flux/`) posent leurs badges en FRANÇAIS, la langue
source ; le point d'assemblage (`routers/flux/__init__.py`) les sert par `servir`,
une fois pour toutes les rubriques :

- le **texte** dans la langue du lecteur (`messages_api.texte`) — `badges`, que les
  apps lisent déjà en liste de chaînes, garde sa forme ;
- la **teinte** calculée ici, sur le texte français, avant toute traduction : le site
  la lit (`etiquettes`) au lieu de comparer un texte qui, servi en anglais, ne
  ressemblerait plus à rien. C'était `badgeClass` (`front/src/lib/flux.ts`), dont
  `teinte_badge` reprend la règle à l'identique.

Un badge qui porte une donnée n'a pas d'anglais. Le numéro d'une affaire, `texte` le
rend tel quel ; la catégorie d'une question de la FAQ, texte libre du conseil, ne se
traduit pas du tout : saisie « Recherche », elle aurait pris l'anglais du type d'annonce
(« Wanted », #3424). La provenance se lit au type de carte (`TYPES_A_BADGE_SAISI`),
jamais au texte — 🔒 `test_fil_langue_restes.py` refuse un badge qui ne vient d'aucune
table du code sans y être déclaré.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from app.utils import messages_api
from app.utils.categories_ticket import libelle_categorie, ticket_urgent
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.nature_affaire import est_actualite
from app.utils.perimetres.arbre import parse_json_perimetres
from app.utils.perimetres.libelles import perimetre_badge

if TYPE_CHECKING:
    from app.models.core import Ticket
    from app.routers.flux.schemas import FluxItem

#: Les teintes d'un badge — les classes `.badge-*` des feuilles du site (`Badge.svelte`).
Teinte = Literal[
    "badge-green", "badge-red", "badge-orange", "badge-gray", "badge-purple", "badge-blue"
]

#: La teinte d'un badge que rien ne distingue.
TEINTE_NEUTRE: Teinte = "badge-blue"

#: Le statut d'une petite annonce, en badge.
LIBELLES_BADGE_ANNONCE: dict[str, str] = {
    "disponible": "Disponible",
    "reserve": "Réservé",
    "vendu": "Vendu",
}
#: Le statut d'une idée, en badge.
LIBELLES_BADGE_IDEE: dict[str, str] = {
    "ouverte": "Ouverte",
    "retenue": "Retenue",
    "rejetee": "Rejetée",
    "realisee": "Réalisée",
}
#: Les autres badges que le fil écrit — la seule liste : un collecteur n'en écrit pas
#: un en dur (🔒 `test_badges_fil.py`).
LIBELLES_BADGE_FIL: dict[str, str] = {
    "en_cours": "En cours",
    "cloture": "Clôturé",
    "diagnostic": "Diagnostic",
    "urgent": "urgent",
    "epingle": "📌 Épinglé",
    "urgente": "🔴 Urgent",
    "confidentiel": "🔒 Confidentiel",
}


#: Les cartes dont les badges sont SAISIS (une donnée de la copropriété, pas un libellé du
#: code) : servis tels quels, dans la langue où on les a écrits, comme l'écran de la FAQ
#: les montre (#3424).
TYPES_A_BADGE_SAISI: frozenset[str] = frozenset({"faq"})


class EtiquetteFil(BaseModel):
    """Un badge servi : son texte dans la langue du lecteur, sa teinte."""

    texte: str
    teinte: Teinte


def teinte_badge(type_carte: str, badge: str) -> Teinte:
    """PURE. La teinte d'un badge, lue sur son texte FRANÇAIS (la langue source)."""
    b = badge.lower()
    if "résolu" in b or "réalisé" in b or "accepté" in b:
        return "badge-green"
    if "urgent" in b or "refusé" in b:
        return "badge-red"
    if "en cours" in b or "en attente" in b or b == "panne":
        return "badge-orange"
    if "clôturé" in b or b.startswith("#"):
        return "badge-gray"
    if type_carte == "sondage_ouvert":
        return "badge-purple"
    return TEINTE_NEUTRE


def badges_ticket(ticket) -> list[str]:
    """Les badges d'un ticket dans le fil : son numéro, sa catégorie, son urgence.

    🔴 Cette liste était écrite TROIS fois dans `flux/tickets.py` — ouverts,
    résolus, épinglés — sous la forme `[f"#{tk.numero}", tk.categorie]`. Trois
    copies d'une même règle, qui n'ont pas divergé par chance.

    ⚠️ Le badge « urgent » ne pouvait PAS y être ajouté à la main sans la
    factoriser d'abord : il aurait fallu le poser aux trois endroits, et le
    quatrième appel — celui qu'on écrit dans six mois — l'aurait oublié. Le front
    lit ce badge (`estUrgent`, `flux.ts`) pour teinter la carte ; il lisait
    jusqu'ici la catégorie « urgence », qui n'existe plus (migration 0177).
    """
    #  Le LIBELLÉ, jamais la valeur de l'énumération : le fil affichait
    #  `acces_accueil` (#1310). `teinte_badge` compare en minuscules, « Panne » y
    #  garde sa teinte. 🔒 `test_flux_badges_categorie.py`.
    #  En FRANÇAIS à dessein (#3392) : `servir` traduit les badges au point
    #  d'assemblage, après avoir lu leur teinte sur le texte français (« panne » → orange).
    badges = [f"#{ticket.numero}", libelle_categorie(ticket.categorie, LANGUE_PAR_DEFAUT)]
    if ticket_urgent(ticket):
        badges.append(LIBELLES_BADGE_FIL["urgent"])
    return badges


def badges_marqueurs(obj) -> list[str]:
    """Marqueurs « Épinglé » / « Urgent », identiques quelle que soit la rubrique.

    Ils étaient construits à la main pour les publications ; les événements ont
    désormais le même épinglage, et rien ne justifie deux écritures du même badge.
    `getattr` avec défaut : toutes les rubriques ne portent pas les deux notions.
    """
    marqueurs = []
    if getattr(obj, "epingle", False):
        marqueurs.append(LIBELLES_BADGE_FIL["epingle"])
    #  Une affaire « Actualité » (#1091) dit l'urgence par sa priorité.
    if getattr(obj, "urgente", False) or getattr(obj, "priorite", None) == "haute":
        marqueurs.append(LIBELLES_BADGE_FIL["urgente"])
    #  Confidentiel (#347) : celui qui voit la carte fait partie du périmètre —
    #  le badge lui dit que les autres bâtiments, eux, ne la voient pas. Sans
    #  lui, rien ne distingue à l'écran une actualité restreinte d'une autre, et
    #  le périmètre seul ne le dit pas (il ne décrit que le sujet depuis #339).
    #  L'Accès « réservé au périmètre » s'appelle `reserve_perimetre` sur une
    #  affaire (#1091) — `confidentiel` y désigne autre chose (#710).
    if getattr(obj, "reserve_perimetre", False):
        marqueurs.append(LIBELLES_BADGE_FIL["confidentiel"])
    return marqueurs


def _etiquettes(type_carte: str, badges: list[str], langue: str) -> list[EtiquetteFil]:
    """PURE. Les badges, dits dans la langue et teintés sur leur texte français."""
    saisi = type_carte in TYPES_A_BADGE_SAISI
    return [
        EtiquetteFil(
            texte=b if saisi else messages_api.texte(b, langue),
            teinte=teinte_badge(type_carte, b),
        )
        for b in badges
    ]


def etiquettes_dossier(ticket: Ticket, langue: str) -> list[EtiquetteFil]:
    """Les pastilles d'un dossier hors de sa carte : la cloche et la bannière (#4053).

    Ce sont les badges de sa carte au Fil, puis ce que la carte montre AILLEURS que dans
    ses badges — son lieu, et la catégorie d'une actualité, que dit son pictogramme. Le
    lieu est celui de la carte (`perimetre_badge`) : muet pour toute la résidence.
    Ne juge aucun droit : l'appelant a déjà vérifié que le dossier se lit.
    """
    actualite = est_actualite(ticket)
    etiquettes = _etiquettes(
        "publication" if actualite else "ticket_ouvert",
        badges_marqueurs(ticket) if actualite else badges_ticket(ticket),
        langue,
    )
    #  Un nom de lieu et un libellé déjà traduit : leur teinte ne se lit pas dans le texte.
    lieu = perimetre_badge(parse_json_perimetres(ticket.perimetre_cible), langue)
    if lieu:
        etiquettes.append(EtiquetteFil(texte=lieu, teinte=TEINTE_NEUTRE))
    if actualite:
        categorie = libelle_categorie(ticket.categorie, langue)
        etiquettes.append(EtiquetteFil(texte=categorie, teinte=TEINTE_NEUTRE))
    return etiquettes


def servir(item: FluxItem, langue: str = LANGUE_PAR_DEFAUT) -> None:
    """Pose sur `item` ses badges dans la langue, et leurs étiquettes teintées.

    Une fois par carte, au point d'assemblage : la teinte se lit sur le texte FRANÇAIS,
    qu'un second appel trouverait déjà traduit."""
    item.etiquettes = _etiquettes(item.type, item.badges, langue)
    item.badges = [e.texte for e in item.etiquettes]


__all__ = [
    "LIBELLES_BADGE_ANNONCE",
    "LIBELLES_BADGE_FIL",
    "LIBELLES_BADGE_IDEE",
    "EtiquetteFil",
    "TYPES_A_BADGE_SAISI",
    "Teinte",
    "badges_marqueurs",
    "badges_ticket",
    "etiquettes_dossier",
    "servir",
    "teinte_badge",
]
