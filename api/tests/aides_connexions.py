"""Relever, sur toute la suite, les SECONDES connexions qu'une requête prend (#3899).

Une requête qui tient une connexion et en demande une seconde ne rend rien tant
qu'elle ne l'a pas reçue : quinze dans ce cas, et le site se fige le temps du délai
du pool (`app/connexions_tenues`). Le compte se tient par requête et par connexion ;
ce relevé lit, à chaque connexion prise, si la requête en tenait déjà une sur le même
pool, et d'où vient la demande — la première fonction de l'application hors des
portes de la base.

Une seconde connexion se déclare dans `SECONDES_CONNEXIONS`, avec sa raison ; une
nouvelle fait échouer le test qui l'a provoquée. Le remède est de PASSER la session
de la route à la lecture qui en ouvrait une : l'entrée sort alors de la liste, qui
ne fait que baisser — `test_secondes_connexions_declarees.py` refuse une entrée qui
ne nomme plus une fonction du dépôt.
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

#: Les secondes connexions connues, « fichier:fonction » → raison (#3899). Chacune
#: n'attend sa connexion qu'`ATTENTE_SECONDE` (`database.ReserveBornee`) ; relevé du
#: 22/12/2026 sur toute la suite, par pool — le registre de la plateforme et le moteur
#: sans pool de `dialecte` ne prennent rien à celui de la copropriété.
_IA = (
    "le travail de l'assistant IA, mené dans sa propre session quand une route le "
    "déclenche : il dure le temps du modèle, sans retenir la connexion de la route"
)
SECONDES_CONNEXIONS: dict[str, str] = {
    "utils/lots_rattaches.py:rattachements_du_compte": (
        "relu par `cache_relu` (`mes_batiments`) : une valeur partagée entre requêtes, "
        "lue dans sa propre session, une lecture à la fois (#3897)"
    ),
    "utils/llm_journal.py:journaliser": (
        "le journal de l'assistant s'écrit dans SA transaction : il reste, même si la "
        "requête qui a appelé le modèle échoue ensuite"
    ),
    "utils/llm_limites.py:noter_premier_essai": (
        "le premier essai d'un modèle s'écrit dans sa transaction, comme le journal : "
        "une écriture qui échoue ne fait pas échouer l'appel"
    ),
    "utils/photos.py:citations": (
        "après le commit de la route (`apres_validation`) : le fichier lâché n'est effacé "
        "que s'il n'est plus cité, relu hors de la transaction validée (#3832)"
    ),
    "utils/effacements.py:noter_effacement": (
        "au même moment : l'effacement se note pour l'autre nœud dans sa transaction, après "
        "le commit de la route qui a lâché le fichier (#3878)"
    ),
    "utils/effacements.py:oublier_l_envoi": (
        "juste après : la ligne de l'envoi ne part qu'une fois son fichier effacé, donc hors "
        "de la transaction de la route (#4233)"
    ),
    "utils/question_reglement/transcription.py:_ranger_transcription": _IA,
    "utils/question_reglement/transcription.py:_ligne_en_cours": _IA,
    "utils/question_reglement/texte.py:categorie": _IA,
    "utils/synthese_affaire/production.py:_preparer_avis": _IA,
    "utils/etat_descriptif_ia.py:_ranger_la_lecture": _IA,
}

_VUES: list[str] = []
_POSE: list[bool] = []


def _appels() -> list[str]:
    """Les « fichier:fonction » de l'application qui mènent à la connexion, le plus
    proche d'abord, hors des portes de la base."""
    appels = []
    for appel in reversed(traceback.extract_stack()):
        if appel.filename.startswith(_APPLICATION):
            relatif = appel.filename[len(_APPLICATION) :]
            if relatif not in _PORTES:
                appels.append(f"{relatif}:{appel.name}")
    return appels or ["hors de l'application"]


def _surveiller() -> None:
    if _POSE:
        return
    from sqlalchemy import event
    from sqlalchemy.pool import Pool

    from app import connexions_tenues

    def _prise(_connexion, _fiche, mandataire) -> None:
        #  Posé EN TÊTE des écouteurs (`insert=True`) : la connexion du moment n'est pas
        #  encore au compte de la requête.
        if connexions_tenues.tenues(connexions_tenues.pool_de(mandataire)) >= 1:
            _VUES.append(" ← ".join(_appels()[:5]))

    event.listen(Pool, "checkout", _prise, insert=True)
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
            sortie.writelines(f"{chaine}\n" for chaine in vues)
        return
    neuves = Counter(chaine for chaine in vues if chaine.split(" ← ")[0] not in SECONDES_CONNEXIONS)
    if neuves:
        pytest.fail(
            "Une requête a pris une SECONDE connexion à la base pendant qu'elle en tenait "
            "une (#3899) — quinze dans ce cas, et le site se fige. Passer la session de la "
            "requête à la lecture, ou déclarer le site dans `SECONDES_CONNEXIONS` "
            "(tests/aides_connexions.py) avec sa raison.\n"
            + "\n".join(f"  {n} × {site}" for site, n in neuves.most_common()),
            pytrace=False,
        )
