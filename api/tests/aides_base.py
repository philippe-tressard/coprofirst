"""Une base de test et des comptes de test, écrits une fois (#1495).

## Pourquoi cette aide existe (30/09/2026)

- **La base de test** (un moteur + `create_all`) était
  recopiée dans trente-quatre fichiers ; la version « de référence » vivait dans
  `aides_badges.py`, un nom qui n'avait rien à voir, importé par des tests qui
  ne parlaient pas de badges. Elle est ici, et `conftest.py` en fait la fixture
  `session` que tout test reçoit sans l'importer.
- **La fabrique de compte** était recopiée dans quarante-huit fichiers — avec,
  dans chacun, un mot de passe passé sous un nom de champ qui **n'existe
  pas** dans `Utilisateur` (le vrai est `hashed_password`). SQLModel l'ignorait sans un mot ; la
  copie s'est propagée parce que personne ne pouvait la voir échouer.
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Callable

from sqlmodel import Session, SQLModel, select

from app.dialecte import poser_schema, retirer_schema, schema_jetable, url_dans_schema
from app.models.core import Utilisateur
from app.utils import horloge
import pytest
from tests.aides_hasard import marque_unique


def url_des_tests() -> str:
    """Le serveur PostgreSQL des tests (`TESTS_BASE_URL`) — sans lui, aucune base."""
    url = os.environ.get("TESTS_BASE_URL")
    assert url, (
        "TESTS_BASE_URL absent : la suite exige un serveur PostgreSQL "
        "(postgresql+psycopg://essai:essai@127.0.0.1:5432/essai)"
    )
    return url


def moteur_de_test(*, schema: bool = True, cles_etrangeres: bool = False):
    """Une base PostgreSQL propre à l'appelant : un SCHÉMA neuf, retiré à la fin du test.

    `schema=False` rend une base VIDE : c'est ce qu'il faut pour éprouver une
    migration sur les tables qu'elle trouvait, écrites à la main par le test.

    **Les clés sont suspendues sauf `cles_etrangeres=True`** : bien des fixtures
    écrivent un enfant sans son parent. Un test qui juge une SUPPRESSION ou une
    contrainte les demande, et reçoit la règle de la production.

    🔴 **Retiré à la fin du TEST, pas à la libération du moteur** : un moteur gardé
    en vie par une référence de module (un `engine` remplacé, une fermeture) ne
    l'était qu'à la sortie du processus. Deux mesures complètes ont rempli ainsi
    le disque de la base d'essai, en plein passage (09/10/2026). Et chaque
    connexion se FERME dès qu'elle est rendue (`NullPool`) : avec un pool, la
    suite dépassait `max_connections` (« too many clients », 09/10/2026).
    """
    moteur, retirer = schema_jetable(url_des_tests(), cles_etrangeres=cles_etrangeres)
    _A_RETIRER.append(retirer)
    if schema:
        creer_les_tables(moteur)
    return moteur


def creer_les_tables(moteur) -> None:
    """Toutes les tables de l'application dans la base de `moteur`, NEUVE.

    `checkfirst=False` : le schéma est NEUF, aucune table n'y existe. La
    vérification coûtait une requête au catalogue par table — 89 —, et
    ces requêtes ralentissent avec chaque schéma resté sur le serveur.

    🔴 **En AUTOCOMMIT : chaque instruction est sa propre transaction.** Dans une
    seule, `create_all` gardait 1 465 verrous jusqu'à son `commit` ; quatre workers
    qui posaient leur schéma au même instant épuisaient la table partagée du serveur
    — « increase max_locks_per_transaction » (#2279). Rien n'est perdu : un schéma
    jetable à moitié posé est retiré avec son test.
    """
    SQLModel.metadata.create_all(
        moteur.execution_options(isolation_level="AUTOCOMMIT"), checkfirst=False
    )


def adresse_de_test() -> tuple[str, Callable[[], None]]:
    """L'adresse d'un schéma neuf, pour ce qui prend une URL ; et le geste qui le retire.

    Pour une base qui dure plus qu'un test (fixture de module) ou qu'un autre
    processus ouvre (une ligne de commande). L'appelant libère ses moteurs avant
    de retirer : un pool garde ses connexions, et le retrait les attendrait.
    """
    url = url_des_tests()
    nom = poser_schema(url)
    adresse = url_dans_schema(url, nom).render_as_string(hide_password=False)
    return adresse, lambda: retirer_schema(url, nom)


#: Les schémas posés pendant le test en cours — retirés par la fixture
#: `_retirer_schemas_du_test` de `conftest.py` à la fin du test.
_A_RETIRER: list = []


def retirer_schemas_du_test() -> None:
    """Retire les schémas posés par le test qui s'achève — appelé par `conftest.py`."""
    while _A_RETIRER:
        retirer = _A_RETIRER.pop()
        try:
            retirer()
        except Exception as exc:  # noqa: BLE001 — un retrait manqué ne fait pas échouer le test
            warnings.warn(f"schéma de test non retiré : {exc}", stacklevel=1)


def compte(session: Session, *, prefixe: str = "compte", **champs) -> Utilisateur:
    """Un compte ACTIF, de courriel unique, écrit et relu.

    Tout champ d'`Utilisateur` se passe par nom (`roles_json=`, `statut=`,
    `role=`, `prenom=`…) et prime sur les défauts. Un nom qui n'est PAS un champ
    lève : c'est ce qui a manqué pendant que le faux champ se recopiait.
    """
    inconnus = set(champs) - set(Utilisateur.model_fields)
    assert not inconnus, f"champ(s) inconnu(s) d'Utilisateur : {sorted(inconnus)}"
    valeurs = {
        "email": f"{prefixe}-{marque_unique(8)}@exemple.test",
        "hashed_password": "x",
        "prenom": "Prénom",
        "nom": "Nom",
        "actif": True,
        #  L'accord à la mesure d'audience, DONNÉ (#4226) : ces tests-là comptent des visites.
        #  Le défaut fermé du modèle et la question se jugent dans `test_accord_mesure.py`.
        "opt_out_telemetrie": False,
        "telemetrie_repondu_le": horloge.maintenant(),
    }
    valeurs.update(champs)
    u = Utilisateur(**valeurs)
    session.add(u)
    session.commit()
    session.refresh(u)
    return u


def sauvegarde_reussie(session: Session):
    """Une sauvegarde aboutie il y a une heure : ce qu'exige une commande qui efface."""
    from datetime import timedelta

    from app.models.sauvegarde import HistoriqueSauvegarde, StatutSauvegarde
    from app.utils import horloge

    ligne = HistoriqueSauvegarde(
        statut=StatutSauvegarde.reussie, terminee_le=horloge.maintenant() - timedelta(hours=1)
    )
    session.add(ligne)
    session.commit()
    return ligne


@pytest.fixture()
def administrateur(session) -> Utilisateur:
    """Un administrateur ACTIF : le lecteur de qui lit tout, pour un test qui appelle une
    lecture « au nom de » sans éprouver la visibilité (la synthèse d'un contrat, la liste
    des contrats). Un fichier l'IMPORTE pour que pytest la trouve."""
    return compte(session, prefixe="admin", roles_json="admin")


def auteur_partage(session: Session) -> int:
    """L'identifiant d'UN auteur, créé au premier appel puis relu par son courriel.

    `Ticket.auteur_id`, `Publication.auteur_id` et `Evenement.auteur_id` sont NOT
    NULL : un contenu sans auteur ne s'écrit pas. À la différence de `compte`, deux
    appels rendent le même compte. `test_perimetres_arbre.py` et
    `test_perimetres_router.py` portaient chacun ce corps (#2950).
    """
    existant = session.exec(
        select(Utilisateur).where(Utilisateur.email == "auteur@test.test")
    ).first()
    if existant:
        return existant.id
    u = Utilisateur(nom="A", prenom="B", email="auteur@test.test", actif=True)
    session.add(u)
    session.commit()
    return u.id


def poser(moteur, *objets) -> list[int]:
    """Écrit ces objets dans la base de ce moteur, dans une session à part, et rend leurs
    identifiants dans l'ordre. `test_masquages.py` et `test_ecrans_communaute.py` le
    portaient chacun."""
    with Session(moteur) as s:
        for o in objets:
            s.add(o)
        s.commit()
        return [o.id for o in objets]


@pytest.fixture(name="session_fk")
def session_fk_fixture():
    """La règle de l'APPLICATION : clés étrangères actives, comme en production (#3440)."""
    with Session(moteur_de_test(cles_etrangeres=True)) as s:
        yield s


def deleguer(session: Session, mandant, aidant, statut=None, **champs):
    """Une délégation créée par la personne aidée, ACTIVE depuis hier par défaut ; tout
    autre champ se passe par nom. Écrite trois fois, en deux fichiers, avant #3462."""
    from datetime import timedelta

    from app.models.core import Delegation, StatutDelegation
    from app.utils import horloge

    d = Delegation(
        mandant_id=mandant.id,
        aidant_id=aidant.id,
        cree_par_id=mandant.id,
        statut=statut or StatutDelegation.active,
        **({"date_debut": horloge.aujourd_hui() - timedelta(days=1)} | champs),
    )
    session.add(d)
    session.commit()
    return d


def rattacher_un_lot(session: Session, ident: int, **champs):
    """Le logement n° 15, au 2ᵉ étage, dont le compte `ident` est propriétaire ; tout
    autre champ du lot se passe par nom. Recopié dans deux fichiers avant #3462."""
    from app.models.copropriete import Lot, NatureLot, TypeLot
    from app.models.core import TypeLien, UserLot

    lot = Lot(
        **{"numero": "15", "type": TypeLot.appartement, "nature": NatureLot.logement, "etage": 2}
        | champs
    )
    session.add(lot)
    session.flush()
    session.add(UserLot(user_id=ident, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=True))
    session.commit()
    return lot


#: Une clé de maintenance d'essai, à la longueur exigée.
CLE_MAINTENANCE = "cle-de-test-de-maintenance-de-trente-deux-caracteres"


@pytest.fixture
def entetes_cle(monkeypatch):
    """Pose une clé de maintenance d'essai et rend l'en-tête qui la porte."""
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "maintenance_key", CLE_MAINTENANCE)
    return {"x-maintenance-key": CLE_MAINTENANCE}


@pytest.fixture
def client(session):
    """L'API servie sur la session du test ; le test désigne ensuite qui est connecté."""
    from fastapi.testclient import TestClient

    from app.database import get_session
    from app.main import app

    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()
