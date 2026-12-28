"""Un mois se compte en PERSONNES, une fois, et ne bouge plus (#4263, 28/12/2026).

L'écran disait « 58 utilisateurs uniques » d'un mois où quinze comptes étaient venus : il
additionnait les uniques de chaque jour. Le vrai nombre se compte à la fin du mois sur la
présence mensuelle, et se garde sans compte ; un mois mal couvert n'en a pas.

Jeu fictif : G gère le site, A et B sont résidents.
"""

from datetime import datetime

import pytest
from sqlmodel import Session, delete, select

from app.models.core import ConfigSite, HistoriqueTelemetrie, RoleUtilisateur
from app.models.telemetrie import (
    PAGE_TOTAL,
    PresenceMensuelle,
    TelemetryDaily,
    TelemetryEvent,
    TelemetryMonthly,
)
from app.utils import horloge, telemetry_aggregation
from app.utils.telemetrie_compte import effacer_telemetrie
from app.utils.telemetrie_presence import ACTION_VENUS
from tests.aides_base import compte
from tests.aides_http import base_http, client_http

G, A, B = 7, 8, 9
#: Le 2 décembre, 4 h à Paris : la nuit qui suit la fin de novembre.
APRES_NOVEMBRE = datetime(2026, 12, 2, 3)


class Banc:
    """Une base, une horloge qu'on avance, la nuit et l'écran de l'administrateur."""

    def __init__(self, moteur, http, monkeypatch):
        self.moteur, self.http, self.monkeypatch = moteur, http, monkeypatch

    def le(self, instant: datetime) -> "Banc":
        self.monkeypatch.setattr(horloge, "maintenant", lambda: instant)
        return self

    def poser(self, *lignes) -> None:
        with Session(self.moteur) as s:
            s.add_all(lignes)
            s.commit()

    def nuit(self) -> None:
        assert telemetry_aggregation.run_telemetry_aggregation()["erreurs"] == []

    def annee(self, filtre: str = "avec") -> tuple[dict, dict | None]:
        """Les uniques de chaque bâton, et le record du mois."""
        reponse = self.http.get(f"/telemetry/dashboard?scope=annee&gestionnaire={filtre}")
        assert reponse.status_code == 200, reponse.text
        d = reponse.json()
        return {b["label"]: b["uniques"] for b in d["chart"]}, d["kpi"]["record_mois"]

    def comptes_figes(self) -> set[tuple]:
        with Session(self.moteur) as s:
            lignes = s.exec(select(TelemetryMonthly).where(TelemetryMonthly.action == ACTION_VENUS))
            return {(r.mois, r.gestionnaire, r.utilisateurs_uniques) for r in lignes}


@pytest.fixture()
def banc(monkeypatch):
    with base_http() as moteur:
        monkeypatch.setattr("app.database.engine", moteur)
        http, _ = client_http(moteur, RoleUtilisateur.admin)
        b = Banc(moteur, http, monkeypatch)
        with Session(moteur) as s:
            compte(s, id=G, roles_json="admin")
            for ident in (A, B):
                compte(s, id=ident)
            s.add(ConfigSite(cle="site_manager_user_id", valeur=str(G)))
            s.commit()
        yield b


def _vue(user_id, jour: int, mois: int = 11) -> TelemetryEvent:
    return TelemetryEvent(user_id=user_id, page="/faq", cree_le=datetime(2026, mois, jour, 10))


def _agregats(mois: str, uniques: int, jours=("10",)) -> list:
    """Un mois agrégé avant ce lot : ses jours, et leur cumul sous le nom d'uniques."""
    commun = {"page": PAGE_TOTAL, "total": 50, "gestionnaire": False}
    return [
        *(
            TelemetryDaily(jour=f"{mois}-{j}", utilisateurs_uniques=uniques, **commun)
            for j in jours
        ),
        *(
            TelemetryMonthly(
                mois=mois, utilisateurs_uniques=uniques * len(jours), **{**commun, "page": page}
            )
            for page in (PAGE_TOTAL, "/faq")
        ),
    ]


def _presences(mois: str, *comptes: int) -> list:
    return [PresenceMensuelle(mois=mois, user_id=c) for c in comptes]


def _novembre() -> list:
    """G vient dix jours, A trois, B un seul : quatorze passages, trois personnes."""
    return [*(_vue(G, j) for j in range(10, 20)), *(_vue(A, j) for j in (12, 13, 14)), _vue(B, 30)]


def test_un_mois_termine_compte_des_personnes_pas_des_passages(banc):
    banc.le(APRES_NOVEMBRE).poser(*_novembre())
    banc.nuit()
    assert banc.annee() == ({"2026-11": 3}, {"mois": "2026-11", "uniques": 3})


