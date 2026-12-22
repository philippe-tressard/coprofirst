"""Le rattrapage des restes des comptes supprimés avant #3805 (#3832).

Ce que ce contrôle tient, sur un jeu de test :

1. **À blanc par défaut** : la commande compte, et ne change rien.
2. **Appliquée**, elle vide les identifiants qui ne désignent plus aucun compte — et
   ceux-là seulement — et efface les fichiers que rien ne cite — sauf les récents.
3. **Idempotente** : relancée, elle ne trouve plus rien.
4. **Une valeur illisible en base suspend tout effacement de fichier.**
5. Le journal dit des nombres, jamais une clé de fichier (elle porte souvent un nom).

⚠️ Test de rattrapage : il se retire quand le rattrapage a été appliqué partout où il
devait l'être (`standards/06` §3), comme un test de migration.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime

from sqlalchemy import func, insert, select
from sqlmodel import SQLModel

from app.models.communaute import PetiteAnnonce
from app.models.fichiers_recus import FichierRecu
from app.utils.restes_comptes_supprimes import AGE_MINIMUM_HEURES, _principal, rattraper
from app.utils.stockage import stockage
from tests.aides_base import compte

#: Un identifiant qu'aucun compte ne porte : celui d'un compte supprimé avant #3805.
DISPARU = 987_654


def _ligne(session, table: str, colonne: str, valeur: int, **champs) -> None:
    session.execute(insert(SQLModel.metadata.tables[table]).values(**champs, **{colonne: valeur}))
    session.commit()


def _identifiants(session) -> None:
    vivant = compte(session).id
    for valeur in (DISPARU, vivant):
        _ligne(
            session,
            "evenement",
            "saisi_pour_user_id",
            valeur,
            titre="Visite",
            debut=datetime(2026, 12, 3),
        )
        _ligne(session, "courriel_a_classer", "classe_par_id", valeur, releve_id=1)


def _porteurs(session, table: str, colonne: str) -> list:
    t = SQLModel.metadata.tables[table]
    return sorted((v for (v,) in session.execute(select(t.c[colonne])) if v is not None), key=str)


def test_a_blanc_compte_sans_rien_changer(session, disque_jetable):
    _identifiants(session)
    rendu = rattraper(session)
    assert rendu["mode"] == "à blanc"
    assert rendu["identifiants"]["evenement.saisi_pour_user_id"] == 1
    assert rendu["identifiants"]["courriel_a_classer.classe_par_id"] == 1
    assert DISPARU in _porteurs(session, "evenement", "saisi_pour_user_id")


def test_applique_ne_vide_que_les_orphelins_et_se_relance_sans_effet(session, disque_jetable):
    _identifiants(session)
    rattraper(session, appliquer=True)
    session.expire_all()
    for table, colonne in (
        ("evenement", "saisi_pour_user_id"),
        ("courriel_a_classer", "classe_par_id"),
    ):
        restants = _porteurs(session, table, colonne)
        assert DISPARU not in restants, f"{table}.{colonne} garde l'identifiant disparu"
        assert len(restants) == 1, (
            f"{table}.{colonne} : l'identifiant d'un compte VIVANT a été vidé"
        )
    #  Le fait reste : la ligne n'est pas supprimée.
    t = SQLModel.metadata.tables["evenement"]
    assert session.execute(select(func.count()).select_from(t)).scalar_one() == 2
    assert not any(rattraper(session, appliquer=True)["identifiants"].values())


# ── Les fichiers ─────────────────────────────────────────────────────────────


def _ecrire(cle: str, *, age_heures: float) -> None:
    stockage().ecrire(cle, b"image")
    instant = time.time() - age_heures * 3600
    os.utime(stockage().chemin(cle), (instant, instant))


def _fichiers(session) -> dict[str, str]:
    vieux = AGE_MINIMUM_HEURES + 1
    cles = {
        "avatar_orphelin": "avatars/abc_Prenom_Nom.webp",
        "avatar_cite": "avatars/def_cite.webp",
        "annonce_orpheline": "annonces/vieille.webp",
        "annonce_citee": "annonces/citee.webp",
        "annonce_recente": "annonces/recente.webp",
    }
    for nom, cle in cles.items():
        _ecrire(cle, age_heures=1 if nom == "annonce_recente" else vieux)
    auteur = compte(session, photo_url=stockage().url(cles["avatar_cite"]))
    session.add(
        PetiteAnnonce(
            titre="Vélo",
            description="Vélo de ville.",
            auteur_id=auteur.id,
            perimetre_cible=None,
            photos_json=json.dumps([stockage().url(cles["annonce_citee"])]),
        )
    )
    session.commit()
    return cles


def test_les_fichiers_sans_porteur_se_comptent_puis_partent(session, disque_jetable, caplog):
    cles = _fichiers(session)
    a_blanc = rattraper(session)
    assert a_blanc["fichiers"] == {"avatars": 1, "annonces": 1}
    assert a_blanc["fichiers_recents_epargnes"] == 1
    assert all(stockage().existe(c) for c in cles.values()), "à blanc a effacé"

    with caplog.at_level(logging.INFO):
        rendu = rattraper(session, appliquer=True)
    assert rendu["fichiers_effaces"] == 2
    partis = {n for n, c in cles.items() if not stockage().existe(c)}
    assert partis == {"avatar_orphelin", "annonce_orpheline"}, partis
    assert "Prenom_Nom" not in caplog.text and "vieille" not in caplog.text, (
        "une clé de fichier au journal : elle porte le nom de la personne"
    )
    assert "restes_comptes_rattrapes" in caplog.text
    assert rattraper(session, appliquer=True)["fichiers_effaces"] == 0


def test_une_valeur_illisible_suspend_l_effacement_des_fichiers(session, disque_jetable):
    cles = _fichiers(session)
    compte(session, photo_url="/uploads/../hors-racine.webp")
    rendu = rattraper(session, appliquer=True)
    assert rendu["valeurs_illisibles"] == 1
    assert rendu["fichiers_effaces"] == 0
    assert all(stockage().existe(c) for c in cles.values())


def test_une_ligne_fichier_recu_sans_fichier_se_compte_puis_part(session, disque_jetable):
    """#3888 : la ligne d'un fichier effacé avant le correctif garde sa clé en clair."""
    ancienne = datetime(2026, 12, 1)
    lignes = {
        "orpheline": FichierRecu(cle="avatars/3888_Prenom_Nom.jpg", cree_le=ancienne),
        "recente": FichierRecu(cle="fichiers/3888_envoi_en_cours.jpg"),
        "presente": FichierRecu(cle="fichiers/3888_present.jpg", cree_le=ancienne),
    }
    stockage().ecrire(lignes["presente"].cle, b"x")
    session.add_all(lignes.values())
    session.commit()

    assert rattraper(session)["cles_sans_fichier"] == 1
    assert len(session.exec(select(FichierRecu.cle)).all()) == 3, "à blanc a retiré"

    assert rattraper(session, appliquer=True)["cles_sans_fichier"] == 1
    restantes = set(session.execute(select(FichierRecu.cle)).scalars())
    assert restantes == {lignes["recente"].cle, lignes["presente"].cle}
    assert rattraper(session, appliquer=True)["cles_sans_fichier"] == 0


def test_la_commande_refuse_un_argument_inconnu():
    assert _principal(["--appliqer"]) == 2


def test_un_fichier_qui_resiste_n_empeche_ni_les_autres_ni_le_journal(
    session, disque_jetable, monkeypatch, caplog
):
    cles = _fichiers(session)
    from app.utils.stockage import StockageDisque

    vrai = StockageDisque.supprimer

    def supprimer(self, cle):
        if cle.startswith("avatars/"):
            raise PermissionError(cle)
        vrai(self, cle)

    monkeypatch.setattr(StockageDisque, "supprimer", supprimer)
    with caplog.at_level(logging.INFO):
        rendu = rattraper(session, appliquer=True)
    assert rendu["fichiers_en_echec"] == 1 and rendu["fichiers_effaces"] == 1
    assert not stockage().existe(cles["annonce_orpheline"])
    assert "restes_comptes_rattrapes" in caplog.text and "1 en échec" in caplog.text
