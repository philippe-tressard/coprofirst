"""Les versions d'app déclarées AVANT leur étiquette (#4008).

## Pourquoi

L'étiquette `vX.Y.Z` d'une app sans entrée dans `versions_publiees.EN_CIRCULATION` fait rougir la
CI de toute PR du site. Le 24/12/2026, celle de l'Android 0.8.378, posée avant sa
déclaration, a touché jusqu'à une mise en ligne partie à la même minute (#4007). Déclarer
d'abord était impossible : `scripts/check_versions_en_circulation.py` lit le plancher et les
greffes de l'app à son étiquette.

## La règle

Une version annoncée a **deux** lignes : son entrée ordinaire dans `EN_CIRCULATION` — son
contrat figé la protège donc déjà —, et une `Annonce` ici, qui dit le commit de l'app que
l'étiquette désignera. Tant que l'étiquette manque :

- le plancher et les greffes se lisent à ce commit ; illisible, le contrôle est INCONNU ;
- le contrôle l'écrit : « déclarée, pas encore étiquetée », jamais un OK muet ;
- passé `DELAI_ANNONCE_JOURS`, c'est un écart : une version abandonnée bloquerait sinon un
  retrait de l'API pour toujours. Retirer alors l'entrée, son figé et l'annonce, ou
  redater l'annonce si la version sort vraiment.

L'étiquette posée doit désigner ce même commit. L'annonce peut rester : elle ne coûte rien,
et dit encore si l'étiquette bouge.

Une étiquette SANS entrée reste un écart : une annonce ne vaut pas déclaration.
🔒 `tests/test_contrat_versions_annoncees.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

from app.utils.dates_fr import date_courte

#: Le temps laissé pour poser l'étiquette : l'examen d'un magasin prend quelques jours.
DELAI_ANNONCE_JOURS = 14

#: Un commit entier : un SHA abrégé ou une branche peut désigner autre chose demain.
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class Annonce:
    app: str  #: le dépôt de l'app, l'un de `circulation.APPS`
    etiquette: str  #: l'étiquette `vX.Y.Z` à venir, celle de son entrée
    commit: str  #: le commit de l'app qu'elle désignera, en entier
    le: str  #: le jour de l'annonce, « AAAA-MM-JJ »

    @property
    def cle(self) -> tuple[str, str]:
        return (self.app, self.etiquette)

    @property
    def jour(self) -> date | None:
        """`None` : illisible — un écart de `mal_ecrites`, jamais une exception ici."""
        try:
            return date.fromisoformat(self.le)
        except ValueError:
            return None

    @property
    def echeance(self) -> date | None:
        return self.jour and self.jour + timedelta(days=DELAI_ANNONCE_JOURS)

    def __str__(self) -> str:
        return f"{self.app} {self.etiquette}"


ANNONCEES: tuple[Annonce, ...] = (
    Annonce(
        "coprofirst-android",
        "v0.8.400",
        "4ecf4b4024c2b67e05fceffcf8837c93723889b7",
        "2026-12-26",
    ),
    Annonce(
        "coprofirst-ios",
        "v1.5.0",
        "880d1b0653e860116d1fc8154727260f45efb073",
        "2026-12-26",
    ),
)


def mal_ecrites(
    annonces: tuple[Annonce, ...], declarees: set[tuple[str, str]], aujourd_hui: date
) -> list[str]:
    """PURE. Les fautes qui se voient sans le dépôt de l'app."""
    cles = [a.cle for a in annonces]
    messages = [
        f"{app} {e} : annoncée deux fois"
        for app, e in sorted(set(cles))
        if cles.count((app, e)) > 1
    ]
    for a in annonces:
        if a.cle not in declarees:
            messages.append(f"{a} : annoncée sans entrée dans EN_CIRCULATION — rien ne la protège")
        if not _COMMIT.match(a.commit):
            messages.append(f"{a} : commit « {a.commit} » — l'écrire en entier (40 caractères)")
        if a.jour is None:
            messages.append(f"{a} : date « {a.le} » illisible — l'écrire « AAAA-MM-JJ »")
        elif a.jour > aujourd_hui:
            messages.append(f"{a} : annoncée à une date à venir ({a.le})")
    return messages


def en_attente(
    etiquettes: dict[str, dict[str, str]], annonces: tuple[Annonce, ...]
) -> tuple[Annonce, ...]:
    """PURE. Celles dont l'étiquette n'existe pas encore."""
    return tuple(a for a in annonces if a.etiquette not in etiquettes.get(a.app, {}))


def ecarts(
    etiquettes: dict[str, dict[str, str]], annonces: tuple[Annonce, ...], aujourd_hui: date
) -> list[str]:
    """PURE. `etiquettes` : {app: {étiquette: commit}}. Une étiquette posée ailleurs que
    promis, une annonce échue. Vide = conforme."""
    messages = [
        f"{a} : étiquetée sur {pose[:7]}, annoncée sur {a.commit[:7]}"
        for a in annonces
        if (pose := etiquettes.get(a.app, {}).get(a.etiquette)) and pose != a.commit
    ]
    return messages + [
        f"{a} : annonce échue le {date_courte(echeance)}, sans étiquette — la version est-elle "
        "abandonnée ? (app/contrat/annonces.py)"
        for a in en_attente(etiquettes, annonces)
        if (echeance := a.echeance) and echeance < aujourd_hui
    ]
