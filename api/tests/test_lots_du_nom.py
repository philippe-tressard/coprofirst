"""Un lot du fichier revient seul à qui il nomme en entier ; au seul nom de famille, il se propose.

Un lot ouvre ses badges, ses documents et ses charges. Le fichier du syndic ne distingue pas un
foyer de deux familles du même nom : le conseil, lui, le sait, et il coche. Ce qui est tenu :

- `nomme_la_personne` : ce qu'est « nommer en entier », et ce qui ne l'est pas ;
- la validation, l'import et l'auto-résolution posent la même exigence ;
- le lien d'un foyer posé avant cette règle ne se retire pas ;
- un lot coché donne ce que donne le rattachement automatique : lien, ligne résolue, badges ;
- un écran qui n'a pas montré ces lots l'apprend de l'annonce, et le compte est validé quand même.
"""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from app.models.acces import TelecommandeImport
from app.models.core import (
    LotImport,
    RoleUtilisateur,
    StatutLotImport,
    StatutUtilisateur,
    Telecommande,
    TypeLien,
    UserLot,
)
from app.utils.rapprochement_noms import nomme_la_personne
from app.utils.resolution_lots import rapprocher_imports, resoudre_imports
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_lots_du_nom import cs  # noqa: F401 — la fixture `cs`
from tests.aides_lots_du_nom import ligne_du_fichier, lots_du_compte, valider_le_compte

BAILLEUR = StatutUtilisateur.copropriétaire_bailleur
RESIDENT = StatutUtilisateur.copropriétaire_résident


@pytest.mark.parametrize(
    ("cellule", "nomme"),
    [
        ("DURAND Anne", True),
        ("Anne DURAND", True),
        ("Mme DURAND Anne", True),
        ("M. et Mme DURAND Anne", True),
        ("MARTIN Paul et DURAND Anne", True),
        ("DURAND Paul et Anne", True),
        ("Anne et Paul DURAND", True),
        ("M. DURAND Paul & Mme Anne", True),
        ("DURAND", False),
        ("M. et Mme DURAND", False),
        ("DURAND Paul", False),
        ("DURAND Anne-Claire", False),
        ("DURAND Anne Claire", False),
        ("SCI DURAND", False),
        ("MARTIN Paul et Anne", False),
        #  Durand est ici un prénom : la seconde personne ne s'appelle pas « Anne Durand ».
        ("MARTIN Durand et Anne", False),
        ("Anne et Durand MARTIN", False),
        ("", False),
        (None, False),
    ],
)
def test_ce_que_nommer_en_entier_veut_dire(cellule, nomme):
    assert nomme_la_personne(cellule, "Durand", "Anne") is nomme


def test_sans_prenom_ou_sans_nom_personne_n_est_nomme():
    assert not nomme_la_personne("DURAND", "Durand", "")
    assert not nomme_la_personne("Anne", None, "Anne")


def test_un_nom_compose_ou_sans_espace_se_reconnait():
    assert nomme_la_personne("DE LA TOUR Anne Sophie", "de la Tour", "Anne-Sophie")
    assert nomme_la_personne("ROY Jean", "Roy", "Jean"), "un nom de trois lettres aussi"


# ── Les portes ────────────────────────────────────────────────────────────────


def _marie(s: Session, statut=RESIDENT, **champs) -> int:
    return compte(s, prefixe="anne", nom="Durand", prenom="Anne", statut=statut, **champs).id


def _proposes(cs, user_id: int) -> list[str]:  # noqa: F811
    r = cs.get(f"/admin/utilisateurs/{user_id}/lots-du-nom")
    assert r.status_code == 200, r.text
    return [ligne["nom_du_fichier"] for ligne in r.json()["lignes"]]


@pytest.mark.parametrize("avec_lot", [False, True], ids=["en attente", "déjà résolue"])
def test_la_validation_rattache_ce_que_le_fichier_nomme_et_propose_le_reste(moteur, cs, avec_lot):  # noqa: F811
    with Session(moteur) as s:
        ligne_du_fichier(s, "1", "DURAND Anne", avec_lot=avec_lot)
        ligne_du_fichier(s, "2", "DURAND Paul", avec_lot=avec_lot)
        ligne_du_fichier(s, "3", "DURAND", avec_lot=avec_lot)
        ligne_du_fichier(s, "4", "MARTIN Anne", avec_lot=avec_lot)
        marie = _marie(s, actif=False)
    assert _proposes(cs, marie) == ["DURAND Paul", "DURAND"]

    rendu = valider_le_compte(cs, marie)

    assert lots_du_compte(moteur, marie) == {"1": "propriétaire"}
    assert rendu["user"]["actif"] is True
    assert rendu["annonce"]["ton"] == "warning"
    assert "2 lot(s) du fichier portent ce nom de famille" in rendu["annonce"]["texte"]
    assert _proposes(cs, marie) == ["DURAND Paul", "DURAND"]


def test_l_ecran_qui_a_montre_les_lots_n_est_pas_averti(moteur, cs):  # noqa: F811
    with Session(moteur) as s:
        ligne_du_fichier(s, "1", "DURAND Anne")
        ligne_du_fichier(s, "2", "DURAND Paul")
        marie = _marie(s, actif=False)
    rendu = valider_le_compte(cs, marie, import_ids=[])
    assert rendu["annonce"]["ton"] == "success", rendu["annonce"]
    assert lots_du_compte(moteur, marie) == {"1": "propriétaire"}


def _badge_a_rattacher(s: Session, nom: str) -> None:
    s.add(TelecommandeImport(reference="TC-1", nom_proprietaire=nom))
    s.commit()


