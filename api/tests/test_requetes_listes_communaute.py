"""Les listes de la communauté ne font pas une requête par élément (#3431).

`test_requetes_listes_affaires` tenait `/tickets` et `/flux` en ne faisant varier que les
AFFAIRES. Les idées, les annonces, les sondages et les commandes de badges se lisaient,
eux, élément par élément : les votes d'une idée chargés pour être comptés, sa réponse,
le masquage du lecteur rejoué à chaque cible, les votants d'un sondage, l'option
gagnante d'un sondage clos, trois `session.get` par commande.

## Ce que ce fichier tient

Pour chaque liste de `LISTES`, le nombre de requêtes est le même pour 5 et pour 40
éléments. Les éléments sont VARIÉS : chacun a son auteur, des votes de plusieurs comptes,
des réponses d'auteurs distincts — chaque compte dans son bâtiment, l'auteur de l'élément
hors des répondants —, un sondage sur deux est clos — une source de champ
dérivé que la mesure ne peuplerait pas resterait sans mesure.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.communaute import (
    Idee,
    OptionSondage,
    PetiteAnnonce,
    ReponseCommunaute,
    Sondage,
    VoteIdee,
    VoteSondage,
)
from app.models.copropriete import Copropriete
from app.models.core import Batiment, Lot, RoleUtilisateur
from app.models.validations import CommandeAcces
from tests.aides_base import compte
from tests.aides_http import base_http, client_http
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_requetes import compteur, repetees

#  Les dates posées en jours se rejouent à l'heure où « hier » change de jour.
pytestmark = pytest.mark.usefixtures("heure_hostile")


def _comptes(s: Session, prefixe: str, n: int) -> list[int]:
    """`n` comptes, chacun dans SON bâtiment : un bâtiment partagé ne se lirait qu'une fois
    (la session le garde), et la mesure ne verrait pas une lecture par auteur."""
    copro = Copropriete(nom=f"Témoin {prefixe}", adresse="1 rue Témoin")
    s.add(copro)
    s.flush()
    idents = []
    for i in range(n):
        bat = Batiment(copropriete_id=copro.id, numero=str(i + 1))
        s.add(bat)
        s.flush()
        idents.append(compte(s, prefixe=f"{prefixe}{i}", batiment_id=bat.id).id)
    return idents


def _repondre(s: Session, rubrique: str, cible_id: int, auteurs: list[int]) -> None:
    for auteur in auteurs:
        s.add(
            ReponseCommunaute(rubrique=rubrique, cible_id=cible_id, auteur_id=auteur, contenu="Oui")
        )


def _idees(s: Session, n: int, lecteur: int) -> None:
    for i in range(n):
        #  L'auteur ne répond pas : sa lecture n'est pas masquée par celle d'une réponse.
        (auteur,) = _comptes(s, f"idee{i}a", 1)
        votants = _comptes(s, f"idee{i}v", 2)
        idee = Idee(titre=f"Idée {i}", description="Un banc.", auteur_id=auteur)
        s.add(idee)
        s.flush()
        for votant in [*votants, lecteur][: 2 + i % 2]:
            s.add(VoteIdee(idee_id=idee.id, user_id=votant))
        _repondre(s, "idee", idee.id, votants)


def _annonces(s: Session, n: int, lecteur: int) -> None:
    del lecteur
    for i in range(n):
        (auteur,) = _comptes(s, f"annonce{i}a", 1)
        repondants = _comptes(s, f"annonce{i}r", 2)
        annonce = PetiteAnnonce(titre=f"Annonce {i}", description="Un vélo.", auteur_id=auteur)
        s.add(annonce)
        s.flush()
        _repondre(s, "annonce", annonce.id, repondants)


def _sondages(s: Session, n: int, lecteur: int) -> None:
    """Des sondages (un sur deux clos), des idées et des annonces : le fil lit les trois."""
    hier = il_y_a_jours(1)
    for i in range(n):
        votants = _comptes(s, f"sondage{i}v", 2)
        sondage = Sondage(
            question=f"Question {i} ?", auteur_id=votants[0], cloture_le=hier if i % 2 else None
        )
        s.add(sondage)
        s.flush()
        options = [
            OptionSondage(sondage_id=sondage.id, libelle=x, ordre=k) for k, x in enumerate("AB")
        ]
        s.add_all(options)
        s.flush()
        for votant, option in zip(votants, options):
            s.add(VoteSondage(sondage_id=sondage.id, option_id=option.id, user_id=votant))
    _idees(s, n, lecteur)
    _annonces(s, n, lecteur)


def _commandes(s: Session, n: int, lecteur: int) -> None:
    del lecteur
    copro = Copropriete(nom="Témoin", adresse="1 rue Témoin")
    s.add(copro)
    s.flush()
    for i in range(n):
        bat = Batiment(copropriete_id=copro.id, numero=str(i + 1))
        s.add(bat)
        s.flush()
        lot = Lot(batiment_id=bat.id, numero=f"L{i}")
        s.add(lot)
        s.flush()
        demandeur, valideur = _comptes(s, f"commande{i}c", 2)
        s.add(CommandeAcces(user_id=demandeur, lot_id=lot.id, type="vigik", traite_par_id=valideur))


#: Chaque liste mesurée : sa route, le rôle qui la lit, ce qui la peuple.
LISTES = {
    "/idees": (RoleUtilisateur.propriétaire, _idees),
    "/annonces": (RoleUtilisateur.propriétaire, _annonces),
    "/flux": (RoleUtilisateur.propriétaire, _sondages),
    "/admin/commandes-acces": (RoleUtilisateur.admin, _commandes),
}


def _requetes(route: str, n: int) -> list[str]:
    role, peupler = LISTES[route]
    with base_http() as moteur:
        http, ident = client_http(moteur, role)
        with Session(moteur) as s:
            peupler(s, n, ident)
            s.commit()
        with compteur(moteur) as vues:
            reponse = http.get(route)
        assert reponse.status_code == 200, reponse.text
        corps = reponse.json()
        #  Le fil rend une page (`items`) : il lit pourtant chaque élément avant de la couper.
        rendus = corps["items"] if isinstance(corps, dict) else corps
        assert rendus, "la liste ne rend rien de ce qu'on a peuplé : mesure muette"
        return vues


@pytest.mark.usefixtures("arbre_vide")
@pytest.mark.parametrize("route", sorted(LISTES))
def test_le_compte_de_requetes_ne_croit_pas_avec_les_elements(route):
    peu, beaucoup = _requetes(route, 5), _requetes(route, 40)
    assert len(peu) == len(beaucoup), (
        f"{route} : {len(peu)} requêtes pour 5 éléments, {len(beaucoup)} pour 40 — une "
        "lecture se fait élément par élément. La grouper (une requête pour toute la "
        f"liste, #3431). Les plus répétées, pour 40 :\n{repetees(beaucoup)}"
    )
