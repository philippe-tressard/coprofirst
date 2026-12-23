"""La purge d'une ligne et de tout ce qui la référence — clés étrangères ACTIVES.

## Pourquoi ce test existe (#546, 28/08/2026)

`supprimer_utilisateur` nettoyait **onze** familles de dépendances, énumérées à la
main. Le modèle en compte **cinquante-six**, dont trente-sept obligatoires : les
publications, tickets, messages, idées, sondages et signalements d'un compte
supprimé restaient en base, à pointer vers un identifiant disparu.

## Ce que ce test fait

Il monte un moteur **dédié**, avec les clés étrangères **vérifiées**, sur la vraie
déclaration des modèles. Il n'exerce donc pas l'application — mais il n'exerce pas
non plus une maquette : c'est le schéma réel qui refuse ou accepte.

Ce qu'il verrouille : **une purge qui laisserait un orphelin échouerait ici**, au
`commit`, sans qu'on ait à énumérer les tables.
"""

import pytest
from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table
from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel, select

from app.models.communaute import PetiteAnnonce
from app.models.core import Utilisateur
from app.utils.purge_referentielle import purger, references_entrantes
from tests.aides_base import session_fk_fixture  # noqa: F401 — la fixture `session_fk`


def test_les_cles_sont_bien_verifiees_sur_cette_base(session_fk):
    """Cas zéro du test lui-même : sans cela, tout ce qui suit passerait à vide."""
    session_fk.add(PetiteAnnonce(titre="Orpheline", description="…", auteur_id=99999))
    with pytest.raises(IntegrityError):
        session_fk.commit()


def test_les_references_sont_lues_dans_les_metadonnees_pas_recitees():
    """C'est la propriété qui distingue ce module d'une liste tenue à la main.

    Le compte exact n'est pas figé — il augmentera. Ce qui est vérifié, c'est
    qu'il est du bon ORDRE DE GRANDEUR : une liste de onze, c'était le défaut.
    """
    refs = references_entrantes("utilisateur")
    assert len(refs) > 40, (
        f"seulement {len(refs)} références lues — la lecture des métadonnées est cassée"
    )
    obligatoires = [r for r in refs if r[2]]
    #  31 avant #1688/#1821, qui ont rendu facultatifs les auteurs des contenus
    #  gardés : leur liste se lit dans `suppression_compte`, et
    #  `test_references_au_compte_declarees` la tient. Ici, l'ordre de grandeur.
    assert len(obligatoires) >= 10
    #  Une table à auteur OBLIGATOIRE doit en faire partie. C'était `publication`,
    #  qui a révélé le défaut ; elle est supprimée depuis le 30/09/2026 (#1177).
    assert any(t.name == "idee" and c.name == "auteur_id" for t, c, _ in refs)


def test_supprimer_un_compte_emporte_son_contenu_et_ne_laisse_aucun_orphelin(session_fk):
    """Le cas qui échouait : un compte avec un contenu à auteur OBLIGATOIRE.

    Sans purge, `DELETE FROM utilisateur` faisait tenter à l'ORM un
    `UPDATE publication SET auteur_id = NULL` — refusé, la colonne est NOT NULL.
    La table `publication` n'existe plus (#1177) et l'idée est gardée depuis
    #1821 ; la petite annonce, PERSONNELLE, porte la même contrainte et tient le cas.
    """
    auteur = Utilisateur(email="auteur@test", hashed_password="x", prenom="A", nom="B")
    session_fk.add(auteur)
    session_fk.commit()
    session_fk.refresh(auteur)
    session_fk.add(PetiteAnnonce(titre="Vélo", description="…", auteur_id=auteur.id))
    session_fk.commit()

    comptes = purger(session_fk, "utilisateur", auteur.id)
    session_fk.commit()

    assert session_fk.exec(select(PetiteAnnonce)).all() == []
    assert session_fk.exec(select(Utilisateur)).all() == []
    assert comptes.get("petite_annonce") == 1


def test_une_reference_NULLABLE_est_deliee_et_sa_ligne_reste(session_fk):
    """La règle a deux moitiés, et celle-ci est la moins évidente.

    Une publication n'existe pas sans son auteur — elle part. Un objet dont
    l'utilisateur n'est qu'un détail (« traité par », « déclenché par ») garde son
    existence : c'est la référence qui s'efface, pas la ligne.
    """
    from app.models.core import DemandeModificationProfil

    demandeur = Utilisateur(email="d@test", hashed_password="x", prenom="D", nom="E")
    traiteur = Utilisateur(email="t@test", hashed_password="x", prenom="T", nom="F")
    session_fk.add(demandeur)
    session_fk.add(traiteur)
    session_fk.commit()
    session_fk.refresh(demandeur)
    session_fk.refresh(traiteur)
    session_fk.add(
        DemandeModificationProfil(
            utilisateur_id=demandeur.id, traite_par_id=traiteur.id, champs_json="{}"
        )
    )
    session_fk.commit()

    purger(session_fk, "utilisateur", traiteur.id)
    session_fk.commit()

    restantes = session_fk.exec(select(DemandeModificationProfil)).all()
    assert len(restantes) == 1, "la demande devait SURVIVRE à la suppression de son traiteur"
    assert restantes[0].traite_par_id is None


