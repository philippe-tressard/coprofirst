"""L'accueil d'un arrivant part au groupe, confirmé par le conseil (#4342, arbitrage n° 131).

Ce que le test tient, jugé sur le message qui PART :

- **ce qu'il dit** : le nom et le bâtiment ; ni l'étage, ni l'ancien occupant, ni une adresse,
  même quand l'actualité de l'application les porte ;
- **une fois par personne** : l'accueil se rejoue, le message non — accueilli depuis Baux compris ;
- **rien qu'on ne demande** : champ absent (une app publiée), démarche de l'arrivant seul ;
- **la réponse dit ce qui s'est passé**, diffusion éteinte comprise ;
- **un envoi manqué** n'empêche rien, ne se dit pas envoyé, et se refait ; un envoi incertain non.
"""

from __future__ import annotations

import pytest
from fastapi import BackgroundTasks
from sqlmodel import Session, select

from app import contexte
from app.models.core import StatutUtilisateur, WhatsAppLog
from app.routers.admin.arrivants import (
    AccueilArrivantBody,
    AccueilParLeConseil,
    accueil_arrivant,
    accueil_arrivant_me,
)
from app.utils import bienvenue_groupe, horloge, whatsapp
from tests.aides_base import compte
from tests.aides_bienvenue import (
    allumer_le_groupe,
    batiment_neuf,
    lot_du_batiment,
    message_parti,
    publier_le_message,
)
from tests.aides_location import arrivant_saisi, conseil


@pytest.fixture
def accueil(session):
    """Un arrivant au bâtiment 3, le conseil qui l'accueille, et le groupe allumé."""
    cs, bat = conseil(session), batiment_neuf(session)
    allumer_le_groupe(session)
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
    modules = ("whatsapp", "bienvenue_groupe")
    return [t for t in taches.tasks if t.func.__module__.endswith(modules)]


def _texte(envois) -> str:
    seul = BackgroundTasks()
    seul.tasks = [t for t in envois if t.func.__module__.endswith("whatsapp")]
    return message_parti(seul)


def test_le_groupe_lit_le_nom_et_le_batiment_et_rien_d_autre(accueil):
    arrivant, _, accueillir = accueil
    rendu, envois = accueillir(partager_whatsapp=True, ancien_resident="Zébulon Occupant")
    assert rendu["groupe"] == "programme"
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
    assert accueillir(partager_whatsapp=True)[0]["groupe"] == "programme"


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
    assert accueillir(partager_whatsapp=True)[0]["groupe"] == "programme"


def test_accueilli_depuis_baux_il_ne_l_est_pas_deux_fois(accueil, session):
    _, cs, accueillir = accueil
    from app.models.core import Batiment

    bat = session.exec(select(Batiment)).first()
    #  Entrée le jour même : deux mois plus tard, ce n'est plus un arrivant (#4462).
    bail = arrivant_saisi(
        session,
        cs,
        lot_du_batiment(session, "B-1", bat),
        locataire_prenom="Alice",
        date_entree=horloge.aujourd_hui(),
    )
    publier_le_message(session, bail.id, cs, whatsapp=True)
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


@pytest.mark.parametrize(
    "panne,statut,se_refait",
    [
        (RuntimeError("bridge injoignable"), "échec", True),
        (whatsapp.EnvoiIncertain("réponse perdue"), "incertain", False),
    ],
)
def test_un_envoi_manque_n_empeche_rien_et_ne_se_dit_pas_envoye(
    accueil, session, monkeypatch, panne, statut, se_refait
):
    """Le transport lève : l'accueil est fait, rien ne remonte, et l'échec rend le geste."""
    arrivant, _, accueillir = accueil

    def tomber(*_a, **_k):
        raise panne

    monkeypatch.setattr(whatsapp, "envoyer_whatsapp", tomber)
    monkeypatch.setattr(contexte, "nouvelle_session", lambda: Session(session.get_bind()))
    rendu, envois = accueillir(partager_whatsapp=True)
    assert (rendu["ok"], rendu["groupe"]) == (True, "programme")
    for tache in envois:
        tache.func(*tache.args, **tache.kwargs)

    session.expire_all()
    assert arrivant.actif
    assert session.exec(select(WhatsAppLog.statut)).all() == [statut]
    assert (arrivant.bienvenue_groupe_le is None) == se_refait
    rendu, _ = accueillir(partager_whatsapp=True)
    assert rendu["groupe"] == ("programme" if se_refait else "deja_envoye")


def test_une_annonce_reservee_au_conseil_ne_part_pas_et_ne_se_dit_pas_diffusion_eteinte(
    accueil, session, monkeypatch
):
    arrivant, _, accueillir = accueil
    monkeypatch.setattr(bienvenue_groupe, "reservee_au_conseil", lambda _annonce: True)
    rendu, envois = accueillir(partager_whatsapp=True)
    assert (rendu["groupe"], envois) == ("sans_annonce", [])
    session.refresh(arrivant)
    assert arrivant.bienvenue_groupe_le is None
