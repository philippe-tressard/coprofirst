"""Les trois puces de #4112 disent ce que le code fait — chaque affirmation, une par une.

Le texte se sert mot pour mot. La migration 0425 le pose dans le texte SERVI, sous ses deux
formes ; cette partie se retire après la MEP.
"""

from __future__ import annotations

import ast
import re
from datetime import timedelta

import pytest
from sqlmodel import SQLModel

from app.auth.empreinte_jeton import empreinte
from app.models.core import WhatsAppLog
from app.models.ia import AppelIA
from app.models.jetons import EmailVerificationToken, PasswordResetToken
from app.seed.contenus_legaux import CONSERVATION_COURRIELS, DEFAULT_LEGAL
from app.seed.contenus_legaux_durees import DUREES_ANNONCEES
from app.utils import llm_journal
from app.utils.mots_de_passe import VALIDITE_LIEN_MOT_DE_PASSE
from app.utils.purges_quotidiennes import FAMILLES_DU_JOUR
from app.utils.verification_adresse import VALIDITE_VERIFICATION_EMAIL
from tests.aides_compose import RACINE
from tests.aides_sources import modules_app
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

CLE = "politique_confidentialite"

#: Le texte soumis à Philippe (#4112) : le changer est sa décision.
SOUMIS = (
    "Liens envoyés par courriel pour choisir un nouveau mot de passe ou confirmer une adresse : "
    "ils servent une seule fois, pendant 1 heure pour le mot de passe et 24 heures pour "
    "l'adresse. Le site n'en garde qu'une empreinte, rattachée à votre compte, et la nouvelle "
    "adresse si vous en changez. Tout est effacé au plus tard le lendemain de leur usage ou de "
    "leur échéance.",
    "Messages diffusés au groupe de la résidence : le site garde le titre, le texte, la date et "
    "le résultat de l'envoi des 6 derniers. Un message programmé y reste 24 heures, même au-delà "
    "des 6, pour ne pas partir deux fois. Les autres sont effacés au plus tard le lendemain.",
    "Suivi technique du site : les appels à l'assistant de rédaction sont dénombrés sans votre "
    "nom, votre compte ni votre texte ; ces chiffres sont gardés 13 mois au plus. Le compte rendu "
    "des tâches automatiques est gardé 12 mois au plus.",
)


def test_les_puces_sont_le_texte_soumis_sous_celle_des_courriels():
    lues = tuple(re.sub(r"<[^>]+>", "", p).replace("\xa0", " ") for p in DUREES_ANNONCEES)
    assert lues == SOUMIS
    passage = CONSERVATION_COURRIELS + "</li>" + "".join(DUREES_ANNONCEES)
    assert DEFAULT_LEGAL[CLE].count(passage) == 1


def test_chaque_duree_annoncee_s_applique_chaque_jour():
    """« Au plus tard le lendemain », « au plus » : tenus par la tâche quotidienne seule."""
    assert {"prt", "verifications", "whatsapp", "ia", "historique"} <= FAMILLES_DU_JOUR


# ── Les liens ────────────────────────────────────────────────────────────────


def _colonnes(modele: type[SQLModel]) -> set[str]:
    return set(modele.__table__.columns.keys())


def test_un_lien_ne_garde_que_son_empreinte_le_compte_et_la_nouvelle_adresse():
    communes = {"id", "user_id", "token", "expires_at", "used"}
    assert _colonnes(PasswordResetToken) == communes
    assert _colonnes(EmailVerificationToken) == communes | {"nouvelle_adresse"}
    assert empreinte("brut") != "brut"


def test_les_deux_echeances_sont_celles_que_les_jetons_recoivent():
    assert VALIDITE_LIEN_MOT_DE_PASSE == timedelta(hours=1)
    assert VALIDITE_VERIFICATION_EMAIL == timedelta(hours=24)
    poses = [
        ast.unparse(k.value)
        for m in modules_app()
        for n in ast.walk(m.arbre)
        if isinstance(n, ast.Call)
        and getattr(n.func, "id", "") in {"PasswordResetToken", "EmailVerificationToken"}
        for k in n.keywords
        if k.arg == "expires_at"
    ]
    assert sorted(poses) == [
        "horloge.maintenant() + VALIDITE_LIEN_MOT_DE_PASSE",
        "horloge.maintenant() + VALIDITE_VERIFICATION_EMAIL",
    ]


# ── Le groupe : la règle elle-même, `test_purges_quotidiennes.py` ─────────────


def test_le_journal_du_groupe_garde_ce_que_la_puce_enumere():
    assert _colonnes(WhatsAppLog) == {
        *("id", "scheduled_id", "label", "message", "statut", "erreur", "envoye_le")
    }


# ── L'assistant ──────────────────────────────────────────────────────────────


def test_le_journal_de_l_assistant_ne_designe_personne():
    """Une colonne neuve se relit contre la phrase : « sans votre nom, votre compte ni votre
    texte ». Les seules chaînes sont l'usage, le fournisseur, le modèle et le statut."""
    assert _colonnes(AppelIA) == {
        *("id", "cree_le", "usage", "fournisseur", "modele", "duree_ms", "statut"),
        *("jetons_entree", "jetons_sortie", "jetons_cache"),
    }
    assert not AppelIA.__table__.foreign_keys


def test_le_journal_de_l_assistant_n_a_qu_un_ecrivain_qui_ne_recoit_ni_compte_ni_texte():
    """L'usage, le fournisseur et le modèle viennent des réglages (`llm._avant_envoi`), le
    statut d'une constante : aucun message d'erreur n'y entre."""
    ecrivains, appels = [], []
    for m in modules_app():
        for n in ast.walk(m.arbre):
            if isinstance(n, ast.Call):
                nom = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
                if nom == "AppelIA":
                    ecrivains.append(m.chemin.name)
                elif nom == "journaliser":
                    appels += [(m.chemin.name, k.arg, ast.unparse(k.value)) for k in n.keywords]
    assert ecrivains == ["llm_journal.py"]
    assert {fichier for fichier, _, _ in appels} == {"llm.py"}
    assert {valeur for _, cle, valeur in appels if cle is None} == {"trace"}
    trace = '{"usage": usage, "fournisseur": cfg.fournisseur.code, "modele": cfg.modele}'
    assert f"trace = {trace}" in (RACINE / "api/app/utils/llm.py").read_text("utf-8")
    assert {llm_journal.STATUT_SUCCES, llm_journal.STATUT_ERREUR, *llm_journal.STATUTS_REFUS} == {
        *("succes", "erreur", "plafond", "quota")
    }


# ── La migration — se retire après la MEP ────────────────────────────────────


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_les_puces_se_posent_une_fois_et_se_defont(forme):
    m = charger_migration("0425")
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(forme("".join(DUREES_ANNONCEES)), "")
    assert avant != apres
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, m.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, m.downgrade)
    assert texte_en_base(moteur, CLE) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = base_au_texte(CLE, "<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, charger_migration("0425").upgrade)
    assert texte_en_base(moteur, CLE) == "<p>Texte de la copropriété.</p>"