def test_la_purge_descend_sur_plusieurs_etages(session_fk):
    """Un lot porte ses baux, un bail ses objets remis : tout part avec le lot.

    Les affaires (#1688) puis les sondages (#1821) ne servent plus d'exemple :
    leur auteur est facultatif, ils restent. Le bailleur non plus depuis #3778 :
    un bail peut n'en avoir aucun, la purge le délie (l'étape 10 de
    `supprimer_compte` supprime le bail, `test_locataire_arrivant`). Le lot, lui,
    est obligatoire — et l'objet remis n'existe pas hors du bail qui le porte.
    """
    from datetime import date

    from app.models.bailleur import LocationBail, RemiseObjet
    from app.models.copropriete import Lot

    bailleur = Utilisateur(email="a@test", hashed_password="x", prenom="A", nom="B")
    lot, autre = Lot(numero="12"), Lot(numero="13")
    for ligne in (bailleur, lot, autre):
        session_fk.add(ligne)
    session_fk.commit()
    bail = LocationBail(lot_id=lot.id, bailleur_id=bailleur.id, date_entree=date(2026, 1, 1))
    session_fk.add(bail)
    session_fk.commit()
    session_fk.add(RemiseObjet(bail_id=bail.id, libelle="Clé porte palière"))
    session_fk.commit()

    purger(session_fk, "lot", lot.id)
    session_fk.commit()

    assert session_fk.exec(select(LocationBail)).all() == []
    assert session_fk.exec(select(RemiseObjet)).all() == [], (
        "l'objet remis part avec le bail : il n'existe pas sans lui"
    )
    assert session_fk.exec(select(Lot)).all() != [], "l'autre lot devait rester"
    assert session_fk.exec(select(Utilisateur)).all() != [], "le bailleur devait rester"


@pytest.mark.parametrize("cible", ["lot", "plan_zone"])
def test_une_table_de_liaison_sans_id_part_avec_l_un_de_ses_parents(session_fk, cible):
    """`plan_zone_lot` a pour clé la paire (zone, lot) : aucune colonne `id` à lire (#3931).

    La purge d'un lot levait `KeyError: 'id'`, même quand la table était vide.
    """
    from app.models.copropriete import Lot
    from app.models.plan import PlanNiveau, PlanZone, PlanZoneLot

    niveau, lots = PlanNiveau(etage=1), [Lot(numero="12"), Lot(numero="13")]
    session_fk.add_all([niveau, *lots])
    session_fk.commit()
    zones = [PlanZone(niveau_id=niveau.id, nature="lot", contour="[]") for _ in range(2)]
    session_fk.add_all(zones)
    session_fk.commit()
    #  Une zone à deux lots, et le premier lot dans une seconde zone.
    paires = [(zones[0].id, lots[0].id), (zones[0].id, lots[1].id), (zones[1].id, lots[0].id)]
    session_fk.add_all([PlanZoneLot(zone_id=z, lot_id=lot) for z, lot in paires])
    session_fk.commit()
    rang, ligne_id = (1, lots[0].id) if cible == "lot" else (0, zones[0].id)

    comptes = purger(session_fk, cible, ligne_id)
    session_fk.commit()

    restent = {(x.zone_id, x.lot_id) for x in session_fk.exec(select(PlanZoneLot)).all()}
    assert restent == {p for p in paires if p[rang] != ligne_id}
    assert comptes == {"plan_zone_lot": 2, cible: 1}
    #  L'autre parent survit : seule la liaison dépendait de la ligne purgée.
    assert len(session_fk.exec(select(PlanZone)).all()) == (2 if cible == "lot" else 1)
    assert len(session_fk.exec(select(Lot)).all()) == (1 if cible == "lot" else 2)


def test_une_liaison_sans_id_que_l_on_reference_est_refusee(session_fk, monkeypatch):
    """Ses enfants ne se retrouveraient pas par un `id` : la purge le dit, sans rien effacer."""
    schema = MetaData()
    Table("parent", schema, Column("id", Integer, primary_key=True))
    Table(
        "liaison",
        schema,
        Column("parent_id", Integer, ForeignKey("parent.id"), primary_key=True),
        Column("rang", Integer, primary_key=True),
    )
    Table("enfant", schema, Column("liaison_id", Integer, ForeignKey("liaison.parent_id")))
    monkeypatch.setattr(SQLModel, "metadata", schema)
    with pytest.raises(RuntimeError, match="liaison.*enfant"):
        purger(session_fk, "parent", 1)


def test_purger_une_ligne_inexistante_ne_fait_rien_et_ne_leve_pas(session_fk):
    """Cas zéro : la purge est appelée après un `get` qui a pu rendre `None`."""
    comptes = purger(session_fk, "utilisateur", 99999)
    session_fk.commit()
    assert comptes.get("utilisateur") == 1  # le DELETE porte sur zéro ligne, sans erreur