def test_le_filtre_du_gestionnaire_vaut_pour_les_personnes(banc):
    banc.le(APRES_NOVEMBRE).poser(*_novembre())
    banc.nuit()
    assert banc.comptes_figes() == {("2026-11", True, 1), ("2026-11", False, 2)}
    assert banc.annee("sans") == ({"2026-11": 2}, {"mois": "2026-11", "uniques": 2})


def test_un_refus_apres_coup_ne_reecrit_pas_un_mois_passe(banc):
    """Sa présence s'efface, son nombre reste ; et la nuit suivante ne le recompte pas."""
    banc.le(APRES_NOVEMBRE).poser(*_novembre())
    banc.nuit()
    with Session(banc.moteur) as s:
        effacer_telemetrie(s, A)
        s.commit()
        assert not s.exec(select(PresenceMensuelle).where(PresenceMensuelle.user_id == A)).all()
    banc.le(datetime(2026, 12, 3, 3)).nuit()
    assert banc.annee()[0] == {"2026-11": 3}
    with Session(banc.moteur) as s:  # le mois se rebâtit depuis le journalier : pas son nombre
        telemetry_aggregation._agreger_mois(s, "2026-11")
        s.commit()
    assert banc.annee()[0] == {"2026-11": 3}


def test_un_refus_pendant_le_mois_ne_compte_plus_la_personne(banc):
    banc.le(datetime(2026, 11, 25, 3)).poser(*(_vue(c, 20) for c in (G, A, B)))
    banc.nuit()
    with Session(banc.moteur) as s:
        effacer_telemetrie(s, A)
        s.commit()
    banc.le(APRES_NOVEMBRE).nuit()
    #  Le jour de pointe en avait trois : le mois ne les a plus, il n'affirme rien.
    assert banc.annee() == ({"2026-11": None}, None)


def test_le_compte_ne_garde_aucun_identifiant(banc):
    banc.le(APRES_NOVEMBRE).poser(*_novembre())
    banc.nuit()
    with Session(banc.moteur) as s:
        lignes = s.exec(select(TelemetryMonthly).where(TelemetryMonthly.action == ACTION_VENUS))
        for ligne in lignes.all():
            assert set(ligne.model_dump(exclude={"id"})) == {
                "mois",
                "page",
                "action",
                "utilisateurs_uniques",
                "total",
                "gestionnaire",
            }
            assert ligne.page == PAGE_TOTAL and ligne.total == 0


def test_les_mois_d_avant_le_lot_se_comptent_s_ils_sont_couverts(banc):
    """La présence est née en septembre, la mesure en août : septembre est entamé, octobre
    entier. Un cumul ne passe jamais pour des personnes."""
    banc.le(APRES_NOVEMBRE).poser(
        *_agregats("2026-08", 4),
        *_agregats("2026-09", 2, jours=("10", "11", "12")),
        *_agregats("2026-10", 2, jours=("10", "11", "12")),
        *_presences("2026-09", G, A),
        *_presences("2026-10", G, A, B),
    )
    assert banc.annee() == ({"2026-08": None, "2026-09": None, "2026-10": None}, None)
    banc.nuit()
    assert banc.annee() == (
        {"2026-08": None, "2026-09": None, "2026-10": 3},
        {"mois": "2026-10", "uniques": 3},
    )


def test_un_mois_ou_il_manque_du_monde_reste_sans_nombre(banc):
    """Un seul jour en a compté trois, la présence n'en garde que deux : elle ne suffit pas."""
    banc.le(APRES_NOVEMBRE).poser(
        *_agregats("2026-09", 1), *_presences("2026-09", A),
        *_agregats("2026-10", 3), *_presences("2026-10", G, A),
    )  # fmt: skip
    banc.nuit()
    assert banc.annee()[0] == {"2026-09": 1, "2026-10": None}


def test_une_installation_neuve_compte_des_son_premier_mois_mesure(banc):
    """Un premier mois sans accord (aucun compte rattaché) n'entame pas le suivant."""
    banc.le(APRES_NOVEMBRE).poser(
        *_agregats("2026-09", 0), *_agregats("2026-10", 1), *_presences("2026-10", A)
    )
    banc.nuit()
    assert banc.annee()[0] == {"2026-09": None, "2026-10": 1}


