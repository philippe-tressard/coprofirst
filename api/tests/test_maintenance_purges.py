"""Les purges hebdomadaires s'exécutent DANS l'API, derrière la clé (#1232).

`maintenance.sh` purge chaque dimanche par `POST /admin/maintenance/purges`, qui
passe par `utils.maintenance.purger` — la même fonction que la maintenance
lancée depuis l'administration.

Ce que ces tests verrouillent :
1. sans clé, ou avec une mauvaise, la route refuse — et ne purge rien ;
2. avec la clé, elle purge VRAIMENT (un jeton expiré part, un valide reste)
   et rend les comptes que le script écrit dans son rapport ;
3. une étape en échec se nomme avec la classe de l'erreur, et rien de son texte (#4348).

`test_acces_base_scripts.py` tient l'autre moitié : plus aucun script
n'importe `app.database`.
"""

from __future__ import annotations

import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, select

from app import contexte
from app.config import get_settings
from app.main import app
from app.models.core import HistoriqueMaintenance, RoleUtilisateur
from app.models.jetons import EmailVerificationToken, RefreshToken
from app.utils import maintenance
from tests.aides_base import compte, moteur_de_test

CLE = "cle-de-test-des-purges-de-trente-deux-caracteres"
ROUTE = "/admin/maintenance/purges"


@pytest.fixture(name="moteur")
def moteur_fixture(monkeypatch):
    moteur = moteur_de_test()
    #  `purger` demande le moteur au contexte de copropriété (#1744), qui le lit
    #  dans `app.database` : c'est lui qu'on remplace, pas une dépendance
    #  FastAPI — la fonction sert aussi hors requête.
    monkeypatch.setattr("app.database.engine", moteur)
    monkeypatch.setattr(get_settings(), "maintenance_key", CLE)
    return moteur


def _jetons(moteur) -> list[str]:
    with Session(moteur) as s:
        user = compte(
            s, prefixe="m", nom="M", prenom="M", roles_json=RoleUtilisateur.résident.value
        )
        maintenant = datetime.now(timezone.utc)
        s.add(
            RefreshToken(user_id=user.id, token="expire", expires_at=maintenant - timedelta(days=1))
        )
        s.add(
            RefreshToken(user_id=user.id, token="valide", expires_at=maintenant + timedelta(days=1))
        )
        s.commit()
    return ["expire", "valide"]


def _restants(moteur) -> set[str]:
    with Session(moteur) as s:
        return {t.token for t in s.exec(select(RefreshToken)).all()}


@pytest.mark.parametrize("entetes", [{}, {"x-maintenance-key": "mauvaise"}])
def test_sans_la_cle_rien_n_est_purge(moteur, entetes):
    _jetons(moteur)
    reponse = TestClient(app).post(ROUTE, headers=entetes)
    assert reponse.status_code == 403
    assert _restants(moteur) == {"expire", "valide"}


def test_avec_la_cle_les_purges_ont_lieu_et_rendent_leurs_comptes(moteur):
    _jetons(moteur)
    reponse = TestClient(app).post(ROUTE, headers={"x-maintenance-key": CLE})
    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    assert corps["erreurs"] == []
    assert corps["comptes"]["tokens"] == 1
    #  Les clés que `maintenance.sh` lit pour son rapport : les renommer côté
    #  API sans le script ferait des zéros silencieux dans l'historique.
    assert set(corps["comptes"]) == {
        "tokens",
        "tentatives",
        "defis",
        "codes_app",
        "prt",
        "verifications",
        "notifications",
        "historique",
        "detentions",
        "demandes_acces",
        "emails",
        "ia",
        "whatsapp",
        "releves",
        "a_classer",
        "appareils",
        "relances",
        "versements",
        "delegations",
        "imports",
        "presents",
        "comptes_rendus",
    }
    assert _restants(moteur) == {"valide"}


def test_les_jetons_de_verification_perimes_ou_utilises_sont_purges(moteur):
    """La seule famille de jetons qu'aucune purge ne touchait (#1382)."""
    _jetons(moteur)
    maintenant = datetime.now(timezone.utc)
    with Session(moteur) as s:
        for jeton, expire, utilise in (
            ("perime", maintenant - timedelta(days=1), False),
            ("utilise", maintenant + timedelta(days=1), True),
            ("en-attente", maintenant + timedelta(days=1), False),
        ):
            s.add(EmailVerificationToken(user_id=1, token=jeton, expires_at=expire, used=utilise))
        s.commit()
    corps = TestClient(app).post(ROUTE, headers={"x-maintenance-key": CLE}).json()
    assert corps["comptes"]["verifications"] == 2
    with Session(moteur) as s:
        restants = {t.token for t in s.exec(select(EmailVerificationToken)).all()}
    #  Un lien de vérification encore valide, dans une boîte de réception,
    #  doit continuer de marcher.
    assert restants == {"en-attente"}


