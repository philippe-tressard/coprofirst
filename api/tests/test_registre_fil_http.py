"""Le registre servi par `GET /flux` pour une affaire épinglée (#3653).

Le pendant HTTP de `test_registre_fil.py`, qui tient la table de vérité sans base. Le cas
signalé à l'écran le 16/12/2026 : une affaire urgente ET épinglée, qui a reçu une suite,
ne paraissait ni en « Urgences » (l'urgence cesse à la première suite) ni au bandeau
« Épinglé » (seule l'actualité y allait). Elle y va désormais ; close, elle retourne au fil.

Et une affaire épinglée échappe à la fenêtre du fil, comme une actualité (18/12/2026) :
restée sans suite plus de `_FENETRE_JOURS`, elle quittait le bandeau de l'accueil en
gardant sa pastille « 📌 Épinglé » dans la liste Dossiers.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, TicketEvolution
from app.routers.flux import _FENETRE_JOURS
from tests.aides_http import client_http
from tests.aides_horloge import il_y_a_jours
from tests.aides_suivi import affaire_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

#  Les anciennetés au-delà de la fenêtre se posent en jours civils (`il_y_a_jours`) : ces
#  tests-là se rejouent à l'heure hostile (`test_anciennete_jours_civils.py`).
heure_hostile = pytest.mark.usefixtures("heure_hostile")


def _registre(moteur, ident: int) -> str:
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fil = http.get("/flux").json()
    (carte,) = [c for c in fil["items"] if (c.get("meta") or {}).get("ticket_id") == ident]
    return carte["registre"]


def _commenter(moteur, ident: int, jours: int = 0) -> None:
    with Session(moteur) as s:
        s.add(
            TicketEvolution(
                ticket_id=ident,
                type="commentaire",
                contenu="<p>Relancé.</p>",
                cree_le=il_y_a_jours(jours),
            )
        )
        s.commit()


def _au_fil(moteur, ident: int) -> bool:
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fil = http.get("/flux").json()
    return any((c.get("meta") or {}).get("ticket_id") == ident for c in fil["items"])


def test_une_affaire_epinglee_et_suivie_va_au_bandeau_epingle(moteur):
    ident = affaire_ouverte(moteur, "Badges à vérifier", priorite="haute", epingle=True)
    _commenter(moteur, ident)

    assert _registre(moteur, ident) == "epingle"


def test_urgente_sans_suite_elle_reste_en_urgences(moteur):
    ident = affaire_ouverte(moteur, "Badges à vérifier", priorite="haute", epingle=True)

    assert _registre(moteur, ident) == "urgent"


def test_close_elle_retourne_au_fil(moteur):
    ident = affaire_ouverte(moteur, "Badges vérifiés", epingle=True, statut="résolu")
    _commenter(moteur, ident)

    assert _registre(moteur, ident) == "fil"


@heure_hostile
def test_epinglee_au_dela_de_la_fenetre_elle_reste_au_bandeau(moteur):
    ancienne = _FENETRE_JOURS + 30
    ident = affaire_ouverte(moteur, "Portillon à reprendre", jours=ancienne, epingle=True)
    _commenter(moteur, ident, jours=ancienne - 1)

    assert _registre(moteur, ident) == "epingle"


@heure_hostile
def test_epinglee_sans_suite_au_dela_de_la_fenetre_elle_reste_au_bandeau(moteur):
    ident = affaire_ouverte(
        moteur, "Portillon à reprendre", jours=_FENETRE_JOURS + 30, epingle=True
    )

    assert _registre(moteur, ident) == "epingle"


@heure_hostile
def test_non_epinglee_au_dela_de_la_fenetre_elle_quitte_le_fil(moteur):
    """Le témoin : la fenêtre vaut toujours pour ce qui n'est pas épinglé."""
    ancienne = _FENETRE_JOURS + 30
    ident = affaire_ouverte(moteur, "Portillon repris", jours=ancienne)
    _commenter(moteur, ident, jours=ancienne - 1)

    assert not _au_fil(moteur, ident)
