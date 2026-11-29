"""L'appairage RFC 8628 de la TV, et la COUPURE des écrans de hall (#3182, #3183).

L'écran de hall (#2770) est coupé : ses jetons sont révoqués par la 0357 (lignes gardées,
archivées), sa portée a quitté la table, et les routes que le contrat garde pour la 1.2
ne servent plus rien. Ce qui se lit ici est ce qui est REÇU (`standards/04` §14) : un
ancien jeton d'écran reçoit 401 partout, la confirmation du conseil reçoit 410.

La confirmation par le profil, ce que la TV lit et son cycle de vie : `test_televisions.py`.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth.appairage_ecran import DEMANDES_EN_COURS_MAX, INTERVALLE, purger_demandes
from app.auth.empreinte_jeton import empreinte, est_empreinte
from app.auth.jetons_appareil import PORTEES, nouveau_brut
from app.main import app
from app.models.core import RoleUtilisateur
from app.models.ecrans import AppairageEcran, Ecran, Television
from app.utils import horloge
from tests import aides_migrations
from tests.aides_base import moteur_de_test
from tests.aides_http import base_http, client_http

CS = RoleUtilisateur.conseil_syndical
_0357 = aides_migrations.charger_migration("0357")


@pytest.fixture()
def moteur(batiments):
    with base_http() as m:
        yield m


def _porteur(brut: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


def _ecran_d_avant(moteur) -> str:
    """Un écran de hall appairé AVANT la coupure, son jeton encore dans les délais."""
    brut = nouveau_brut()
    with Session(moteur) as s:
        s.add(
            Ecran(
                nom="Hall bât. 2",
                perimetre="résidence",
                empreinte=empreinte(brut),
                expire_le=horloge.maintenant() + timedelta(days=20),
            )
        )
        s.commit()
    return brut


# ── La coupure ──────────────────────────────────────────────────────────────


def test_un_ancien_jeton_d_ecran_recoit_401_partout(moteur):
    assert "ecran" not in PORTEES, "la portée de l'écran de hall est encore dans la table"
    ecran = _porteur(_ecran_d_avant(moteur))
    for chemin in ("/ecrans/moi/affiches", "/ecrans/moi/affiches/1/images/0", "/notifications"):
        assert ecran.get(chemin).status_code == 401, chemin
    #  Les lectures d'écran que le contrat garde : 401 à tout appelant, même connecté.
    conseil, _ = client_http(moteur, CS)
    assert conseil.get("/ecrans/moi/affiches").status_code == 401


def test_le_conseil_n_appaire_plus_ni_ne_voit_d_ecran(moteur):
    _ecran_d_avant(moteur)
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


def test_la_migration_archive_les_ecrans_et_se_defait():
    moteur = moteur_de_test()
    with Session(moteur) as s:
        for n in range(2):
            s.add(
                Ecran(
                    nom=f"Hall {n}",
                    perimetre="résidence",
                    empreinte=f"e{n}",
                    expire_le=horloge.maintenant() + timedelta(days=1),
                )
            )
        s.commit()

    aides_migrations.jouer_pas(moteur, _0357.upgrade)
    with Session(moteur) as s:
        coupes = s.exec(select(Ecran)).all()
        assert len(coupes) == 2, "une ligne d'écran a été supprimée"
        assert all(e.coupe_le is not None for e in coupes)
        premiere = coupes[0].coupe_le
    aides_migrations.jouer_pas(moteur, _0357.upgrade)  # rejouée : rien ne bouge
    with Session(moteur) as s:
        assert s.exec(select(Ecran)).first().coupe_le == premiere

    aides_migrations.jouer_pas(moteur, _0357.downgrade)
    with Session(moteur) as s:
        assert [e.coupe_le for e in s.exec(select(Ecran)).all()] == [None, None]
    moteur.dispose()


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
        assert s.exec(select(Ecran)).all() == [], "l'appairage a fait naître un écran de hall"


def test_une_demande_confirmee_par_le_conseil_avant_la_coupure_ne_rend_rien(moteur):
    """Une demande que le conseil a confirmée juste avant la MEP (un périmètre, aucun
    compte) ne fait plus naître d'écran : elle se perd, et la TV recommence."""
    tv = TestClient(app)
    corps = tv.post("/ecrans/appairage").json()
    with Session(moteur) as s:
        d = s.exec(select(AppairageEcran)).one()
        d.nom, d.perimetre, d.confirme_le = "Hall", "résidence", horloge.maintenant()
        s.add(d)
        s.commit()
    r = tv.post("/ecrans/appairage/jeton", json={"code_appareil": corps["code_appareil"]})
    assert (r.status_code, r.json()["detail"]) == (400, "inconnu")
    with Session(moteur) as s:
        assert s.exec(select(Ecran)).all() == []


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


def test_les_demandes_anonymes_sont_plafonnees(moteur):
    with Session(moteur) as s:
        for i in range(DEMANDES_EN_COURS_MAX):
            s.add(
                AppairageEcran(
                    empreinte_code_appareil=f"a{i}",
                    empreinte_code_court=f"c{i}",
                    expire_le=horloge.maintenant() + timedelta(minutes=5),
                )
            )
        s.commit()
    assert TestClient(app).post("/ecrans/appairage").status_code == 429
