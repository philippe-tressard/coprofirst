"""Le badge d'un prestataire — ni lot, ni compte : une fiche du carnet (18/12/2026).

> « Certains prestataires, par exemple le ménage et la maintenance des ascenseurs, ont
>   des badges. […] ils n'ont pas de lots ni d'accès à l'application. »

Ce que le fichier tient, par de VRAIES requêtes quand c'est un geste :

1. le conseil enregistre un badge pour un prestataire, sans lot ni porteur ; la liste
   nomme l'entreprise et sert sa fiche ; l'export le dit ;
2. le prestataire est EXCLUSIF du lot et du porteur, à la création comme à la
   correction ; le désigner détache l'objet de son lot ;
3. une fiche archivée ou inconnue refuse la saisie ;
4. le constat ne juge pas ce badge sur des lots, exige encore les accès fixes, et
   signale le badge actif d'un prestataire archivé ;
5. personne ne le voit dans « Mes lots & accès » : il n'a pas de porteur.

Entreprises, codes et comptes fictifs.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.acces import Telecommande, Vigik
from app.models.copropriete import NatureLot
from app.models.core import RoleUtilisateur
from app.models.prestataires import Prestataire
from app.utils import acces_constats, acces_constats_telecommandes
from app.utils.porteurs_acces import porteurs
from tests.aides_badges import TYPES, _compte, _lier, lot_de_nature
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.avec_base

_LISTE = {"vigik": "vigiks", "telecommande": "telecommandes"}
_MES = {"vigik": "mes-vigiks", "telecommande": "mes-telecommandes"}


def _prestataire(session: Session, nom: str, actif: bool = True) -> Prestataire:
    fiche = Prestataire(nom=nom, specialite="Nettoyage", actif=actif)
    session.add(fiche)
    session.commit()
    session.refresh(fiche)
    return fiche


# ── 1. Enregistrer, lister, exporter ──────────────────────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_conseil_enregistre_le_badge_d_un_prestataire(type_acces):
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            fiche_id = _prestataire(s, "Entretien Alpha").id
        cree = http.post(
            f"/acces/admin/{type_acces.cle}",
            json={"code": "PR-1", "prestataire_id": fiche_id, "perimetre_cible": []},
        )
        assert cree.status_code == 201, cree.text
        servi = cree.json()
        assert servi["prestataire_id"] == fiche_id
        assert (servi["lot_id"], servi["porteur_id"]) == (None, None)
        assert servi["porteur_nom"] == "Entretien Alpha"

        liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
        assert next(a for a in liste if a["code"] == "PR-1")["porteur_nom"] == "Entretien Alpha"

        export = http.get(f"/acces/admin/{type_acces.cle}/export.csv").text
        assert "Entretien Alpha (prestataire)" in export


# ── 2. Exclusif du lot et du porteur ──────────────────────────────────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_un_badge_de_prestataire_n_a_ni_lot_ni_porteur(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            fiche_id = _prestataire(s, "Ascenseurs Beta").id
        refuse = http.post(
            f"/acces/admin/{type_acces.cle}",
            json={"code": "PR-2", "prestataire_id": fiche_id, "porteur_id": ident},
        )
        assert refuse.status_code == 422
        rien = http.post(f"/acces/admin/{type_acces.cle}", json={"code": "PR-3"})
        assert rien.status_code == 422

        #  Un badge EN MAIN passe au prestataire : son porteur le quitte.
        badge = http.post(
            f"/acces/admin/{type_acces.cle}", json={"code": "PR-4", "porteur_id": ident}
        ).json()
        passe = http.patch(
            f"/acces/admin/{type_acces.cle}/{badge['id']}",
            json={"prestataire_id": fiche_id, "lot_id": 0},
        ).json()
        assert (passe["prestataire_id"], passe["porteur_id"]) == (fiche_id, None)

        #  Lui redonner un porteur sans délier le prestataire : refusé.
        melange = http.patch(
            f"/acces/admin/{type_acces.cle}/{badge['id']}", json={"porteur_id": ident}
        )
        assert melange.status_code == 422
        #  Délier (0) puis rattacher : accepté.
        rendu = http.patch(
            f"/acces/admin/{type_acces.cle}/{badge['id']}",
            json={"prestataire_id": 0, "porteur_id": ident},
        ).json()
        assert (rendu["prestataire_id"], rendu["porteur_id"]) == (None, ident)


# ── 3. Une fiche archivée ou inconnue ─────────────────────────────────────────


def test_un_prestataire_archive_ou_inconnu_refuse_la_saisie():
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            archive_id = _prestataire(s, "Ancien Gamma", actif=False).id
        archive = http.post(
            "/acces/admin/vigik", json={"code": "PR-5", "prestataire_id": archive_id}
        )
        assert archive.status_code == 422
        inconnu = http.post("/acces/admin/vigik", json={"code": "PR-6", "prestataire_id": 999999})
        assert inconnu.status_code == 404


# ── 4. Le constat ─────────────────────────────────────────────────────────────


def test_le_constat_ne_juge_pas_le_badge_d_un_prestataire_sur_des_lots(session, monkeypatch):
    monkeypatch.setattr(acces_constats, "codes_batiments", lambda: ["bat:1", "bat:2"])
    monkeypatch.setattr(acces_constats, "code_par_defaut", lambda: "residence")
    monkeypatch.setattr(acces_constats, "codes_fixes", lambda session, type_acces: ["port"])
    menage = _prestataire(session, "Entretien Delta")
    parti = _prestataire(session, "Ascenseurs Epsilon", actif=False)
    #  Tous les bâtiments et le portillon : sans lot, ce n'est pas un excès.
    session.add(
        Vigik(code="PR-7", prestataire_id=menage.id, perimetre_cible='["bat:1","bat:2","port"]')
    )
    #  Sans portillon : la règle des accès fixes vaut pour lui aussi.
    session.add(Vigik(code="PR-8", prestataire_id=menage.id, perimetre_cible='["bat:1"]'))
    #  Le prestataire est archivé : badge à reprendre.
    session.add(Vigik(code="PR-9", prestataire_id=parti.id, perimetre_cible='["bat:2","port"]'))
    session.commit()

    constats = {c.code: c for c in acces_constats.constater_badges(session, "fr")}
    assert constats["badge_sans_portillon"].lots == ["badge PR-8"]
    assert constats["badge_prestataire_archive"].lots == ["badge PR-9"]
    assert constats["badge_prestataire"].message.startswith("3 badges actifs de prestataires")
    for ecart in ("badge_exces", "badge_manque", "badge_non_juge"):
        assert ecart not in constats, ecart


def test_la_telecommande_d_un_prestataire_archive_ressort(session, monkeypatch):
    monkeypatch.setattr(
        acces_constats_telecommandes, "codes_fixes", lambda session, type_acces: ["portail"]
    )
    parti = _prestataire(session, "Ascenseurs Zeta", actif=False)
    session.add(Telecommande(code="PR-10", prestataire_id=parti.id, perimetre_cible='["portail"]'))
    session.commit()
    constats = {
        c.code: c for c in acces_constats_telecommandes.constater_telecommandes(session, "fr")
    }
    assert constats["tc_prestataire_archive"].lots == ["télécommande PR-10"]
    assert "tc_exces" not in constats


# ── 5. Personne ne le porte ───────────────────────────────────────────────────


def test_un_badge_de_prestataire_n_a_aucun_porteur(session):
    resident = _compte(session, "Voisin")
    _lier(session, resident, lot_de_nature(session, "901", NatureLot.logement, batiment_id=1))
    badge = Vigik(code="PR-11", prestataire_id=_prestataire(session, "Entretien Eta").id)
    session.add(badge)
    session.commit()
    assert porteurs(session, badge) == set()


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_badge_d_un_prestataire_n_apparait_chez_aucun_resident(type_acces):
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            fiche = _prestataire(s, "Entretien Theta")
            s.add(type_acces.modele(code="PR-12", prestataire_id=fiche.id))
            s.commit()
        assert http.get(f"/acces/{_MES[type_acces.cle]}").json() == []
