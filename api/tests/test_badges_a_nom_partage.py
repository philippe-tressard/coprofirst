"""Deux foyers portent le nom d'une ligne de badge : elle n'est à personne, le conseil choisit le lot.

Décidé le 27/12/2026 (#4232). La règle du 03/08/2026 reste entière pour un foyer seul avec son nom :
il partage ses badges, quel que soit le prénom du fichier (`test_appariement_acces.py`).
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import (
    Batiment,
    Copropriete,
    Lot,
    LotImport,
    StatutImport,
    StatutLotImport,
    StatutUtilisateur,
    TypeLien,
    TypeLot,
    Utilisateur,
)
from app.routers.acces.socle_imports import auto_match
from app.utils import homonymes
from app.utils.auto_match_service import _auto_match_acces
from app.utils.import_xlsx import NOTE_NOM_PARTAGE
from app.utils.types_acces import TELECOMMANDE, TYPES_ACCES, VIGIK
from tests.aides_base import compte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_location import rattacher_au_lot

RESIDENT = StatutUtilisateur.copropriétaire_résident


def _personne(s: Session, prenom: str, *lots: Lot, titre=TypeLien.propriétaire) -> Utilisateur:
    c = compte(s, prefixe=prenom.lower(), nom="Durand", prenom=prenom, statut=RESIDENT)
    for lot in lots:
        rattacher_au_lot(s, c, lot, titre)
    return c


def _parking(s: Session, numero: str, nom: str | None = None, **champs) -> Lot:
    """Un parking, et la ligne du fichier des lots qui le dit à `nom`."""
    lot = Lot(numero=numero, type=TypeLot.parking, **champs)
    s.add(lot)
    s.flush()
    if nom:
        s.add(
            LotImport(
                numero=numero,
                type_raw="PK",
                nom_coproprietaire=nom,
                no_coproprietaire=f"C{numero}",
                lot_id=lot.id,
                statut=StatutLotImport.resolu,
            )
        )
    s.flush()
    return lot


def _ligne(s: Session, t, nom: str, **champs):
    ligne = t.modele_import(nom_proprietaire=nom, **{t.colonne_code_import: "B1"} | champs)
    s.add(ligne)
    s.flush()
    return ligne


def _par_l_import(s, t, _compte):
    auto_match(t, s)


def _par_la_validation(s, t, le_compte):
    _auto_match_acces(le_compte, s, t)
    s.flush()


@pytest.fixture(params=[_par_l_import, _par_la_validation], ids=["import", "validation"])
def rapprocher(request):
    return request.param


@pytest.fixture(params=sorted(TYPES_ACCES))
def acces(request):
    return TYPES_ACCES[request.param]


@pytest.mark.parametrize("prenoms", [("Anne", "Paul"), ("Anne", "Anne")])
def test_deux_foyers_la_ligne_attend_le_conseil(moteur, rapprocher, acces, prenoms):
    with Session(moteur) as s:
        nom = "DURAND" if prenoms[0] != prenoms[1] else "DURAND Anne"
        un = _personne(s, prenoms[0], _parking(s, "12", nom))
        _personne(s, prenoms[1], _parking(s, "14"))
        ligne = _ligne(s, acces, nom)
        rapprocher(s, acces, un)
        assert (ligne.user_proprietaire_id, ligne.lot_id) == (None, None)
        assert ligne.statut == StatutImport.en_attente
        assert ligne.notes_admin == NOTE_NOM_PARTAGE


@pytest.mark.parametrize("nom", ["DURAND", "DURAND Paul", "DURAND Marcel"])
def test_un_foyer_seul_avec_son_nom_partage_ses_badges(moteur, rapprocher, acces, nom):
    with Session(moteur) as s:
        lot = _parking(s, "12")
        anne = _personne(s, "Anne", lot)
        paul = _personne(s, "Paul", lot)
        ligne = _ligne(s, acces, nom)
        rapprocher(s, acces, anne if nom != "DURAND Paul" else paul)
        assert ligne.user_proprietaire_id in (anne.id, paul.id)
        assert ligne.lot_id == lot.id
        assert ligne.notes_admin is None


def test_le_nom_entier_departage(moteur, acces):
    with Session(moteur) as s:
        _personne(s, "Anne", _parking(s, "12"))
        lot = _parking(s, "14")
        paul = _personne(s, "Paul", lot)
        ligne = _ligne(s, acces, "DURAND Paul")
        auto_match(acces, s)
        assert (ligne.user_proprietaire_id, ligne.lot_id) == (paul.id, lot.id)


def test_l_adresse_du_vigik_departage(moteur, rapprocher):
    with Session(moteur) as s:
        copro = Copropriete(nom="Résidence", adresse="1 rue du Test")
        s.add(copro)
        s.flush()
        bat = Batiment(copropriete_id=copro.id, numero="1")
        s.add(bat)
        s.flush()
        logements = [
            Lot(numero=n, type=TypeLot.appartement, batiment_id=bat.id) for n in ("12", "14")
        ]
        s.add_all(logements)
        s.flush()
        _personne(s, "Anne", logements[0])
        paul = _personne(s, "Paul", logements[1])
        ligne = _ligne(s, VIGIK, "DURAND", batiment_raw="1", appartement_raw="14")
        rapprocher(s, VIGIK, paul)
        assert (ligne.user_proprietaire_id, ligne.lot_id) == (paul.id, logements[1].id)
        assert ligne.notes_admin is None


def test_un_locataire_du_meme_nom_n_est_pas_un_second_proprietaire(moteur):
    with Session(moteur) as s:
        lot = _parking(s, "12")
        anne = _personne(s, "Anne", lot)
        _personne(s, "Paul", _parking(s, "14"), titre=TypeLien.locataire)
        ligne = _ligne(s, TELECOMMANDE, "DURAND")
        auto_match(TELECOMMANDE, s)
        assert (ligne.user_proprietaire_id, ligne.lot_id) == (anne.id, lot.id)


def test_le_fichier_departage_un_nom_entier_sans_compte(moteur):
    """Marcel n'est pas inscrit : le fichier des lots, lui, sait lequel est à lui."""
    with Session(moteur) as s:
        _personne(s, "Anne", _parking(s, "12"))
        _personne(s, "Paul", _parking(s, "14"))
        lot = _parking(s, "16", "DURAND Marcel")
        ligne = _ligne(s, TELECOMMANDE, "DURAND Marcel")
        auto_match(TELECOMMANDE, s)
        assert (ligne.user_proprietaire_id, ligne.lot_id) == (None, lot.id)


