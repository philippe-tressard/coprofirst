"""Les derniers libellés servis se disent dans la langue du lecteur (#3392).

L'exercice de la copropriété, l'étage d'un membre du conseil, le bâtiment de l'arbre
des périmètres et de l'atelier de l'état descriptif, la famille d'un élément que
l'affiche de hall reprend : le serveur les servait en français à un lecteur anglais,
parce que la fonction « à langue » était appelée sans elle.

Ces tests passent par HTTP : la langue voyage de la requête à la sérialisation, et
c'est ce trajet qui la perdait. Le garde-fou de la CLASSE — un appel qui laisse la
langue au français — est `test_langue_explicite.py`, dont le plafond est vide.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import Batiment, Copropriete, RoleUtilisateur
from app.models.gouvernance import GenreCivilite, MembreCS
from app.models.lot_import import LotImport
from app.seed.patrimoine import poser_arborescence
from app.utils import perimetres as P
from app.utils.sources_affiche import sources_disponibles
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_suivi import affaire_ouverte
from tests.conftest import poser_quatre_batiments

ANGLAIS = [("fr", True), ("en", False)]


@pytest.fixture(autouse=True)
def _patrimoine(moteur):
    """La copropriété, ses quatre bâtiments et leur arbre, dans la base du test."""
    with Session(moteur) as s:
        poser_quatre_batiments(s)
        poser_arborescence(s)
        s.commit()
    P.invalider_cache()
    yield
    P.invalider_cache()


def _bat(moteur) -> Batiment:
    with Session(moteur) as s:
        return s.exec(select(Batiment).order_by(Batiment.id)).first()


@pytest.mark.parametrize("langue, francais", ANGLAIS)
def test_l_exercice_de_la_copropriete(moteur, langue, francais):
    with Session(moteur) as s:
        copro = s.exec(select(Copropriete)).first()
        copro.mois_debut_exercice = 7
        s.add(copro)
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire, langue=langue)
    lue = http.get("/copropriete").json()
    assert lue["exercice_libelle"] == ("de juillet à juin" if francais else "from July to June")


@pytest.mark.parametrize("langue, francais", ANGLAIS)
def test_l_etage_d_un_membre_du_conseil(moteur, langue, francais):
    with Session(moteur) as s:
        s.add(MembreCS(genre=GenreCivilite.mme, prenom="Reine", nom="Durand", etage=2))
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire, langue=langue)
    membres = http.get("/admin/annuaire").json()["cs"]["membres"]
    assert [m["etage_libelle"] for m in membres] == ["2ème étage" if francais else "2nd floor"]


@pytest.mark.parametrize("langue, francais", ANGLAIS)
def test_le_batiment_de_l_arbre_des_perimetres(moteur, langue, francais):
    numero = _bat(moteur).numero
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire, langue=langue)
    libelles = {n["batiment_libelle"] for n in http.get("/perimetres").json()}
    assert (f"Bât. {numero}" if francais else f"Block {numero}") in libelles


@pytest.mark.parametrize("langue, francais", ANGLAIS)
def test_le_batiment_de_l_atelier_de_l_etat_descriptif(moteur, langue, francais):
    numero = _bat(moteur).numero
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get("/lots/admin/etat-descriptif")
    assert reponse.status_code == 200, reponse.text
    batiments = reponse.json()["batiments"]
    assert (f"Bât. {numero}" if francais else f"Block {numero}") in {
        b["libelle"] for b in batiments
    }


@pytest.mark.parametrize("langue, attendu", [("fr", "Dossier"), ("en", "Case")])
def test_la_famille_d_un_element_que_l_affiche_reprend(moteur, langue, attendu):
    affaire_ouverte(moteur, "Ascenseur bloqué")
    with Session(moteur) as s:
        familles = {x.titre: x.famille for x in sources_disponibles(s, langue=langue)}
    assert familles["Ascenseur bloqué"] == attendu


@pytest.mark.parametrize("langue, francais", ANGLAIS)
def test_l_etage_d_un_nom_rapproche(moteur, langue, francais):
    """`/admin/annuaire/rapprochement` rendait le dictionnaire tel quel : il passe par
    son schéma, dans la langue du lecteur."""
    with Session(moteur) as s:
        s.add(
            LotImport(
                numero="12",
                type_raw="AP",
                nom_coproprietaire="DURAND Reine",
                etage_raw="2EME",
                batiment_id=_bat(moteur).id,
            )
        )
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.get("/admin/annuaire/rapprochement", params={"nom": "DURAND Reine"})
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["etage_libelle"] == ("2ème étage" if francais else "2nd floor")
