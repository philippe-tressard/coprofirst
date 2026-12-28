"""« Non, anonyme » : des compteurs par jour, sans compte, sous un seuil (#4287).

Un « Non » donné à l'ancien texte (« plus rien n'est mesuré ») ne compte toujours rien, et la
question lui est reposée une fois.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlmodel import Session, select

from app.models.core import Utilisateur
from app.models.roles import RoleUtilisateur, StatutUtilisateur
from app.models.telemetrie import CompteurAnonyme, ErreurNavigateur, TelemetryEvent
from app.utils import horloge, mesure_anonyme, telemetrie_compte
from tests.aides_base import compte
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)

SANS_REPONSE = {"opt_out_telemetrie": True, "telemetrie_repondu_le": None}
LOT = {
    "canal": "ios",
    "appareil": "iphone",
    "events": [
        {"page": "/tickets/12?q=a", "detail": "courriel"},
        {"page": "/tickets/13"},
    ],
}


def _non_anonyme(http) -> None:
    r = http.patch(
        "/auth/me/opt-out-telemetrie", json={"opt_out_telemetrie": True, "anonyme": True}
    )
    assert r.status_code == 204, r.text


def _compteurs(moteur) -> dict[tuple[str, str], int]:
    with Session(moteur) as s:
        return {(c.categorie, c.valeur): c.total for c in s.exec(select(CompteurAnonyme)).all()}


def _lignes(moteur, modele) -> int:
    with Session(moteur) as s:
        return len(s.exec(select(modele)).all())


def test_un_non_anonyme_ne_laisse_que_des_compteurs(moteur):
    http, _ = client_http(
        moteur,
        RoleUtilisateur.résident,
        statut=StatutUtilisateur.locataire,
        **SANS_REPONSE,
    )
    _non_anonyme(http)
    for _ in range(2):
        assert http.post("/telemetry/collect", json=LOT).status_code == 204
    assert _lignes(moteur, TelemetryEvent) == 0
    assert _compteurs(moteur) == {
        ("page", "/tickets/#"): 4,
        ("profil", "locataire"): 4,
        ("acces", "ios"): 4,
        ("appareil", "iphone"): 4,
        ("batiment", "-"): 4,
    }
    lu = http.get("/auth/me").json()
    assert lu["telemetrie_muette"] is False and lu["telemetrie_question_reposee"] is False


def test_un_ancien_non_ne_compte_rien_meme_apres_avoir_ferme(moteur):
    http, _ = client_http(
        moteur,
        RoleUtilisateur.résident,
        opt_out_telemetrie=True,
        telemetrie_repondu_le=horloge.maintenant(),
        telemetrie_question="a_reposer",
    )
    erreur = {"events": [{"page": "/", "action": "error", "detail": "TypeError"}, *LOT["events"]]}
    assert http.get("/auth/me").json()["telemetrie_question_reposee"] is True
    for _ in range(2):
        lu = http.get("/auth/me").json()
        assert lu["telemetrie_muette"] is True
        assert http.post("/telemetry/collect", json=erreur).status_code == 204
        assert http.post("/auth/question-mesure/fermer").status_code == 204
    assert _compteurs(moteur) == {}
    assert _lignes(moteur, TelemetryEvent) == _lignes(moteur, ErreurNavigateur) == 0
    assert http.get("/auth/me").json()["telemetrie_question_reposee"] is False


def test_un_client_qui_n_annonce_pas_le_texte_ne_compte_rien(moteur):
    """Une app publiée montre encore « plus rien n'est mesuré » : son « Non » le reste."""
    http, moi = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    _non_anonyme(http)
    http.patch("/auth/me/opt-out-telemetrie", json={"opt_out_telemetrie": True})
    http.post("/telemetry/collect", json=LOT)
    assert _compteurs(moteur) == {}
    with Session(moteur) as s:
        assert s.get(Utilisateur, moi).telemetrie_anonyme_le is None


