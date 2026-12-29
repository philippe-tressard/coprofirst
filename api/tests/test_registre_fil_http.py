"""Le registre servi par `GET /flux` pour une affaire urgente ou épinglée (#3653, #4339).

Le pendant HTTP de `test_registre_fil.py`, qui tient la table de vérité sans base. Le cas
signalé à l'écran le 16/12/2026 : une affaire urgente ET épinglée, qui a reçu une suite,
ne paraissait ni en « Urgences » (l'urgence cessait à la première suite) ni au bandeau
« Épinglé » (seule l'actualité y allait). Depuis #4339, l'urgence dure jusqu'à la clôture
ou au retrait de « Urgent » : aucune suite ne l'éteint.

Une affaire urgente ouverte ou épinglée échappe à la fenêtre du fil, comme une actualité (18/12/2026) :
restée sans suite plus de `_FENETRE_JOURS`, elle quittait le bandeau de l'accueil en
gardant sa pastille « 📌 Épinglé » dans la liste Dossiers.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, Ticket, TicketEvolution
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


def _suivre(moteur, ident: int, type_suite: str, jours: int = 0, nouveau_statut="en_cours") -> None:
    with Session(moteur) as s:
        s.add(
            TicketEvolution(
                ticket_id=ident,
                type=type_suite,
                contenu="<p>Relancé.</p>",
                nouveau_statut=nouveau_statut if type_suite == "etat" else None,
                cree_le=il_y_a_jours(jours),
            )
        )
        s.commit()


def _commenter(moteur, ident: int, jours: int = 0) -> None:
    _suivre(moteur, ident, "commentaire", jours)


def _au_fil(moteur, ident: int) -> bool:
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fil = http.get("/flux").json()
    return any((c.get("meta") or {}).get("ticket_id") == ident for c in fil["items"])


def test_une_affaire_epinglee_et_suivie_va_au_bandeau_epingle(moteur):
    ident = affaire_ouverte(moteur, "Badges à vérifier", epingle=True)
    _commenter(moteur, ident)

    assert _registre(moteur, ident) == "epingle"


@pytest.mark.parametrize("type_suite", ["commentaire", "reponse", "etat"])
def test_une_suite_ne_sort_pas_l_urgence_du_bandeau(moteur, type_suite):
    """Signalé à l'écran le 29/12/2026 : un accusé de réception sortait la fuite du bandeau."""
    ident = affaire_ouverte(moteur, "Fuite au sous-sol", priorite="haute", statut="en_cours")
    _suivre(moteur, ident, type_suite)

    assert _registre(moteur, ident) == "urgent"


def test_la_cloture_la_sort_du_bandeau(moteur):
    ident = affaire_ouverte(moteur, "Fuite réparée", priorite="haute", statut="résolu")
    _suivre(moteur, ident, "etat", nouveau_statut="résolu")

    assert _registre(moteur, ident) == "fil"


@pytest.mark.parametrize(
    "ensuite",
    [
        {"statut": "a_confirmer"},
        {"statut": "en_cours", "stand_by_reprise": il_y_a_jours(-10).date()},
    ],
    ids=["à confirmer", "stand-by"],
)
def test_rouverte_puis_en_attente_elle_revient_en_urgences(moteur, ensuite):
    """Close, elle quitte le bandeau ; rouverte, elle y revient — une attente n'est pas une clôture."""
    ident = affaire_ouverte(moteur, "Fuite revenue", priorite="haute", statut="résolu")
    _suivre(moteur, ident, "etat", jours=3, nouveau_statut="résolu")
    assert _registre(moteur, ident) == "fil"

    _suivre(moteur, ident, "etat", jours=2, nouveau_statut="ouvert")
    _suivre(moteur, ident, "etat", jours=1, nouveau_statut=ensuite["statut"])
    with Session(moteur) as s:
        affaire = s.get(Ticket, ident)
        for champ, valeur in ensuite.items():
            setattr(affaire, champ, valeur)
        s.commit()

    assert _registre(moteur, ident) == "urgent"


def test_le_retrait_de_l_urgence_la_sort_du_bandeau(moteur):
    ident = affaire_ouverte(moteur, "Fuite au sous-sol", priorite="haute")
    _commenter(moteur, ident)
    assert _registre(moteur, ident) == "urgent"

    with Session(moteur) as s:
        s.get(Ticket, ident).priorite = "normale"
        s.commit()

    assert _registre(moteur, ident) == "fil"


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
@pytest.mark.parametrize("suivie", [True, False])
def test_urgente_au_dela_de_la_fenetre_elle_reste_en_urgences(moteur, suivie):
    ancienne = _FENETRE_JOURS + 30
    ident = affaire_ouverte(moteur, "Fuite au sous-sol", jours=ancienne, priorite="haute")
    if suivie:
        _commenter(moteur, ident, jours=ancienne - 1)

    assert _registre(moteur, ident) == "urgent"


@heure_hostile
def test_urgente_et_close_au_dela_de_la_fenetre_elle_quitte_le_fil(moteur):
    ancienne = _FENETRE_JOURS + 30
    ident = affaire_ouverte(
        moteur, "Fuite réparée", jours=ancienne, priorite="haute", statut="résolu"
    )
    _suivre(moteur, ident, "etat", jours=ancienne - 1, nouveau_statut="résolu")

    assert not _au_fil(moteur, ident)


@heure_hostile
@pytest.mark.parametrize("jours", [0, 20, 60, _FENETRE_JOURS + 30])
def test_une_actualite_urgente_ne_dure_pas_plus_que_les_autres(moteur, jours):
    """La règle de #4339 est celle des DOSSIERS : une actualité se périme, elle ne se clôt pas."""
    #  Son archivage part de sa dernière modification : la poser au même jour.
    actualite = {
        "categorie": "actualite",
        "statut": "publie",
        "jours": jours,
        "mis_a_jour_le": il_y_a_jours(jours),
    }
    ordinaire = affaire_ouverte(moteur, "Coupure d'eau", **actualite)
    urgente = affaire_ouverte(moteur, "Coupure de gaz", priorite="haute", **actualite)

    assert _au_fil(moteur, urgente) == _au_fil(moteur, ordinaire)
    #  Cas zéro : les deux bornes, sans quoi « jamais au fil » passerait partout.
    if jours in (0, _FENETRE_JOURS + 30):
        assert _au_fil(moteur, urgente) is (jours == 0)


@heure_hostile
def test_non_epinglee_au_dela_de_la_fenetre_elle_quitte_le_fil(moteur):
    """Le témoin : la fenêtre vaut toujours pour ce qui n'est pas épinglé."""
    ancienne = _FENETRE_JOURS + 30
    ident = affaire_ouverte(moteur, "Portillon repris", jours=ancienne)
    _commenter(moteur, ident, jours=ancienne - 1)

    assert not _au_fil(moteur, ident)