@pytest.mark.parametrize(("nom", "coche"), [("DURAND Anne", False), ("DURAND Paul", True)])
def test_un_lot_coche_donne_ce_que_donne_le_rattachement_automatique(moteur, cs, nom, coche):  # noqa: F811
    with Session(moteur) as s:
        ligne = ligne_du_fichier(s, "1", nom)
        _badge_a_rattacher(s, nom)
        marie = _marie(s, BAILLEUR, actif=False)
    valider_le_compte(cs, marie, import_ids=[ligne] if coche else [])
    assert lots_du_compte(moteur, marie) == {"1": "bailleur"}
    with Session(moteur) as s:
        rangee = s.get(LotImport, ligne)
        assert rangee.statut == StatutLotImport.resolu
        assert json.loads(rangee.utilisateurs_json) == [{"user_id": marie, "type_lien": "bailleur"}]
        (badge,) = s.exec(select(Telecommande)).all()
        assert badge.lot_id == rangee.lot_id


def test_un_lot_coche_plus_tard_sur_la_fiche(moteur, cs):  # noqa: F811
    with Session(moteur) as s:
        paul, seul = ligne_du_fichier(s, "1", "DURAND Paul"), ligne_du_fichier(s, "2", "DURAND")
        autre = ligne_du_fichier(s, "3", "MARTIN Luc")
        marie = _marie(s)
    adresse = f"/admin/utilisateurs/{marie}/lots-du-nom/confirmer"
    assert cs.post(adresse, json={"import_ids": [autre]}).status_code == 409
    assert lots_du_compte(moteur, marie) == {}
    r = cs.post(adresse, json={"import_ids": [paul]})
    assert r.status_code == 200, r.text
    assert [ligne["import_id"] for ligne in r.json()["lignes"]] == [seul]
    assert lots_du_compte(moteur, marie) == {"1": "propriétaire"}


def test_un_lot_qui_n_est_pas_propose_ne_valide_rien(moteur, cs):  # noqa: F811
    with Session(moteur) as s:
        autre = ligne_du_fichier(s, "3", "MARTIN Luc")
        marie = _marie(s, actif=False)
    r = cs.post(
        f"/admin/comptes/{marie}/traiter", json={"action": "valider", "import_ids": [autre]}
    )
    assert r.status_code == 409, r.text
    assert [c["id"] for c in cs.get("/admin/comptes-en-attente").json()] == [marie]


def test_un_resident_ne_lit_ni_ne_confirme(moteur):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    adresse = f"/admin/utilisateurs/{ident}/lots-du-nom"
    assert http.get(adresse).status_code == 403
    assert http.post(f"{adresse}/confirmer", json={"import_ids": [1]}).status_code == 403


@pytest.mark.parametrize("statut", [StatutUtilisateur.locataire, StatutUtilisateur.aidant])
def test_un_locataire_ou_un_aidant_n_a_rien_a_confirmer(moteur, cs, statut):  # noqa: F811
    with Session(moteur) as s:
        ligne_du_fichier(s, "1", "DURAND Paul", avec_lot=True)
        marie = _marie(s, statut, actif=False)
    assert _proposes(cs, marie) == []
    valider_le_compte(cs, marie)
    assert lots_du_compte(moteur, marie) == {}


# ── L'import et l'auto-résolution ─────────────────────────────────────────────


def test_l_import_ne_rattache_que_la_personne_nommee(moteur):
    with Session(moteur) as s:
        ligne_du_fichier(s, "1", "DURAND Anne")
        ligne_du_fichier(s, "2", "DURAND Paul")
        marie = _marie(s)
        rapprocher_imports(s)
        s.flush()
        resoudre_imports(s)
        s.commit()
    assert lots_du_compte(moteur, marie) == {"1": "propriétaire"}


def test_le_lien_d_un_foyer_deja_pose_reste(moteur):
    """Le conjoint rattaché avant cette règle, ou par le conseil, garde son lot à chaque import."""
    with Session(moteur) as s:
        marie = _marie(s)
        ligne = ligne_du_fichier(s, "1", "DURAND Paul", avec_lot=True)
        rangee = s.get(LotImport, ligne)
        s.add(UserLot(user_id=marie, lot_id=rangee.lot_id, type_lien=TypeLien.propriétaire))
        rangee.statut = StatutLotImport.lot_lie
        rangee.utilisateurs_json = json.dumps([{"user_id": marie, "type_lien": "propriétaire"}])
        s.add(rangee)
        s.commit()
        assert resoudre_imports(s)["resolus"] == 1
        s.commit()
    assert lots_du_compte(moteur, marie) == {"1": "propriétaire"}


def test_la_ligne_qui_attend_le_conseil_ne_retient_pas_les_autres(moteur):
    """Anne n'y est que par son nom de famille ; Paul, lui, est nommé."""
    with Session(moteur) as s:
        marie = _marie(s)
        paul = compte(s, prefixe="paul", nom="Durand", prenom="Paul", statut=RESIDENT)
        occupants = [{"user_id": i, "type_lien": "propriétaire"} for i in (marie, paul.id)]
        ligne = ligne_du_fichier(
            s,
            "1",
            "DURAND Paul",
            statut=StatutLotImport.utilisateur_lie,
            utilisateurs_json=json.dumps(occupants),
        )
        assert resoudre_imports(s, pour_user=paul)["resolus"] == 1
        s.commit()
        paul_id = paul.id
    assert (lots_du_compte(moteur, paul_id), lots_du_compte(moteur, marie)) == (
        {"1": "propriétaire"},
        {},
    )
    with Session(moteur) as s:
        assert s.get(LotImport, ligne).statut == StatutLotImport.lot_lie, "elle reste à traiter"
