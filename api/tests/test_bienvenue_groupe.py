"""L'accueil d'un arrivant part au groupe, confirmé par le conseil (#4342, arbitrage n° 131).

Ce que le test tient, jugé sur le message qui PART :

- **ce qu'il dit** : le nom et le bâtiment ; ni l'étage, ni l'ancien occupant, ni une adresse,
  même quand l'actualité de l'application les porte ;
- **une fois par personne** : l'accueil se rejoue, le message non — accueilli depuis Baux compris ;
- **rien qu'on ne demande** : champ absent (une app publiée), démarche de l'arrivant seul ;
- **la réponse dit ce qui s'est passé**, diffusion éteinte comprise.
"""

from __future__ import annotations

import pytest
from fastapi import BackgroundTasks

from app.models.core import StatutUtilisateur
from app.routers.admin.arrivants import (
    AccueilArrivantBody,
    AccueilParLeConseil,
    accueil_arrivant,
    accueil_arrivant_me,
)
from tests.aides_base import compte
from tests.aides_location import arrivant_saisi, conseil
from tests.test_bienvenue_locataire import (
    _allumer_le_groupe,
    _batiment,
    _lot,
    _message_parti,
    _publier,
)


@pytest.fixture
def accueil(session):
    """Un arrivant au bâtiment 3, le conseil qui l'accueille, et le groupe allumé."""
    cs, bat = conseil(session), _batiment(session)
    _allumer_le_groupe(session)
    arrivant = compte(
        session,
        prefixe="arrivant",
        prenom="Alice",
        nom="Durand",
        statut=StatutUtilisateur.locataire,
        batiment_id=bat.id,
        etage=7,
    )

    def accueillir(**corps):
        taches = BackgroundTasks()
        rendu = accueil_arrivant(arrivant.id, AccueilParLeConseil(**corps), taches, session, cs)
        return rendu, _au_groupe(taches)

    return arrivant, cs, accueillir


def _au_groupe(taches) -> list:
    """Les seuls envois au groupe : l'accueil programme aussi des courriels."""
    return [t for t in taches.tasks if "whatsapp" in t.func.__module__]


def _texte(envois) -> str:
    seul = BackgroundTasks()
    seul.tasks = envois
    return _message_parti(seul)


def test_le_groupe_lit_le_nom_et_le_batiment_et_rien_d_autre(accueil):
    arrivant, _, accueillir = accueil
    rendu, envois = accueillir(partager_whatsapp=True, ancien_resident="Zébulon Occupant")
    assert rendu["groupe"] == "envoye"
    message = _texte(envois)
    assert "Alice" in message and "Bâtiment 3" in message
    assert "/consignes?src=whatsapp" in message
    for tu in ("Zébulon", "Occupant", "tage", arrivant.email):
        assert tu not in message


def test_l_accueil_se_rejoue_le_message_non(accueil, session):
    arrivant, _, accueillir = accueil
    accueillir(partager_whatsapp=True)
    session.refresh(arrivant)
    assert arrivant.bienvenue_groupe_le
    rendu, envois = accueillir(partager_whatsapp=True)
    assert (rendu["groupe"], envois) == ("deja_envoye", [])


def test_sans_la_case_rien_ne_part_et_le_conseil_peut_l_envoyer_ensuite(accueil):
    """Le champ absent est celui d'une app publiée qui ne connaît pas la case."""
    _, _, accueillir = accueil
    assert accueillir()[0]["groupe"] == "non_demande"
    assert accueillir(partager_whatsapp=False)[1] == []
    assert accueillir(partager_whatsapp=True)[0]["groupe"] == "envoye"


def test_l_arrivant_seul_n_envoie_rien_au_groupe_et_le_conseil_le_peut(accueil, session):
    arrivant, _, accueillir = accueil
    #  Le champ n'existe pas sur sa route : le poster n'y change rien.
    corps = AccueilArrivantBody.model_validate(
        {"partager_whatsapp": True, "ancien_resident_inconnu": True}
    )
    assert not hasattr(corps, "partager_whatsapp")
    taches = BackgroundTasks()
    rendu = accueil_arrivant_me(corps, taches, session, arrivant)
    assert (rendu["groupe"], _au_groupe(taches)) == ("non_demande", [])
    assert accueillir(partager_whatsapp=True)[0]["groupe"] == "envoye"


def test_accueilli_depuis_baux_il_ne_l_est_pas_deux_fois(accueil, session):
    _, cs, accueillir = accueil
    from app.models.core import Batiment
    from sqlmodel import select

    bat = session.exec(select(Batiment)).first()
    bail = arrivant_saisi(session, cs, _lot(session, "B-1", bat), locataire_prenom="Alice")
    _publier(session, bail.id, cs, whatsapp=True)
    rendu, envois = accueillir(partager_whatsapp=True)
    assert (rendu["groupe"], envois) == ("deja_envoye", [])


def test_diffusion_eteinte_rien_ne_part_et_rien_n_est_retenu(accueil, session):
    from app.models.core import ConfigSite

    arrivant, _, accueillir = accueil
    session.merge(ConfigSite(cle="whatsapp_enabled", valeur="0"))
    session.commit()
    rendu, envois = accueillir(partager_whatsapp=True)
    assert (rendu["groupe"], envois) == ("diffusion_eteinte", [])
    session.refresh(arrivant)
    assert arrivant.bienvenue_groupe_le is None