def test_la_maintenance_garde_une_notification_lue_la_duree_annoncee(moteur):
    """🔴 #3800 : la maintenance du dimanche retirait les notifications lues à 90 jours,
    quand la politique en annonce 365 (décision du 08/11/2026, `purge_notifications`). Une
    seule règle : la maintenance passe par la purge de la tâche nocturne."""
    from app.models.core import Notification
    from app.utils.purge_notifications import CONSERVATION_JOURS

    maintenant = datetime.now(timezone.utc).replace(tzinfo=None)
    with Session(moteur) as s:
        dest = compte(
            s, prefixe="n", nom="N", prenom="N", roles_json=RoleUtilisateur.résident.value
        )
        for titre, age in (("recente", 120), ("echue", CONSERVATION_JOURS + 30)):
            s.add(
                Notification(
                    destinataire_id=dest.id,
                    type="system",
                    titre=titre,
                    lue=True,
                    cree_le=maintenant - timedelta(days=age),
                )
            )
        s.commit()
    corps = TestClient(app).post(ROUTE, headers={"x-maintenance-key": CLE}).json()
    assert corps["erreurs"] == []
    assert corps["comptes"]["notifications"] == 1
    with Session(moteur) as s:
        assert {n.titre for n in s.exec(select(Notification)).all()} == {"recente"}


# ── Une étape en échec se nomme ; son détail reste au journal (#4348) ────────

#: Une valeur reconnaissable : la forme d'une donnée de copropriétaire.
TEMOIN = "temoin-4348@exemple.test"


def _en_echec(monkeypatch, cle: str) -> None:
    """L'étape de `cle` lève une erreur dont le texte porte le témoin."""

    def casse(_maintenant):
        raise ValueError(f"contact {TEMOIN} illisible")

    monkeypatch.setattr(
        maintenance,
        "FAMILLES",
        tuple(f._replace(regle=casse) if cle in f.cles else f for f in maintenance.FAMILLES),
    )


def _lu_par_le_script(corps: str) -> str:
    """Ce que `maintenance.sh` écrit dans son rapport : `purges_lire <réponse> erreurs`."""
    lib = Path(__file__).resolve().parents[2] / "scripts" / "lib" / "lib-rapport.sh"
    commande = 'source "$1" && purges_lire "$2" erreurs'
    rendu = subprocess.run(
        ["bash", "-c", commande, "_", str(lib), corps], capture_output=True, text=True, check=True
    )
    return rendu.stdout


def test_une_etape_en_echec_se_nomme_sans_rendre_le_texte_de_l_erreur(moteur, monkeypatch, caplog):
    _jetons(moteur)
    _en_echec(monkeypatch, "emails")
    with caplog.at_level("INFO"):
        reponse = TestClient(app).post(ROUTE, headers={"x-maintenance-key": CLE})
    corps = reponse.json()
    attendu = "purge historique emails : ValueError (détail au journal de l'API)"
    assert corps["erreurs"] == [attendu]
    assert corps["comptes"]["tokens"] == 1, "une étape en échec n'arrête pas les autres"
    rapport = _lu_par_le_script(reponse.text)
    assert rapport.strip() == attendu
    #  Le journal dit OÙ l'erreur est née ; aucun des trois ne dit la valeur.
    assert "purge historique emails" in caplog.text and "in casse" in caplog.text
    for lu in (reponse.text, rapport, caplog.text):
        assert TEMOIN not in lu


def test_une_erreur_sql_garde_sa_requete_au_journal_seulement(moteur, monkeypatch, caplog):
    def casse(_maintenant):
        with contexte.nouvelle_session() as s:
            s.execute(text("select cast(:v as integer) as essai_4348"), {"v": TEMOIN})

    monkeypatch.setattr(
        maintenance,
        "FAMILLES",
        tuple(f._replace(regle=casse) if "emails" in f.cles else f for f in maintenance.FAMILLES),
    )
    with caplog.at_level("INFO"):
        reponse = TestClient(app).post(ROUTE, headers={"x-maintenance-key": CLE})
    (erreur,) = reponse.json()["erreurs"]
    assert erreur.startswith("purge historique emails : ") and "essai_4348" not in erreur
    assert "essai_4348" in caplog.text
    assert TEMOIN not in reponse.text + caplog.text


def test_un_role_de_base_illisible_ne_rend_pas_le_texte_de_l_erreur(moteur, monkeypatch, caplog):
    def casse():
        raise OSError(TEMOIN)

    monkeypatch.setattr(maintenance.contexte, "nouvelle_session", casse)
    with caplog.at_level("INFO"):
        _comptes, erreurs = maintenance.purger()
    assert erreurs == [
        "rôle de la base illisible, rien n'a été purgé : OSError (détail au journal de l'API)"
    ]
    assert TEMOIN not in caplog.text and "in casse" in caplog.text


@pytest.mark.parametrize("etape", ["emails", "compactage"])
def test_l_historique_de_l_administration_ne_garde_pas_le_texte_de_l_erreur(
    moteur, monkeypatch, etape
):
    #  La base du poste, partagée par les tests, dépasse ce que la colonne sait compter.
    monkeypatch.setattr(maintenance, "taille_base", lambda _connexion: 1)
    if etape == "emails":
        _en_echec(monkeypatch, etape)
    else:

        def casse(_connexion):
            raise ValueError(TEMOIN)

        monkeypatch.setattr(maintenance, "compacter", casse)
    maintenance.run_maintenance()
    with Session(moteur) as s:
        ligne = s.exec(select(HistoriqueMaintenance)).one()
    assert ligne.statut == "erreur" and "ValueError" in ligne.erreur
    assert TEMOIN not in ligne.erreur
