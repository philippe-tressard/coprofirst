"""L'appairage RFC 8628 de la TV, et la COUPURE des écrans de hall (#3182, #3183).

L'écran de hall (#2770) est coupé : ses jetons ont été révoqués (lignes gardées,
archivées), sa portée a quitté la table, et les routes que le contrat garde pour la 1.2
ne servent plus rien. Ce qui se lit ici est ce qui est REÇU (`standards/04` §14) : un
ancien jeton d'écran reçoit 401 partout, la confirmation du conseil reçoit 410.

La confirmation par le profil, ce que la TV lit et son cycle de vie : `test_televisions.py`.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import appairage_ecran
from app.auth.appairage_ecran import INTERVALLE, purger_demandes
from app.auth.empreinte_jeton import est_empreinte
from app.auth.jetons_appareil import PORTEES
from app.main import app
from app.models.core import RoleUtilisateur
from app.models.ecrans import AppairageEcran, Television
from app.utils import horloge
from tests.aides_appareils import jeton_d_ecran_d_avant
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

CS = RoleUtilisateur.conseil_syndical


def _porteur(brut: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


# ── La coupure ──────────────────────────────────────────────────────────────


def test_un_ancien_jeton_d_ecran_recoit_401_partout(moteur):
    assert "ecran" not in PORTEES, "la portée de l'écran de hall est encore dans la table"
    ecran = _porteur(jeton_d_ecran_d_avant())
    for chemin in ("/ecrans/moi/affiches", "/ecrans/moi/affiches/1/images/0", "/notifications"):
        assert ecran.get(chemin).status_code == 401, chemin
    #  Les lectures d'écran que le contrat garde : 401 à tout appelant, même connecté.
    conseil, _ = client_http(moteur, CS)
    assert conseil.get("/ecrans/moi/affiches").status_code == 401


def test_le_conseil_n_appaire_plus_ni_ne_voit_d_ecran(moteur):
    code = TestClient(app).post("/ecrans/appairage").json()["code_court"]
    conseil, _ = client_http(moteur, CS)
    assert conseil.get("/ecrans").json() == []
    r = conseil.post("/ecrans", json={"code_court": code, "nom": "Hall", "perimetre": "résidence"})
    assert r.status_code == 410 and "profil" in r.json()["detail"]
    assert conseil.delete("/ecrans/1").status_code == 404
    #  Le code est intact : seule la personne, depuis son profil, le confirme.
    with Session(moteur) as s:
        assert s.exec(select(AppairageEcran)).one().confirme_le is None
    resident, _ = client_http(moteur, RoleUtilisateur.résident)
    assert resident.get("/ecrans").status_code == 403


# ── L'appairage RFC 8628, au service de la TV ───────────────────────────────


def test_l_appairage_rfc_8628_de_bout_en_bout(moteur):
    tv = TestClient(app)
    demande = tv.post("/ecrans/appairage")
    assert demande.status_code == 200
    corps = demande.json()
    #  Rien sur l'installation : les deux codes, la durée, l'intervalle — et rien d'autre.
    assert set(corps) == {"code_appareil", "code_court", "expire_dans", "intervalle"}
    assert corps["intervalle"] == INTERVALLE and corps["expire_dans"] == 600
    interroger = {"code_appareil": corps["code_appareil"]}
    #  Avant le geste du profil : en attente ; trop tôt ensuite : ralentir.
    r = tv.post("/ecrans/appairage/jeton", json=interroger)
    assert (r.status_code, r.json()["detail"]) == (400, "en_attente")
    r = tv.post("/ecrans/appairage/jeton", json=interroger)
    assert (r.status_code, r.json()["detail"]) == (400, "ralentir")
    #  La personne confirme — le code court se saisit sans tiret, en minuscules.
    personne, _ = client_http(moteur, RoleUtilisateur.résident)
    saisi = corps["code_court"].replace("-", "").lower()
    assert (
        personne.post("/televisions", json={"code_court": saisi, "nom": "salon"}).status_code == 201
    )
    #  Une seconde confirmation du même code ne vaut rien.
    r = personne.post("/televisions", json={"code_court": saisi, "nom": "autre"})
    assert r.status_code == 404
    with Session(moteur) as s:
        d = s.exec(select(AppairageEcran)).one()
        d.interroge_le = horloge.maintenant() - timedelta(minutes=1)
        s.add(d)
        s.commit()
    r = tv.post("/ecrans/appairage/jeton", json=interroger)
    assert r.status_code == 200 and r.json()["portee"] == "tv", r.text
    jeton = r.json()["jeton"]
    assert _porteur(jeton).get("/notifications").status_code == 200
    #  Le jeton n'est rendu qu'une fois : la demande a disparu.
    r = tv.post("/ecrans/appairage/jeton", json=interroger)
    assert (r.status_code, r.json()["detail"]) == (400, "inconnu")
    #  Rien en clair : les codes et le jeton ne vivent que par leur empreinte.
    with Session(moteur) as s:
        (t,) = s.exec(select(Television)).all()
        assert est_empreinte(t.empreinte) and t.empreinte != jeton
        assert s.exec(select(AppairageEcran)).all() == []


def test_une_demande_confirmee_par_le_conseil_avant_la_coupure_ne_rend_rien(moteur):
    """Une demande que le conseil a confirmée juste avant la MEP (un nom, aucun compte) ne
    fait naître ni écran ni TV : elle se perd, et la TV recommence."""
    tv = TestClient(app)
    corps = tv.post("/ecrans/appairage").json()
    with Session(moteur) as s:
        d = s.exec(select(AppairageEcran)).one()
        d.nom, d.confirme_le = "Hall", horloge.maintenant()
        s.add(d)
        s.commit()
    r = tv.post("/ecrans/appairage/jeton", json={"code_appareil": corps["code_appareil"]})
    assert (r.status_code, r.json()["detail"]) == (400, "inconnu")
    with Session(moteur) as s:
        assert s.exec(select(Television)).all() == []


def test_une_demande_echue_ne_se_confirme_plus_et_se_purge(moteur):
    code = TestClient(app).post("/ecrans/appairage").json()["code_court"]
    with Session(moteur) as s:
        d = s.exec(select(AppairageEcran)).one()
        d.expire_le = horloge.maintenant() - timedelta(seconds=1)
        s.add(d)
        s.commit()
    personne, _ = client_http(moteur, RoleUtilisateur.résident)
    assert (
        personne.post("/televisions", json={"code_court": code, "nom": "salon"}).status_code == 404
    )
    with Session(moteur) as s:
        assert purger_demandes(s, horloge.maintenant()) == 1


def _remplir(moteur, combien: int, **champs) -> None:
    with Session(moteur) as s:
        for i in range(combien):
            s.add(
                AppairageEcran(
                    empreinte_code_appareil=f"a{i}",
                    empreinte_code_court=f"c{i}",
                    cree_le=horloge.maintenant() - timedelta(minutes=5) + timedelta(seconds=i),
                    expire_le=horloge.maintenant() + timedelta(minutes=5),
                    **champs,
                )
            )
        s.commit()


def test_des_demandes_anonymes_n_empechent_pas_une_tv(moteur, monkeypatch):
    """La table reste bornée, et c'est la plus ancienne demande que personne n'a confirmée qui
    laisse sa place — jamais celle d'une TV confirmée, ni la nouvelle."""
    monkeypatch.setattr(appairage_ecran, "DEMANDES_EN_COURS_MAX", 5)
    _remplir(moteur, 5)
    with Session(moteur) as s:
        plus_ancienne = s.exec(select(AppairageEcran).order_by(AppairageEcran.cree_le)).first()
        plus_ancienne.confirme_le = horloge.maintenant()
        s.add(plus_ancienne)
        s.commit()
    code = TestClient(app).post("/ecrans/appairage")
    assert code.status_code == 200, code.text
    with Session(moteur) as s:
        restantes = {d.empreinte_code_appareil for d in s.exec(select(AppairageEcran))}
    assert len(restantes) == 5
    assert "a0" in restantes and "a1" not in restantes
    personne, _ = client_http(moteur, RoleUtilisateur.résident)
    r = personne.post(
        "/televisions", json={"code_court": code.json()["code_court"], "nom": "salon"}
    )
    assert r.status_code < 300, r.text


def test_une_table_toute_confirmee_refuse_sans_rien_retirer(moteur, monkeypatch):
    monkeypatch.setattr(appairage_ecran, "DEMANDES_EN_COURS_MAX", 3)
    _remplir(moteur, 3, confirme_le=horloge.maintenant())
    assert TestClient(app).post("/ecrans/appairage").status_code == 429
    with Session(moteur) as s:
        assert len(s.exec(select(AppairageEcran)).all()) == 3
