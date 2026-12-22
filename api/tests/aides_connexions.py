"""Relever, sur toute la suite, les SECONDES connexions qu'une requête prend (#3899).

Une requête qui tient une connexion et en demande une seconde ne rend rien tant
qu'elle ne l'a pas reçue : quinze dans ce cas, et le site se fige le temps du délai
du pool (`app/connexions_tenues`). Le compte se tient par requête et par connexion ;
ce relevé lit, à chaque connexion prise, si la requête en tenait déjà une, et d'où
vient la demande — la première fonction de l'application hors des portes de la base.

Une seconde connexion se déclare dans `SECONDES_CONNEXIONS`, avec sa raison ; une
nouvelle fait échouer le test qui l'a provoquée. Le remède est de PASSER la session
de la requête à la lecture qui en ouvrait une (`utils/config_site.lire_cles`,
`batiments_du_compte`) : l'entrée disparaît alors de la liste, qui ne fait que
baisser — `test_secondes_connexions.py` refuse une entrée qui ne nomme plus une
fonction du dépôt.
"""

from __future__ import annotations

import os
import traceback
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import pytest

_APPLICATION = str(Path(__file__).resolve().parent.parent / "app") + "/"

#: Les portes de la base : la demande vient de leur appelant.
_PORTES = ("database.py", "contexte.py", "connexions_tenues.py")

#: Les secondes connexions connues, « fichier:fonction » → raison (#3899).
SECONDES_CONNEXIONS: dict[str, str] = {}

_VUES: list[str] = []
_POSE: list[bool] = []


def _d_ou() -> str:
    """« fichier:fonction » de l'application qui a demandé la connexion."""
    for appel in reversed(traceback.extract_stack()):
        if not appel.filename.startswith(_APPLICATION):
            continue
        relatif = appel.filename[len(_APPLICATION) :]
        if relatif in _PORTES:
            continue
        return f"{relatif}:{appel.name}"
    return "hors de l'application"


def _surveiller() -> None:
    if _POSE:
        return
    from sqlalchemy import event
    from sqlalchemy.pool import Pool

    from app import connexions_tenues

    def _prise(_connexion, fiche, _mandataire) -> None:
        #  L'ordre des écouteurs n'est pas garanti : la connexion du moment est peut-être
        #  déjà au compte de la requête.
        avant = connexions_tenues.tenues() - (1 if connexions_tenues.deja_comptee(fiche) else 0)
        if avant >= 1:
            _VUES.append(_d_ou())

    event.listen(Pool, "checkout", _prise)
    _POSE.append(True)


@contextmanager
def secondes_attendues():
    """Pour le témoin du relevé : les secondes connexions du bloc lui sont rendues, et le
    test n'en répond pas."""
    _surveiller()
    avant = len(_VUES)
    relevees: list[str] = []
    try:
        yield relevees
    finally:
        relevees.extend(_VUES[avant:])
        del _VUES[avant:]


@pytest.fixture(autouse=True)
def pas_de_seconde_connexion():
    """🔒 Aucune requête servie par ce test n'a pris une seconde connexion non déclarée."""
    _surveiller()
    debut = len(_VUES)
    yield
    vues = _VUES[debut:]
    del _VUES[debut:]
    releve = os.environ.get("RELEVE_SECONDES_CONNEXIONS")
    if releve:  # mesure de toute la suite, sans échouer
        with open(releve, "a", encoding="utf-8") as sortie:
            sortie.writelines(f"{site}\n" for site in vues)
        return
    neuves = Counter(site for site in vues if site not in SECONDES_CONNEXIONS)
    if neuves:
        pytest.fail(
            "Une requête a pris une SECONDE connexion à la base pendant qu'elle en tenait "
            "une (#3899) — quinze dans ce cas, et le site se fige. Passer la session de la "
            "requête à la lecture, ou déclarer le site dans `SECONDES_CONNEXIONS` "
            "(tests/aides_connexions.py) avec sa raison.\n"
            + "\n".join(f"  {n} × {site}" for site, n in neuves.most_common()),
            pytrace=False,
        )
