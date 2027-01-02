"""Le nom saisi sur un bail, et celui qui s'inscrit (`utils/nom_du_bail`, #4456).

Chaque façon d'écrire un nom est jouée avec la personne que le bail nomme, qui le rejoint, et avec
une autre, que le conseil confirme — à la validation du compte et dans « Mes lots ».
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, col, select

from app.models.bailleur import LocationBail
from app.models.core import RoleUtilisateur, StatutUtilisateur, TypeLot
from app.utils import horloge
from app.utils.auto_match_service import auto_match_pour_utilisateur
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)
from tests.aides_second_locataire import bailleur, locataire, logement, lots_de

PORTES = ["bailleur", "fichier", "mes lots"]

#: Ce que le bail dit (nom, prénom), la personne qu'il nomme, et un autre.
ECRITURES = {
    "nom en deux mots": (
        ("Durand Leroy", "Martin"),
        ("Durand Leroy", "Martin"),
        ("Martin", "Paul"),
    ),
    "nom en trois mots": (
        ("Durand Leroy Morel", "Martin"),
        ("Durand Leroy Morel", "Martin"),
        ("Martin", "Paul"),
    ),
    "premier des deux noms": (("Durand Leroy", "Martin"), ("Durand", "Martin"), ("Martin", "Paul")),
    "second des deux noms": (("Durand Leroy", "Martin"), ("Leroy", "Martin"), ("Martin", "Paul")),
    "deux noms au compte": (("Durand", "Martin"), ("Durand Leroy", "Martin"), ("Martin", "Paul")),
    "même famille, deux mots": (("Durand Leroy", "Martin"), ("Durand", "Luc"), ("Martin", "Luc")),
    "particule au bail": (("de Durand", "Martin"), ("Durand", "Martin"), ("Martin", "Paul")),
    "particule au compte": (("Durand", "Martin"), ("de Durand", "Martin"), ("de Martin", "Paul")),
    "particule double": (("de la Durand", "Martin"), ("Durand", "Martin"), ("Martin", "Paul")),
    "particule sans prénom": (("de Durand", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "particule en un mot": (("della Durand", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "particule au pluriel": (("des Durand", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "champs inversés": (("Martin", "Durand"), ("Durand", "Martin"), ("Durand", "Paul")),
    "inversés, deux mots": (
        ("Martin", "Durand Leroy"),
        ("Durand Leroy", "Martin"),
        ("Durand Leroy", "Paul"),
    ),
    "inversés, second prénom au bail": (
        ("Martin Luc", "Durand"),
        ("Durand", "Martin"),
        ("Durand", "Paul"),
    ),
    "inversés, second prénom au compte": (
        ("Martin", "Durand"),
        ("Durand", "Martin Luc"),
        ("Durand", "Paul"),
    ),
    "nom complet, prénom en plus": (
        ("DURAND Martin", "Martin"),
        ("Durand", "Martin"),
        ("Martin", "Paul"),
    ),
    "prénom puis nom, prénom en plus": (
        ("Martin DURAND", "Martin"),
        ("Durand", "Martin"),
        ("Martin", "Paul"),
    ),
    "nom complet de deux mots": (
        ("DURAND LEROY Martin", "Martin"),
        ("Durand Leroy", "Martin"),
        ("Martin", "Paul"),
    ),
    "nom complet seul": (("DURAND Martin", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "prénom composé en plus": (
        ("DURAND Paul Martin", "Paul-Martin"),
        ("Durand", "Paul-Martin"),
        ("Martin", "Luc"),
    ),
    "famille": (("Famille Durand", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "famille et prénom": (("Famille Durand", "Martin"), ("Durand", "Martin"), ("Martin", "Paul")),
    "couple, nom en deux mots": (
        ("M. et Mme Durand Leroy", None),
        ("Durand Leroy", "Martin"),
        ("Leroy", "Paul"),
    ),
    "époux": (("Époux Durand", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "melle": (("Melle Durand", None), ("Durand", "Martin"), ("Martin", "Paul")),
    "melle et prénom": (("Melle Durand", "Martin"), ("Durand", "Martin"), ("Martin", "Paul")),
    "autre alphabet": (("Леруа", "Зоя"), ("Леруа", "Зоя"), ("Зоя", "Павел")),
    "autre alphabet, même famille": (("Леруа", "Зоя"), ("Леруа", "Павел"), ("Зоя", "Павел")),
    "autre alphabet, sans prénom": (("Леруа", None), ("ЛЕРУА", "Зоя"), ("Зоя", "Павел")),
}

#: Le bail y dit un autre prénom : c'est celui d'un parent. Par le fichier des lots, elle a les lots,
#: et il garde son bail (#4496) ; seul à donner chez son bailleur, ou à sa demande, il est pour elle.
D_UN_PARENT = {"même famille, deux mots", "autre alphabet, même famille"}

#: Sans prénom, deux mots peuvent être un nom et un prénom : le conseil répond, pour tous.
A_CONFIRMER = {
    "deux mots": (("Durand Martin", None), ("Durand", "Luc")),
    "deux mots, l'autre": (("Durand Martin", None), ("Martin", "Luc")),
    "virgule": (("Durand, Martin", None), ("Martin", "Luc")),
    "prénom et particule": (("Martin de Durand", None), ("Martin", "Luc")),
    "famille et prénom": (("Famille Durand Martin", None), ("Martin", "Luc")),
    "une particule seule": (("de", "Luc"), ("de Durand", "Paul")),
    "une particule seule, sans prénom": (("Le", None), ("Le Durand", "Paul")),
    "une particule seule, second prénom": (("Le", "Paul Martin"), ("Le Durand", "Paul")),
    "inversés, l'autre second prénom": (("Martin Luc", "Durand"), ("Durand", "Luc")),
    "rien de lisible": (("—", "Martin"), ("Martin", "Paul")),
}


def _inscrire(moteur, porte: str, lots: list[int], nom: str, prenom: str, **champs) -> int:
    """La personne s'inscrit, et passe par cette porte ; rend son numéro."""
    if porte == "mes lots":
        http, qui = client_http(
            moteur,
            RoleUtilisateur.résident,
            nom=nom,
            prenom=prenom,
            statut=StatutUtilisateur.locataire,
            nom_proprietaire="Martin",
            **champs,
        )
        http.post("/lots/ma-location", json={"lot_ids": lots})
        return qui
    with Session(moteur) as s:
        elle = locataire(s, nom, prenom, cree_le=horloge.maintenant(), **champs)
        auto_match_pour_utilisateur(elle, s)
        s.commit()
        return elle.id


