"""Le routeur `courriels_affaires` — l'onglet « Courriels » d'Espace CS (05/10/2026).

Qui lit le journal des relèves, et combien de lignes.

## 🔴 Pourquoi

Un transfert a été refusé (`TK-E000066` pour `TK-E00066`) et n'est resté visible
que de l'administrateur, dans Paramétrage › SMTP. Le journal est désormais lu par
le conseil syndical — mais **l'adresse d'un expéditeur est une donnée
personnelle** : le conseil n'en lit que le nom.

La vraie authentification est employée (`aides_http`) : un test qui surcharge
`require_cs_or_admin` ne verrait pas qu'un résident passe la porte.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session

from app.models.core import ConfigSite, RoleUtilisateur
from app.models.courriel import CourrielAClasser, CourrielReleve
from app.utils import horloge
from app.utils.courriel_journal import (
    AFFICHES_MAX,
    AFFICHES_PAR_DEFAUT,
    CLE_AFFICHES,
    nombre_affiche,
)
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.usefixtures("heure_hostile")

_ROUTE = "/courriels-affaires"
_EXPEDITEUR = "Gestionnaire <gestion@syndic.exemple.test>"


def _poser(moteur, n: int) -> None:
    maintenant = horloge.maintenant()
    with Session(moteur) as session:
        for i in range(n):
            session.add(
                CourrielReleve(
                    releve_le=maintenant - timedelta(minutes=n - i),
                    expediteur=_EXPEDITEUR,
                    objet=f"Message {i}",
                    decision="refuse",
                    motif="essai",
                )
            )
        session.commit()


def _regler(moteur, valeur: str) -> None:
    with Session(moteur) as session:
        session.add(ConfigSite(cle=CLE_AFFICHES, valeur=valeur))
        session.commit()


def test_un_anonyme_et_un_resident_sont_refuses():
    with base_http() as moteur:
        assert client_http(moteur, None)[0].get(_ROUTE).status_code == 401
        resident = client_http(moteur, RoleUtilisateur.résident)[0]
        assert resident.get(_ROUTE).status_code == 403


def test_le_conseil_lit_le_NOM_de_l_expediteur_pas_son_adresse():
    with base_http() as moteur:
        _poser(moteur, 1)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        reponse = http.get(_ROUTE)
        assert reponse.status_code == 200, reponse.text
        ligne = reponse.json()["messages"][0]
        assert ligne["expediteur"] == "Gestionnaire"
        assert "syndic.exemple.test" not in reponse.text


def test_l_administrateur_lit_l_adresse_en_entier():
    with base_http() as moteur:
        _poser(moteur, 1)
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        assert http.get(_ROUTE).json()["messages"][0]["expediteur"] == _EXPEDITEUR


def test_le_parametre_borne_la_liste_et_la_plus_recente_vient_d_abord():
    with base_http() as moteur:
        _poser(moteur, 30)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

        defaut = http.get(_ROUTE).json()
        assert defaut["limite"] == AFFICHES_PAR_DEFAUT == len(defaut["messages"])
        assert defaut["messages"][0]["objet"] == "Message 29", "le plus récent d'abord"

        _regler(moteur, "5")
        assert len(http.get(_ROUTE).json()["messages"]) == 5


def test_une_valeur_illisible_ou_hors_bornes_retombe_sur_une_valeur_sure():
    with base_http() as moteur:
        for brut, attendu in (
            ("abc", AFFICHES_PAR_DEFAUT),
            ("", AFFICHES_PAR_DEFAUT),
            ("0", 1),
            ("-4", 1),
            ("100000", AFFICHES_MAX),
        ):
            with Session(moteur) as session:
                ligne = session.get(ConfigSite, CLE_AFFICHES)
                if ligne:
                    ligne.valeur = brut
                else:
                    ligne = ConfigSite(cle=CLE_AFFICHES, valeur=brut)
                session.add(ligne)
                session.commit()
                assert nombre_affiche(session) == attendu, brut


def _message(moteur, objet: str, decision: str, *, jours: int = 0, classement: str | None = None):
    """Une ligne du journal, et le message à classer qui l'accompagne s'il y en a un."""
    with Session(moteur) as session:
        ligne = CourrielReleve(
            releve_le=il_y_a_jours(jours),
            expediteur=_EXPEDITEUR,
            objet=objet,
            decision=decision,
            motif="essai",
            affaire="TK-570894" if decision == "accepte" else None,
        )
        session.add(ligne)
        session.flush()
        if classement:
            session.add(CourrielAClasser(releve_id=ligne.id, objet=objet, statut=classement))
        session.commit()


def _objets(http, **criteres) -> list[str]:
    reponse = http.get(_ROUTE, params=criteres)
    assert reponse.status_code == 200, reponse.text
    return [m["objet"] for m in reponse.json()["messages"]]


def test_un_message_a_classer_reste_montre_au_dela_de_la_limite():
    """29/12/2026 : le message en attente était au 22e rang d'une liste de 20 (#4428)."""
    with base_http() as moteur:
        _message(moteur, "Portillon", "a_classer", jours=30, classement="a_classer")
        _message(moteur, "Déjà classé", "a_classer", jours=31, classement="rattache")
        _poser(moteur, 25)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        objets = _objets(http)
        assert len(objets) == AFFICHES_PAR_DEFAUT + 1
        assert objets[-1] == "Portillon", "à sa date, après les plus récents"


def test_la_recherche_lit_tout_le_journal_sans_accents():
    with base_http() as moteur:
        _message(moteur, "Dégât des eaux", "refuse", jours=40)
        _poser(moteur, 25)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        assert _objets(http, q="EAUX degat") == ["Dégât des eaux"]
        assert _objets(http, q="degat toiture") == []


def test_le_verdict_suit_ce_que_l_ecran_affiche():
    with base_http() as moteur:
        _message(moteur, "Au fil", "accepte")
        _message(moteur, "En attente", "a_classer", jours=1, classement="a_classer")
        _message(moteur, "Rattaché", "a_classer", jours=2, classement="rattache")
        _message(moteur, "Écarté", "a_classer", jours=3, classement="ecarte")
        _message(moteur, "Prospectus", "ignore", jours=4)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        assert _objets(http, verdict="a_classer") == ["En attente"]
        assert _objets(http, verdict="accepte") == ["Au fil", "Rattaché"]
        assert _objets(http, verdict="ignore") == ["Écarté", "Prospectus"]
        assert _objets(http, verdict="accepte", q="#TK-570894") == ["Au fil"]
        assert http.get(_ROUTE, params={"verdict": "inconnu"}).status_code == 422


def test_le_conseil_ne_retrouve_pas_un_message_par_l_adresse():
    """Un compte de résultats lui dirait qu'une adresse, qu'il ne voit pas, a écrit."""
    with base_http() as moteur:
        _message(moteur, "Relevé", "accepte")
        conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        assert _objets(conseil, q="syndic.exemple.test") == []
        assert _objets(conseil, q="gestionnaire") == ["Relevé"]
        admin, _ = client_http(moteur, RoleUtilisateur.admin)
        assert _objets(admin, q="syndic.exemple.test") == ["Relevé"]


def test_une_recherche_est_plafonnee_et_dit_son_plafond():
    with base_http() as moteur:
        _poser(moteur, AFFICHES_MAX + 5)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        corps = http.get(_ROUTE, params={"q": "message"}).json()
        assert corps["limite"] == AFFICHES_MAX == len(corps["messages"])
        assert corps["messages"][0]["objet"] == f"Message {AFFICHES_MAX + 4}"