def test_ce_qui_est_attribue_ne_bouge_pas_et_la_note_du_conseil_non_plus(moteur):
    with Session(moteur) as s:
        lot = _parking(s, "12")
        anne = _personne(s, "Anne", lot)
        _personne(s, "Paul", _parking(s, "14"))
        attribuee = _ligne(s, TELECOMMANDE, "DURAND", user_proprietaire_id=anne.id, lot_id=lot.id)
        annotee = _ligne(s, TELECOMMANDE, "DURAND", notes_admin="Vu avec le syndic")
        auto_match(TELECOMMANDE, s)
        assert (attribuee.user_proprietaire_id, attribuee.lot_id) == (anne.id, lot.id)
        assert annotee.notes_admin == "Vu avec le syndic"


def test_la_note_part_quand_le_foyer_se_trouve(moteur, rapprocher):
    with Session(moteur) as s:
        lot = _parking(s, "12")
        _personne(s, "Anne", lot)
        paul = _personne(s, "Paul", _parking(s, "14"))
        ligne = _ligne(s, TELECOMMANDE, "DURAND")
        auto_match(TELECOMMANDE, s)
        assert ligne.notes_admin == NOTE_NOM_PARTAGE
        #  Le conseil le dit : Paul est aussi au lot 12.
        rattacher_au_lot(s, paul, lot, TypeLien.propriétaire)
        s.commit()
        rapprocher(s, TELECOMMANDE, paul)
        assert ligne.user_proprietaire_id is not None
        assert ligne.notes_admin is None
        assert s.exec(select(TELECOMMANDE.modele_import)).one().id == ligne.id


@pytest.mark.parametrize("cas", ["ferme", "technique"])
def test_un_compte_qui_n_est_pas_un_voisin_ne_fait_pas_un_second_foyer(
    moteur, rapprocher, acces, cas, monkeypatch
):
    with Session(moteur) as s:
        lot = _parking(s, "12", "DURAND")
        anne = _personne(s, "Anne", lot)
        paul = _personne(s, "Paul", _parking(s, "14"))
        if cas == "ferme":
            paul.actif = False
            s.add(paul)
        else:
            monkeypatch.setattr(homonymes, "est_compte_technique", lambda c: c.id == paul.id)
        ligne = _ligne(s, acces, "DURAND")
        rapprocher(s, acces, anne)
        assert (ligne.user_proprietaire_id, ligne.lot_id) == (anne.id, lot.id)
        assert ligne.notes_admin is None


def test_un_compte_en_attente_recoit_ses_badges_a_sa_validation(moteur, acces):
    """L'import ne donne rien à un compte que le conseil n'a pas encore admis."""
    with Session(moteur) as s:
        anne = _personne(s, "Anne")
        anne.actif = False
        s.add(anne)
        ligne = _ligne(s, acces, "DURAND")
        auto_match(acces, s)
        assert ligne.user_proprietaire_id is None
        anne.actif = True
        _par_la_validation(s, acces, anne)
        assert ligne.user_proprietaire_id == anne.id
