"""La suite pytest jouée avec l'horloge de l'application AVANCÉE (#4464).

POURQUOI. Un essai qui juge une date posée au jour réel reste vert jusqu'à cette date, puis
bloque toute PR : l'échéance d'une assurance l'a fait le 01/01/2027. La suite de navigateur se
joue deux ans plus tard depuis #3306 ; celle-ci aussi, la nuit seulement (`ci.yml`).

Chargé par `mesure-postgresql.sh` quand `PYTEST_AVANCE_JOURS` est posée, jamais sinon. Il change
le CORPS de `horloge.maintenant`, comme `aides_horloge.figer` : les `default_factory` déjà
importés suivent, et `aujourd_hui()` en découle.

CE QUI NE BOUGE PAS : l'horloge de la machine, celle de PostgreSQL, et ce que lisent les
bibliothèques (PyJWT). Un essai y lit l'heure par `horloge`, pas par `datetime.now()` ni
`time.time()` ; celui dont c'est l'objet de confronter les deux se déclare ci-dessous.

UN SEUL FUSEAU SUFFIT : le jour de l'application est celui de Paris quel que soit le fuseau de
la machine (`horloge.aujourd_hui`). Seul un `date.today()` d'essai en dépend, entre minuit et
deux heures à Paris ; le passage de nuit part après 4 h.
"""

from __future__ import annotations

import os

import jwt
import pytest

from app.utils import horloge

#: En dessous, le prochain changement d'année ne serait pas franchi depuis tout jour.
AVANCE_MINIMALE = 367

#: Essai → (ce qui échoue à l'heure avancée, pourquoi c'est attendu). L'échec est EXIGÉ : le jour
#: où l'essai passe, ou tombe autrement, la nuit rougit et la ligne se retire ou se revoit.
ECHECS_ATTENDUS: dict[str, tuple[type[BaseException], str]] = {
    "tests/test_horloge.py::test_maintenant_est_en_utc": (
        AssertionError,
        "confronte l'horloge de l'application à celle de la machine",
    ),
    "tests/test_schemas_jetables_perimes.py::test_le_nom_d_un_schema_jetable_porte_son_heure": (
        AssertionError,
        "le nom d'un schéma porte l'heure du serveur PostgreSQL",
    ),
    "tests/test_schemas_jetables_perimes.py::"
    "test_un_schema_pose_sous_une_horloge_figee_n_est_pas_perime": (
        AssertionError,
        "le nom d'un schéma porte l'heure du serveur PostgreSQL",
    ),
    "tests/test_remontees_bug.py::test_le_ticket_s_ouvre_dans_le_depot_prive": (
        jwt.ImmatureSignatureError,
        "PyJWT juge à l'heure de la machine un jeton émis à celle de l'application",
    ),
    "tests/test_security_txt.py::test_l_echeance_n_est_pas_proche": (
        AssertionError,
        "rappel voulu : il rougit trente jours avant l'échéance du fichier (#4466)",
    ),
}


def jours_d_avance(texte: str) -> int:
    """PURE. « 730 » → 730. Toute autre forme, ou trop peu, est une erreur : jamais zéro."""
    if not texte.isdecimal() or int(texte) < AVANCE_MINIMALE:
        raise ValueError(f"PYTEST_AVANCE_JOURS={texte!r} : au moins {AVANCE_MINIMALE} jours")
    return int(texte)


def avancer(jours: int) -> None:
    horloge._AVANCE_JOURS = jours
    horloge._timedelta = __import__("datetime").timedelta

    def avancee():
        return datetime.now(timezone.utc).replace(tzinfo=None) + _timedelta(days=_AVANCE_JOURS)  # noqa: F821

    horloge.maintenant.__code__ = avancee.__code__


def pytest_configure(config):
    try:
        avancer(jours_d_avance(os.environ.get("PYTEST_AVANCE_JOURS", "")))
    except ValueError as erreur:
        raise pytest.UsageError(f"suite avancée : {erreur}") from erreur


def pytest_report_header():
    return f"Horloge de l'application avancée : {horloge.maintenant():%d/%m/%Y %H:%M} UTC"


def pytest_collection_modifyitems(items):
    for item in items:
        if attendu := ECHECS_ATTENDUS.get(item.nodeid):
            exception, raison = attendu
            item.add_marker(pytest.mark.xfail(raises=exception, reason=raison, strict=True))