def test_le_mois_en_cours_joint_la_presence_et_les_evenements(banc):
    """Le 31, la purge a entamé le 1ᵉʳ : qui n'est venu que ce jour-là ne se lit plus que
    dans la présence. Et les visites d'aujourd'hui, que dans les évènements."""
    banc.le(datetime(2026, 12, 31, 14)).poser(
        *_presences("2026-12", G, A),
        _vue(A, 20, mois=12),
        _vue(B, 31, mois=12),
        TelemetryDaily(jour="2026-12-20", page="/faq", total=1, gestionnaire=False),
        TelemetryDaily(jour="2026-12-20", page=PAGE_TOTAL, total=1, gestionnaire=False),
        TelemetryDaily(jour="2026-12-19", page=PAGE_TOTAL, total=1, gestionnaire=True),
    )
    assert banc.annee() == ({"2026-12": 3}, {"mois": "2026-12", "uniques": 3})
    assert banc.annee("sans") == ({"2026-12": 2}, {"mois": "2026-12", "uniques": 2})


def test_un_mois_fini_que_la_nuit_n_a_pas_encore_agrege_n_est_pas_un_trou(banc):
    """Le 1ᵉʳ du mois, avant 2 h."""
    banc.le(datetime(2026, 11, 30, 23, 30)).poser(
        *_presences("2026-11", A), _vue(A, 20), _vue(B, 30)
    )
    assert banc.annee()[1] == {"mois": "2026-11", "uniques": 2}


def test_un_journalier_en_echec_remet_le_compte_a_la_nuit_suivante(banc, monkeypatch):
    """Figé sans ses derniers jours, un mois resterait faux dix ans."""
    banc.le(APRES_NOVEMBRE).poser(*_agregats("2026-10", 1), *_presences("2026-10", A))
    with monkeypatch.context() as m:
        m.setattr(telemetry_aggregation, "_jours_a_agreger", lambda *_: 1 / 0)
        assert telemetry_aggregation.run_telemetry_aggregation()["erreurs"]
    assert banc.comptes_figes() == set()
    banc.nuit()
    assert {m for m, *_ in banc.comptes_figes()} == {"2026-10"}


def test_un_mois_ecarte_ne_se_compte_pas_quand_ses_jours_se_purgent(banc):
    """Un an après, la purge a retiré son jour de pointe : rien ne le contredit plus."""
    banc.le(datetime(2027, 10, 21, 3)).poser(
        *_agregats("2026-10", 3, jours=("10",)),
        *_agregats("2026-10", 1, jours=("28",))[:1],
        *_presences("2026-10", G, A),
    )
    banc.nuit()
    banc.le(datetime(2027, 10, 22, 3)).nuit()
    assert banc.comptes_figes() == set()


def test_un_mois_en_attente_se_compte_au_demarrage_pas_a_la_nuit(banc):
    """Le jour de la mise en ligne, sinon, l'écran attend 2 h. Et un mois mal couvert ne
    fait pas rejouer l'agrégation à chaque démarrage."""
    banc.le(APRES_NOVEMBRE).poser(*_novembre())
    banc.nuit()
    with Session(banc.moteur) as s:
        s.add(HistoriqueTelemetrie(statut="succes", noeud="essai"))
        s.commit()
        assert telemetry_aggregation.derniere_agregation_ou_rejeu(s) is not None
        s.exec(delete(TelemetryMonthly).where(TelemetryMonthly.action == ACTION_VENUS))
        s.commit()
        assert telemetry_aggregation.derniere_agregation_ou_rejeu(s) is None
        effacer_telemetrie(s, A)
        effacer_telemetrie(s, B)
        s.commit()
        assert telemetry_aggregation.derniere_agregation_ou_rejeu(s) is not None


def test_le_cumul_reste_intact_et_se_rebatit_du_journalier(banc):
    """Revenir à l'image d'avant ne demande aucune restauration : le nombre s'AJOUTE à côté
    du cumul, qui n'est jamais réécrit, et qui se recalcule de toute façon du journalier."""

    def cumul() -> dict[str, int]:
        with Session(banc.moteur) as s:
            lignes = s.exec(select(TelemetryMonthly).where(TelemetryMonthly.action != ACTION_VENUS))
            return {r.mois: r.utilisateurs_uniques for r in lignes if r.page == PAGE_TOTAL}

    jours = ("10", "11", "12")
    banc.le(APRES_NOVEMBRE).poser(
        *_agregats("2026-09", 1),
        *_agregats("2026-10", 2, jours),
        *_presences("2026-09", A),
        *_presences("2026-10", G, A),
    )
    banc.nuit()
    assert ("2026-10", True, 1) in banc.comptes_figes() and cumul() == {"2026-09": 1, "2026-10": 6}
    with Session(banc.moteur) as s:
        #  Le démarrage suivant n'a plus rien à écrire.
        assert telemetry_aggregation.telemetrie_presence.mois_a_compter(s, APRES_NOVEMBRE) == {}
        telemetry_aggregation._agreger_mois(s, "2026-10")
        s.commit()
    assert cumul() == {"2026-09": 1, "2026-10": 6}
