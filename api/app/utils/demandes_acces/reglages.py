"""Les réglages du traitement d'une demande de badge : prix, site, stock, seuil (#4370).

Aucun prix n'est écrit dans le code : le tarif est propre à chaque copropriété (socle 06). Sans
prix, le montant de la facturation se saisit à la main. En centimes entiers, comme tout montant.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import NamedTuple, Optional
from urllib.parse import urlsplit

from sqlmodel import Session

from app.utils.config_site import ecrire_cle, lire_cles
from app.utils.types_acces import TYPES_ACCES

#: Un stock de Vigik par bâtiment, ou un seul pour toute la copropriété.
PAR_BATIMENT, COMMUN = "par_batiment", "commun"
MODES_STOCK = (PAR_BATIMENT, COMMUN)

#: « Dès que le stock descend à 2 » (30/12/2026).
SEUIL_PAR_DEFAUT = 2
#: Au-delà, le seuil ferait commander en permanence.
SEUIL_MAX = 50
#: 1 000 € l'unité : une faute de frappe, pas un prix de badge.
PRIX_MAX_CENTIMES = 100_000
#: Un nom, une adresse, ou les deux.
SITE_MAX = 200

CLE_STOCK_VIGIK = "acces_stock_vigik"
CLE_SEUIL = "acces_stock_seuil"


def cle_prix(type_cle: str) -> str:
    return f"acces_prix_{type_cle}"


def cle_site(type_cle: str) -> str:
    return f"acces_site_{type_cle}"


#: Toutes les clés du parcours : `PUT /config` les refuse (`utils/reglages.REFUSEES`).
CLES = frozenset(
    {cle_prix(t) for t in TYPES_ACCES}
    | {cle_site(t) for t in TYPES_ACCES}
    | {CLE_STOCK_VIGIK, CLE_SEUIL}
)


@dataclass(frozen=True)
class Reglages:
    #: `{type: prix d'UN badge en centimes}`, `None` tant que personne ne l'a saisi.
    prix: dict[str, Optional[int]]
    #: `{type: le site où il se programme}`, tel que saisi (`site_affiche`), vide si on ne le
    #: connaît pas.
    site: dict[str, str]
    stock_vigik: str
    seuil: int


class Site(NamedTuple):
    nom: str
    url: Optional[str]


_ADRESSE = re.compile(r"https?://\S+", re.IGNORECASE)


def _hote(adresse: str) -> str:
    """PURE. L'hôte d'une adresse de site ; vide si elle n'en a pas, ou s'il se cache derrière un
    identifiant (« https://banque.example@ailleurs »)."""
    try:
        lue = urlsplit(adresse)
        return "" if "@" in lue.netloc else (lue.hostname or "")
    except ValueError:
        return ""


def site_affiche(saisi: str) -> Site:
    """PURE. Le site réglé : un nom, une adresse, ou « Intratone https://… ». Une adresse seule se
    montre par son hôte, sans « www. ». Seul http(s) devient un lien."""
    trouvee = _ADRESSE.search(saisi)
    hote = _hote(trouvee.group()) if trouvee else ""
    if not hote:
        return Site(saisi, None)
    nom = (saisi[: trouvee.start()] + saisi[trouvee.end() :]).strip(" :-–—")
    return Site(nom or hote.removeprefix("www."), trouvee.group())


def _entier(texte: Optional[str]) -> Optional[int]:
    return int(texte) if texte and texte.isdigit() else None


def lire(session: Session) -> Reglages:
    lues = lire_cles(session, CLES)
    mode = lues.get(CLE_STOCK_VIGIK)
    seuil = _entier(lues.get(CLE_SEUIL))
    return Reglages(
        prix={t: _entier(lues.get(cle_prix(t))) for t in TYPES_ACCES},
        site={t: (lues.get(cle_site(t)) or "").strip() for t in TYPES_ACCES},
        stock_vigik=mode if mode in MODES_STOCK else PAR_BATIMENT,
        seuil=SEUIL_PAR_DEFAUT if seuil is None else seuil,
    )


def ecrire(session: Session, reglages: Reglages) -> None:
    """Sans valider la transaction. Les bornes sont celles du schéma reçu."""
    for type_cle in TYPES_ACCES:
        prix = reglages.prix.get(type_cle)
        ecrire_cle(session, cle_prix(type_cle), "" if prix is None else str(prix))
        ecrire_cle(session, cle_site(type_cle), reglages.site.get(type_cle, "").strip())
    ecrire_cle(session, CLE_STOCK_VIGIK, reglages.stock_vigik)
    ecrire_cle(session, CLE_SEUIL, str(reglages.seuil))


__all__ = [
    "CLES",
    "CLE_SEUIL",
    "CLE_STOCK_VIGIK",
    "COMMUN",
    "MODES_STOCK",
    "PAR_BATIMENT",
    "PRIX_MAX_CENTIMES",
    "Reglages",
    "SEUIL_MAX",
    "SITE_MAX",
    "Site",
    "cle_prix",
    "cle_site",
    "ecrire",
    "lire",
    "site_affiche",
]