def _saisir(moteur, porte: str, nom, prenom, natures=(TypeLot.appartement,), **champs) -> list[int]:
    with Session(moteur) as s:
        lots = [logement(s, str(12 + i), nature) for i, nature in enumerate(natures)]
        b = bailleur(s, *lots) if porte == "bailleur" else None
        for lot in lots:
            s.add(
                LocationBail(
                    lot_id=lot.id,
                    locataire_nom=nom,
                    locataire_prenom=prenom,
                    bailleur_id=b,
                    **champs,
                )
            )
        s.commit()
        return [lot.id for lot in lots]


def _ce_qu_elle_a(moteur, qui: int) -> tuple[set[int], set[int]]:
    """Ses lots, et ceux dont elle a le bail."""
    with Session(moteur) as s:
        baux = s.exec(select(LocationBail).where(col(LocationBail.locataire_id) == qui)).all()
        return lots_de(s, qui), {b.lot_id for b in baux}


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("ecriture", ECRITURES)
def test_la_personne_que_le_bail_nomme_le_rejoint(moteur, porte, ecriture):
    bail, elle, _ = ECRITURES[ecriture]
    lots = _saisir(moteur, porte, *bail)
    ses_lots, ses_baux = _ce_qu_elle_a(moteur, _inscrire(moteur, porte, lots, *elle))
    if porte == "fichier" and ecriture in D_UN_PARENT:
        assert (ses_lots, ses_baux) == (set(lots), set())
    else:
        assert ses_baux == set(lots)


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("ecriture", ECRITURES)
def test_un_autre_nom_de_famille_se_confirme(moteur, porte, ecriture):
    bail, _, autre = ECRITURES[ecriture]
    lots = _saisir(moteur, porte, *bail)
    assert _ce_qu_elle_a(moteur, _inscrire(moteur, porte, lots, *autre)) == (set(), set())


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("ecriture", A_CONFIRMER)
def test_un_nom_qui_ne_se_lit_pas_se_confirme(moteur, porte, ecriture):
    bail, elle = A_CONFIRMER[ecriture]
    lots = _saisir(moteur, porte, *bail)
    assert _ce_qu_elle_a(moteur, _inscrire(moteur, porte, lots, *elle)) == (set(), set())


#: Trois baux pour une personne : le logement, la cave et le parking.
NATURES = (TypeLot.appartement, TypeLot.cave, TypeLot.parking)
SON_ADRESSE = "martin@exemple.test"


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("courriel", [SON_ADRESSE, None])
@pytest.mark.parametrize(
    ("nom", "au_compte"),
    [
        ("de Durand", "de Durand"),
        ("de Durand", "Durand"),
        ("Durand Leroy Morel", "Durand Leroy Morel"),
        ("Durand Leroy Morel", "Durand"),
        ("Durand Leroy Morel", "Morel"),
    ],
)
def test_logement_cave_et_parking_au_meme_nom(moteur, porte, courriel, nom, au_compte):
    lots = _saisir(moteur, porte, nom, "Martin", NATURES, locataire_email=courriel)
    qui = _inscrire(moteur, porte, lots, au_compte, "Martin", email=SON_ADRESSE)
    siens, baux = _ce_qu_elle_a(moteur, qui)
    if porte == "bailleur" and not courriel:
        #  De plusieurs baux, son bailleur inscrit ne désigne que le logement.
        lots = lots[:1]
        assert siens == set(lots)
    assert siens | baux == set(lots)


@pytest.mark.parametrize("porte", PORTES)
@pytest.mark.parametrize("nom", ["de Durand", "Durand Leroy Morel"])
def test_les_trois_baux_d_un_autre_se_confirment(moteur, porte, nom):
    lots = _saisir(moteur, porte, nom, "Martin", NATURES, locataire_email=SON_ADRESSE)
    qui = _inscrire(moteur, porte, lots, "Martin", "Paul", email="paul@exemple.test")
    assert _ce_qu_elle_a(moteur, qui) == (set(), set())
