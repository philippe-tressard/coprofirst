"""Un compte supprimé ne laisse ni son identifiant ni ses fichiers (#3805).

## Le défaut, mesuré sur un jeu de test (21/12/2026)

La politique servie dit qu'un compte supprimé part « avec les données qui lui sont
rattachées », et que ce qui reste à la copropriété perd son nom. `supprimer_compte`
délie toute référence vers le compte — mais `purger` ne voit que les clés ÉTRANGÈRES.
Sept colonnes nomment un compte sans en avoir : après la suppression, elles gardaient
son identifiant, qu'une sauvegarde ou un export restauré relie à nouveau à la personne.
Et rien n'effaçait les fichiers : la photo de profil, les photos de ses petites
annonces restaient sur le disque, sans ligne qui les cite.

## Ce que ce contrôle tient

1. Chaque colonne `*_id` sans clé étrangère est CLASSÉE : elle désigne un compte, et
   `COMPTES_SANS_CLE` dit ce que la suppression en fait ; ou elle n'en désigne pas,
   et `PAS_UN_COMPTE` dit ce qu'elle désigne. Une colonne neuve échoue par défaut.
2. Par le geste réel : chaque colonne déclarée est remplie, le compte supprimé, et
   plus aucune ligne ne porte son identifiant.
3. Délier ne change pas le FAIT que l'identifiant portait : une validation par
   dérogation le reste, un commentaire saisi pour un présent ne devient pas son
   objection, un compte rendu validé en l'état ne devient pas « validé d'office ».
4. Les fichiers du compte partent — après la validation de la transaction, jamais
   avant : une suppression annulée les garde.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import func, insert, select as sa_select
from sqlmodel import SQLModel

from app.models.communaute import PetiteAnnonce
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.points_conseil import CommentairePoint, PointConseil, PresentPoint
from app.utils import horloge
from app.utils.points_conseil_expedition import _validation_du_point, _validation_present
from app.utils.points_conseil_validation import commentaires_du_point
from app.utils.stockage import stockage
from app.utils.suppression_compte import COMPTES_SANS_CLE, DELIEE, supprimer_compte
from tests.aides_affaire import _compte, _creer, session  # noqa: F401
from tests.aides_hasard import marque_unique

#: Les colonnes `*_id` sans clé étrangère qui NE désignent PAS un compte.
PAS_UN_COMPTE: dict[tuple[str, str], str] = {
    ("commande_acces", "ancien_objet_id"): "un badge (Vigik ou télécommande, selon `type`)",
    ("geste_bail", "bail_id"): "un bail, simple repère : l'historique lui survit (#3974)",
    ("geste_bail", "lot_id"): "un lot, simple repère, pour nommer un bail supprimé (#3974)",
    ("remise_acces", "bail_id"): "un bail, simple repère : la trace lui survit (#3934)",
    ("remise_acces", "objet_id"): "un badge (Vigik ou télécommande, selon `type_acces`)",
    ("annonce_hall", "ticket_id"): "une affaire",
    ("courriel_a_classer", "releve_id"): "une ligne du journal des relèves",
    ("courriel_a_classer", "ticket_id"): "une affaire",
    ("courriel_releve", "ticket_id"): "une affaire",
    ("document", "document_parent_id"): "un document",
    ("document", "diagnostic_rapport_id"): "un rapport de diagnostic",
    ("document", "regle_residence_id"): "une règle de la résidence",
    ("evenement", "contrat_id"): "un contrat",
    ("fil_courriel", "ticket_id"): "une affaire",
    ("flux_masque", "item_id"): "un élément du fil",
    ("lot_import", "batiment_id"): "un bâtiment",
    ("message_verse", "ticket_id"): "une affaire",
    ("message_verse", "versement_id"): "un versement",
    ("message_verse", "evolution_id"): "une suite d'affaire",
    ("point_conseil", "affaire_annexe_id"): "une affaire",
    ("point_conseil_commentaire", "present_id"): "un présent — pas un compte",
    ("point_conseil_present", "membre_cs_id"): "une fiche de l'annuaire du conseil",
    ("point_conseil_present", "membre_syndic_id"): "une fiche de l'annuaire du syndic",
    ("code_connexion_app", "session_id"): "la session que le code ouvrira (#3905)",
    ("refresh_token", "session_id"): "une session de connexion",
    ("remontee_message", "commentaire_id"): "un commentaire",
    ("remontee_message", "evolution_id"): "une suite d'affaire",
    ("reponse_communaute", "cible_id"): "une annonce, une idée ou un sondage",
    ("reponse_relance", "relance_id"): "une relance",
    ("signalement", "cible_id"): "un contenu signalé",
    ("synthese_affaire", "evolution_id"): "une suite d'affaire",
    ("ticket", "prestataire_id"): "un prestataire",
    ("ticket", "contrat_id"): "un contrat",
    ("ticket", "promu_depuis_publication_id"): "une publication d'avant 0210",
    ("ticket", "promu_depuis_evenement_id"): "un évènement",
    ("ticket", "fusionnee_dans_id"): "une affaire",
    ("ticket_evolution", "versement_id"): "un versement",
    ("transcription_pv", "pv_id"): "un procès-verbal",
    ("transcription_pv", "document_id"): "un document",
    ("versement_courriel", "ticket_id"): "une affaire",
    ("versement_courriel", "fil_avant_id"): "une affaire",
    ("versement_courriel", "seuil_evolution_id"): "une suite d'affaire",
}


def _colonnes_sans_cle() -> set[tuple[str, str]]:
    import app.models.core  # noqa: F401 — enregistre toutes les tables

    colonnes = {
        (t.name, c.name)
        for t in SQLModel.metadata.tables.values()
        for c in t.c
        if c.name.endswith("_id") and not c.foreign_keys and not c.primary_key
    }
    #  Cas zéro : une lecture des métadonnées cassée rendrait tout vert.
    assert len(colonnes) > 30, f"seulement {len(colonnes)} colonnes lues"
    return colonnes


def test_toute_colonne_id_sans_cle_est_classee():
    non_classees = sorted(_colonnes_sans_cle() - COMPTES_SANS_CLE.keys() - PAS_UN_COMPTE.keys())
    assert not non_classees, (
        "Colonne `*_id` sans clé étrangère que personne n'a classée : si elle désigne un "
        "compte, `purger` ne la voit pas et la suppression du compte y laisse son "
        "identifiant. La déclarer dans `suppression_compte.COMPTES_SANS_CLE` (avec ce "
        "qu'en fait la suppression), ou dans `PAS_UN_COMPTE` de ce test : "
        f"{non_classees}"
    )


def test_une_colonne_classee_existe_toujours():
    colonnes = _colonnes_sans_cle()
    perimees = sorted((COMPTES_SANS_CLE.keys() | PAS_UN_COMPTE.keys()) - colonnes)
    assert not perimees, f"classées mais absentes du modèle (ou dotées d'une clé) : {perimees}"
    assert not (COMPTES_SANS_CLE.keys() & PAS_UN_COMPTE.keys())


# ── Le geste réel ────────────────────────────────────────────────────────────


def _point(session) -> int:
    return session.execute(
        insert(SQLModel.metadata.tables["point_conseil"])
        .values(debut=datetime(2026, 12, 1, 18, 0))
        .returning(SQLModel.metadata.tables["point_conseil"].c.id)
    ).scalar_one()


def _remplir(session, compte_id: int, autre_id: int) -> None:
    """Une ligne par colonne déclarée « déliée », qui porte `compte_id`."""
    t = SQLModel.metadata.tables
    a = _creer(session, _compte(session), categorie="panne")
    b = _creer(session, _compte(session), categorie="panne")
    point_id = _point(session)
    valeurs = {
        ("versement_courriel", "transfere_par_id"): {"ticket_id": a.id},
        ("versement_courriel", "valide_par_id"): {"ticket_id": a.id, "transfere_par_id": autre_id},
        ("courriel_a_classer", "classe_par_id"): {"releve_id": 1},
        ("point_conseil", "valide_par_id"): {"debut": datetime(2026, 12, 2, 18, 0)},
        ("point_conseil_present", "valide_par_id"): {"point_id": point_id, "nature": "invite"},
        ("point_conseil_commentaire", "saisi_par_id"): {"point_id": point_id},
        ("affaire_liee", "fusion_ecartee_par_id"): {"affaire_id": a.id, "liee_id": b.id},
        ("evenement", "saisi_pour_user_id"): {"titre": "Visite", "debut": datetime(2026, 12, 3)},
    }
    deliees = {cle for cle, traitement in COMPTES_SANS_CLE.items() if traitement == DELIEE}
    assert deliees == valeurs.keys(), (
        "Une colonne déliée sans ligne de test (ou l'inverse) : ajouter sa ligne à "
        f"`_remplir` — {sorted(deliees ^ valeurs.keys())}"
    )
    for (table, colonne), champs in valeurs.items():
        session.execute(insert(t[table]).values(**champs, **{colonne: compte_id}))
    session.commit()


def test_le_compte_supprime_ne_laisse_aucun_identifiant(session):
    compte, autre = _compte(session), _compte(session, role=RoleUtilisateur.admin)
    compte_id = compte.id
    _remplir(session, compte_id, autre.id)

    supprimer_compte(session, compte_id)
    session.commit()

    t = SQLModel.metadata.tables
    restes = {
        f"{table}.{colonne}": n
        for table, colonne in COMPTES_SANS_CLE
        if (
            n := session.execute(
                sa_select(func.count())
                .select_from(t[table])
                .where(t[table].c[colonne] == compte_id)
            ).scalar_one()
        )
    }
    assert not restes, f"identifiant du compte supprimé encore porté par : {restes}"


def test_delier_garde_le_fait_que_l_identifiant_portait(session):
    admin = _compte(session, role=RoleUtilisateur.admin)
    point = PointConseil(debut=datetime(2026, 12, 1, 18, 0), etat="valide")
    session.add(point)
    session.flush()
    present = PresentPoint(point_id=point.id, nature="invite", prenom="Alix", nom="Exemple")
    session.add(present)
    session.flush()
    #  Le geste réel : l'administrateur valide POUR le présent, avec un commentaire.
    present.valide_le = horloge.maintenant()
    present.valide_par_id = admin.id
    present.par_derogation = True
    session.add(
        CommentairePoint(
            point_id=point.id,
            present_id=present.id,
            contenu="Accord par téléphone.",
            saisi_par_id=admin.id,
            par_derogation=True,
        )
    )
    point.valide_le = horloge.maintenant()
    point.valide_par_id = admin.id
    point.valide_en_l_etat = True
    session.commit()

    supprimer_compte(session, admin.id)
    session.commit()
    session.expire_all()
    point, present = session.get(PointConseil, point.id), session.get(PresentPoint, present.id)

    assert present.valide_par_id is None and point.valide_par_id is None
    assert "par dérogation" in _validation_present(session, point, present)
    assert "en l’état par l’administration" in _validation_du_point(session, point, tous=False)
    (commentaire,) = commentaires_du_point(session, point.id)
    assert commentaire.saisi_par_id is None and commentaire.par_derogation, (
        "le commentaire saisi par l'administrateur est devenu une objection du présent"
    )


# ── Les fichiers ─────────────────────────────────────────────────────────────


def _fichiers(session, disque) -> tuple[Utilisateur, list[str]]:
    st = stockage()
    #  Des clés propres à l'appel : un fichier qu'une ligne d'un autre test cite encore
    #  reste sur le disque (#3832), et c'est la règle.
    n = marque_unique(8)
    cles = [f"avatars/compte-{n}.webp", f"annonces/velo-1-{n}.webp", f"annonces/velo-2-{n}.webp"]
    for cle in cles:
        st.ecrire(cle, b"image")
    compte = _compte(session)
    compte.photo_url = st.url(cles[0])
    session.add(compte)
    session.add(
        PetiteAnnonce(
            titre="Vélo",
            description="Vélo de ville.",
            auteur_id=compte.id,
            photos_json=json.dumps([st.url(c) for c in cles[1:]]),
        )
    )
    session.commit()
    return compte, cles


def test_les_fichiers_du_compte_partent_apres_la_validation(session, disque_jetable):
    compte, cles = _fichiers(session, disque_jetable)
    supprimer_compte(session, compte.id)
    assert all(stockage().existe(c) for c in cles), "effacés avant la validation"
    session.commit()
    restes = [c for c in cles if stockage().existe(c)]
    assert not restes, f"fichiers du compte supprimé restés sur le disque : {restes}"


def test_une_suppression_annulee_garde_les_fichiers(session, disque_jetable):
    compte, cles = _fichiers(session, disque_jetable)
    supprimer_compte(session, compte.id)
    session.rollback()
    session.commit()  # une transaction suivante validée n'efface rien non plus
    assert all(stockage().existe(c) for c in cles)
    assert session.get(Utilisateur, compte.id) is not None