def _anonyme(quand) -> dict:
    return {
        "opt_out_telemetrie": True,
        "telemetrie_repondu_le": quand,
        "telemetrie_anonyme_le": quand,
    }


def _synthese(moteur) -> dict:
    with Session(moteur) as s:
        return mesure_anonyme.synthese(s, date(2020, 1, 1), "fr")


def test_rien_ne_sort_sous_cinq_comptes(moteur):
    maintenant = horloge.maintenant()
    with Session(moteur) as s:
        for _ in range(4):
            c = compte(s, **_anonyme(maintenant))
            mesure_anonyme.compter(s, c, ["/"] * 3, "site", None, maintenant)
        s.commit()
    rendu = _synthese(moteur)
    assert rendu["assez"] is False and rendu["pages"] == rendu["profils"] == rendu["acces"] == []


def test_aucun_nombre_sous_cinq_ni_retrouve_par_soustraction(moteur):
    """Huit locataires et un syndic : le syndic ne sort pas, et le total moins les locataires
    ne doit pas le redonner — la répartition entière se tait."""
    maintenant = horloge.maintenant()
    with Session(moteur) as s:
        for statut in [StatutUtilisateur.locataire] * 8 + [StatutUtilisateur.syndic]:
            c = compte(s, statut=statut, **_anonyme(maintenant))
            mesure_anonyme.compter(s, c, ["/"], "site", None, maintenant)
        mesure_anonyme.compter(s, c, ["/rare"], "ios", None, maintenant)
        s.commit()
    rendu = _synthese(moteur)
    assert rendu["assez"] is True and rendu["profils"] == []
    assert rendu["pages"] == [] and rendu["acces"] == []  # « /rare » : 1 visite
    with Session(moteur) as s:
        for _ in range(5):
            c = compte(s, statut=StatutUtilisateur.syndic, **_anonyme(maintenant))
            mesure_anonyme.compter(s, c, ["/rare"], "ios", None, maintenant)
        s.commit()
    rendu = _synthese(moteur)
    assert [x["total"] for x in rendu["profils"]] == [8, 7]
    assert [x["total"] for x in rendu["acces"]] == [9, 6]
    assert all(x["total"] >= 5 for cle in ("pages", "acces") for x in rendu[cle])


def test_plus_tard_ramene_la_question_a_la_connexion_suivante(moteur):
    for posee, reportee in telemetrie_compte.REPORTS.items():
        personne = Utilisateur(telemetrie_question=posee, derniere_connexion=datetime(2026, 12, 1))
        with Session(moteur) as s:
            telemetrie_compte.reporter_la_question(s, compte(s, telemetrie_question=posee))
        personne.telemetrie_question = reportee
        #  Un renouvellement le même jour ne la ramène pas.
        telemetrie_compte.noter_visite(personne, datetime(2026, 12, 1, 9), renouvellement=True)
        assert personne.telemetrie_question == reportee
        telemetrie_compte.noter_visite(personne, datetime(2026, 12, 2, 9), renouvellement=True)
        assert personne.telemetrie_question == posee
        personne.telemetrie_question = reportee
        telemetrie_compte.noter_visite(personne, datetime(2026, 12, 1, 9))  # une connexion
        assert personne.telemetrie_question == posee


def test_plus_tard_ne_change_rien_au_choix(moteur):
    http, moi = client_http(
        moteur, RoleUtilisateur.résident, telemetrie_question="a_poser", **SANS_REPONSE
    )
    assert http.post("/auth/question-mesure/plus-tard").status_code == 204
    lu = http.get("/auth/me").json()
    assert lu["telemetrie_question_a_poser"] is False and lu["telemetrie_a_demander"] is True


def test_la_lecture_est_reservee_a_l_administration(moteur):
    admin, _ = client_http(moteur, RoleUtilisateur.admin, **SANS_REPONSE)
    assert admin.get("/mesure-audience/anonymes").json()["pages"] == []
    resident, _ = client_http(moteur, RoleUtilisateur.résident, **SANS_REPONSE)
    assert resident.get("/mesure-audience/anonymes").status_code == 403
