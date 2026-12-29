"""Le relevé de la nuit des fichiers envoyés que rien ne cite : une liste, aucun effacement.

1. Y entre un envoi NOTÉ, de plus de trente jours, que rien ne cite — et lui seul.
2. Une citation compte où qu'elle soit et quelle que soit son écriture : colonne prévue, nom nu
   d'un réglage, texte riche, adresse encodée, JSON échappé, table sans modèle.
3. Une valeur illisible, une table non lue, une erreur : INCONNU, et aucune liste.
4. Le journal dit un identifiant, un jour, un type, une taille — jamais un nom.
5. 🔒 Un nom de colonne qui a l'air de citer un fichier se déclare, ou la CI rougit.
"""

from __future__ import annotations

import ast
import logging
import re
import uuid
from pathlib import Path

import pytest
from sqlalchemy import LargeBinary, text
from sqlmodel import SQLModel

import app.models  # noqa: F401 — enregistre toutes les tables
from app.models.communaute import PetiteAnnonce
from app.models.core import ConfigSite
from app.models.fichiers_recus import FichierRecu
from app.utils import fichiers_non_rattaches as module
from app.utils.fichiers_non_rattaches import AGE_JOURS, colonne_connue, en_clair, relever
from app.utils.stockage import stockage
from tests.aides_base import compte
from tests.aides_hasard import marque_unique
from tests.aides_horloge import il_y_a_jours

pytestmark = pytest.mark.usefixtures("heure_hostile")

NOM = "releve-de-quelquun"


def _envoi(session, jours: int = AGE_JOURS + 1, dossier: str = "fichiers", ecrire=True) -> str:
    cle = f"{dossier}/{uuid.uuid4().hex}_{NOM}.jpg"
    session.add(FichierRecu(cle=cle, cree_le=il_y_a_jours(jours)))
    session.commit()
    if ecrire:
        stockage().ecrire(cle, b"12345")
    return cle


def _cles(releve) -> set[str]:
    return {f.cle for f in releve.fichiers}


def _annonce(session, **champs) -> None:
    auteur = compte(session)
    valeurs = {"titre": "Vélo", "description": "à vendre", "auteur_id": auteur.id, **champs}
    session.add(PetiteAnnonce(**valeurs))
    session.commit()


def test_un_vieil_envoi_que_rien_ne_cite_entre_dans_la_liste_et_reste_en_place(
    disque_jetable, session
):
    vieux, recent = _envoi(session), _envoi(session, jours=AGE_JOURS - 1)
    releve = relever(session)
    assert _cles(releve) >= {vieux} and recent not in _cles(releve)
    assert stockage().lire(vieux) == b"12345"
    assert session.query(FichierRecu).filter_by(cle=vieux).count() == 1


def test_un_fichier_dont_l_envoi_n_est_pas_note_n_y_entre_jamais(disque_jetable, session):
    cle = f"fichiers/{uuid.uuid4().hex}_ancien.jpg"
    stockage().ecrire(cle, b"x")
    assert cle not in _cles(relever(session))


def test_un_envoi_sans_fichier_ou_sans_prefixe_est_compte_a_part(disque_jetable, session):
    avant = relever(session)
    absent = _envoi(session, ecrire=False)
    session.add(FichierRecu(cle="fichiers/plan.pdf", cree_le=il_y_a_jours(99)))
    session.commit()
    stockage().ecrire("fichiers/plan.pdf", b"x")
    apres = relever(session)
    assert apres.sans_fichier == avant.sans_fichier + 1
    assert apres.sans_prefixe == avant.sans_prefixe + 1
    assert not {absent, "fichiers/plan.pdf"} & _cles(apres)


ECRITURES = {
    "colonne prévue": lambda s, cle: _annonce(s, photos_json=f'["/uploads/{cle}"]'),
    "texte riche": lambda s, cle: _annonce(s, description=f'<img src="/uploads/{cle}">'),
    "adresse encodée": lambda s, cle: _annonce(
        s, description="/uploads/" + cle.replace("/", "%2F").replace("_", "%5F")
    ),
    "JSON échappé": lambda s, cle: _annonce(s, description='["' + cle.replace("/", "\\u002f")),
    "majuscules": lambda s, cle: _annonce(s, description=cle.upper()),
    "nom nu d'un réglage": lambda s, cle: s.add(
        ConfigSite(cle=f"essai_{marque_unique(8)}", valeur=cle.split("/")[1])
    ),
}


@pytest.mark.parametrize("ecriture", ECRITURES)
def test_un_fichier_cite_n_entre_pas_dans_la_liste(disque_jetable, session, ecriture):
    cle, temoin = _envoi(session), _envoi(session)
    ECRITURES[ecriture](session, cle)
    session.commit()
    releve = relever(session)
    assert cle not in _cles(releve), f"cité par : {ecriture}"
    assert temoin in _cles(releve), "le témoin que rien ne cite a disparu : la lecture confond"


def test_une_table_sans_modele_protege_aussi_et_se_dit(disque_jetable, session):
    cle = _envoi(session)
    session.execute(text("CREATE TABLE essai_sans_modele (adresse_libre text)"))
    session.execute(text("INSERT INTO essai_sans_modele VALUES (:v)").bindparams(v=cle))
    session.commit()
    try:
        releve = relever(session)
    finally:
        session.execute(text("DROP TABLE essai_sans_modele"))
        session.commit()
    assert cle not in _cles(releve)
    assert "essai_sans_modele.adresse_libre" in releve.colonnes_inconnues
    assert "essai_sans_modele.adresse_libre" in en_clair(releve)


def test_une_valeur_illisible_ne_conclut_rien(disque_jetable, session):
    _envoi(session)
    _annonce(session, photos_json="/uploads/abîmé")
    releve = relever(session)
    assert (releve.etat, releve.fichiers) == ("inconnu", [])
    assert "INCONNU" in en_clair(releve)


def test_une_table_non_lue_ou_une_erreur_se_dit_inconnue(
    disque_jetable, session, monkeypatch, caplog
):
    from app.utils import valeurs_de_la_base

    _envoi(session)
    monkeypatch.setattr(
        valeurs_de_la_base.SQLModel.metadata,
        "tables",
        {**SQLModel.metadata.tables, "table_disparue": None},
    )
    with pytest.raises(valeurs_de_la_base.TableNonLue):
        list(valeurs_de_la_base.valeurs(session, lambda _c, t: t == ""))
    monkeypatch.undo()

    def casse(*_a, **_k):
        raise OSError(13, "refusé", f"/app/uploads/{NOM}")

    monkeypatch.setattr(module, "relever", casse)
    with caplog.at_level(logging.INFO):
        releve = module.relever_chaque_nuit()
    assert (releve.etat, releve.fichiers) == ("inconnu", [])
    assert "INCONNU (PermissionError)" in caplog.text and NOM not in caplog.text


def test_le_journal_dit_un_identifiant_un_jour_un_type_une_taille_jamais_un_nom(
    disque_jetable, session, caplog
):
    cle = _envoi(session)
    ligne = session.query(FichierRecu).filter_by(cle=cle).one()
    with caplog.at_level(logging.INFO):
        module.relever_chaque_nuit(session)
    assert "securite fichiers_non_rattaches" in caplog.text
    assert f" {ligne.id}:{ligne.cree_le:%Y-%m-%d}:fichiers/jpg:5" in caplog.text
    assert NOM not in caplog.text and module.prefixe(cle) not in caplog.text


def test_le_delai_est_celui_que_la_copropriete_a_accepte():
    assert AGE_JOURS == 30, "changer ce délai demande un nouvel accord de l'administrateur"


def test_la_liste_du_journal_est_bornee(monkeypatch, disque_jetable, session):
    monkeypatch.setattr(module, "LISTE_MAX", 1)
    _envoi(session), _envoi(session)
    releve = relever(session)
    assert f"et {len(releve.fichiers) - 1} autre(s)" in en_clair(releve)


def test_le_module_n_efface_rien():
    """Le relevé à blanc : aucun appel qui retire un fichier ou une ligne."""
    arbre = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    appels = {
        getattr(n.func, "attr", getattr(n.func, "id", ""))
        for n in ast.walk(arbre)
        if isinstance(n, ast.Call)
    }
    assert "journaliser_securite" in appels
    assert not appels & {"supprimer", "unlink", "remove", "delete", "commit", "execute"}


def test_la_tache_passe_hors_de_la_bascule():
    from apscheduler.schedulers.background import BackgroundScheduler

    planificateur = BackgroundScheduler(timezone="Europe/Paris")
    module.enregistrer(planificateur)
    champs = {
        c.name: str(c) for c in planificateur.get_job("fichiers_non_rattaches").trigger.fields
    }
    minutes = int(champs["hour"]) * 60 + int(champs["minute"])
    assert not 90 <= minutes <= 270, "la bascule copie les fichiers de 01:30 à 04:30"


# ── 🔒 Une colonne qui a l'air de citer un fichier se déclare ────────────────

#: Un nom de colonne qui évoque un fichier.
_EVOQUE = re.compile(r"url|fich|photo|image|avatar|logo|pdf|piece|chemin|media|capture|_cle$|^cle$")

#: Celles qui en ont l'air et n'en citent pas — avec la raison. Le relevé les relit quand même.
NE_CITENT_PAS = {
    "annonce_hall.pdf_nom": "le nom proposé au téléchargement ; la clé est `pdf_cle`",
    "archive_affaires.cle": "une archive que l'application écrit, pas un fichier envoyé",
    "config_site.cle": "le nom d'un réglage ; ce qu'il cite est dans `config_site.valeur`",
    "diagnostic_rapport.fichier_nom": "le nom affiché ; la clé est `fichier_cle`",
    "document.fichier_nom": "le nom affiché ; la clé est `fichier_cle`",
    "fichier_recu.cle": "la note de l'envoi, celle que le relevé juge",
    "fil_courriel.cle": "l'objet normalisé d'un fil de courriels",
    "historique_sauvegarde.fichier_chemin": "une archive de sauvegarde",
    "historique_sauvegarde.fichier_nom": "une archive de sauvegarde",
    "remontee_bug.pieces_decrites": "la description des images d'un dossier, pas leur adresse",
    "texte_reglement.nom_fichier": "le nom du document d'où vient le texte",
}


def _texte(colonne) -> bool:
    from app.utils.valeurs_de_la_base import SANS_TEXTE

    return not isinstance(colonne.type, SANS_TEXTE)


def _evocatrices() -> set[str]:
    return {
        f"{t.name}.{c.name}"
        for t in SQLModel.metadata.tables.values()
        for c in t.c
        if _texte(c) and _EVOQUE.search(c.name) and not colonne_connue(t.name, c.name)
    }


def test_une_colonne_qui_a_l_air_de_citer_un_fichier_est_declaree():
    assert _evocatrices() == set(NE_CITENT_PAS), (
        "Une colonne neuve qui cite un fichier se range dans `photos.COLONNES_DE_FICHIERS`, "
        "`COLONNES_D_UNE_ADRESSE` ou `COLONNES_D_UNE_CLE` ; sinon, dans `NE_CITENT_PAS`."
    )


def test_aucune_colonne_binaire_n_echappe_a_la_relecture():
    """La relecture saute les colonnes binaires : une neuve doit dire qu'elle n'en cite pas."""
    binaires = {
        f"{t.name}.{c.name}"
        for t in SQLModel.metadata.tables.values()
        for c in t.c
        if isinstance(c.type, LargeBinary)
    }
    #  Le message entier, tel que reçu : ses pièces sont DEDANS, aucune n'est encore écrite.
    assert binaires == {"courriel_a_classer.brut"}
