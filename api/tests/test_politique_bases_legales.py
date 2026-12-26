"""Un intérêt légitime se NOMME (RGPD art. 13-1-d), et l'inscription dit la base de la politique.

La politique fondait les échanges sur l'exécution d'un contrat, l'écran d'inscription toute la
gestion sur l'article 6-1-b quand la politique disait 6-1-f (#3303).
La partie « migration » se retire après la MEP.
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_assistant import (
    NOM_JAMAIS_TRANSMIS,
    PAR_LEUR_ROLE_SAUF_COURRIEL,
    PV_AUTOMATIQUE,
    QUATRE_AUTOMATIQUES,
    QUESTION_TELLE_QUELLE,
    TEXTE_TEL_QUEL_ET_NOM,
    TROIS_AUTOMATIQUES,
)
from app.seed.contenus_legaux_bases import (
    BASES_LEGALES,
    TELEMETRIE_USAGE,
    TELEMETRIE_USAGE_ANCIEN,
)
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.utils.llm_usages import USAGES
from app.utils.question_reglement import transcription
from app.utils.question_reglement.format import construire_message
from app.utils.reponse_courriel import contenu_de_la_suite
from tests.aides_compose import RACINE
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

CLE = "politique_confidentialite"
INSCRIPTION = RACINE / "front/src/lib/components/InformationRgpd.svelte"
PROFIL = RACINE / "front/src/lib/components/DroitsRgpd.svelte"


@pytest.mark.parametrize(
    ("texte", "suite"),
    [
        (DEFAULT_LEGAL[CLE], r"intérêt légitime \(art\.\s6-1-f\)(?! à )"),
        (DEFAULT_LEGAL_EN[CLE], r"legitimate interest \(Article\s6\(1\)\(f\)\)(?! in )"),
    ],
    ids=["fr", "en"],
)
def test_chaque_interet_legitime_dit_lequel(texte, suite):
    assert "6-1-f" in texte or "6(1)(f)" in texte
    assert re.findall(suite, texte) == []


def test_aucun_traitement_ne_se_fonde_sur_un_contrat():
    """Le responsable n'a de contrat avec aucun résident : ni la politique, ni l'inscription."""
    ecran = INSCRIPTION.read_text("utf-8")
    for texte in (DEFAULT_LEGAL[CLE], DEFAULT_LEGAL_EN[CLE], ecran):
        assert not re.search(r"6[-.]1[-.]b|6\(1\)\(b\)", texte)
    assert re.search(r"6-1-f", ecran)


def test_le_droit_d_opposition_se_dit_la_ou_les_droits_se_lisent():
    profil = PROFIL.read_text("utf-8").split('lang="fr"')[2].split("</p>")[0]
    assert "opposition" in profil and "limitation" in profil


def test_les_envois_automatiques_sont_comptes_juste():
    """Le nombre annoncé est celui des usages que l'assistant reçoit sans geste."""
    d_office = [u.code for u in USAGES.values() if re.search(r"utomatique|d'office", u.description)]
    assert len(d_office) == 4, f"{d_office} : la politique en annonce quatre, la compléter"
    fr, en = DEFAULT_LEGAL[CLE], DEFAULT_LEGAL_EN[CLE]
    assert QUATRE_AUTOMATIQUES in fr and "Four transmissions are automatic" in en
    for rang_fr, rang_en in (("La première", "The first:"), ("La quatrième", "The\\s+fourth:")):
        assert re.search(rang_fr, fr) and re.search(rang_en, en)


def test_la_question_part_telle_quelle_et_la_politique_le_dit():
    message = construire_message("Le règlement.", "Le balcon de Mme Exemple est-il commun ?")
    assert "Mme Exemple" in message  # rien ne masque un nom : ne pas écrire « jamais »
    assert QUESTION_TELLE_QUELLE in DEFAULT_LEGAL[CLE]
    assert NOM_JAMAIS_TRANSMIS not in DEFAULT_LEGAL[CLE]


def test_un_courriel_recu_garde_le_nom_de_son_auteur_et_la_politique_le_dit():
    """« Désignées par leur rôle » ne vaut pas pour la ligne « Mail reçu de … » du texte."""
    suite = contenu_de_la_suite(
        "Mme Exemple <m@exemple.test>", "", datetime(2026, 1, 5, 9, 0), "Bonjour.", "M. Essai"
    )
    assert "Mme Exemple" in suite and "transféré par M. Essai" in suite
    fr, en = DEFAULT_LEGAL[CLE], DEFAULT_LEGAL_EN[CLE]
    assert PAR_LEUR_ROLE_SAUF_COURRIEL in fr and TEXTE_TEL_QUEL_ET_NOM in fr
    assert "at the top of an e-mail received, the name of its author and, if it was" in en
    assert "an e-mail received keeps the name of its author there and, if it was" in en
    assert "garde votre nom en tête" in " ".join(INSCRIPTION.read_text("utf-8").split())


def test_un_pv_se_transcrit_d_office_dans_le_delai_annonce():
    jours = transcription.AGE_MAX_AUTO.days
    assert f"depuis moins de {jours}\xa0jours" in PV_AUTOMATIQUE
    assert f"less than {jours} days ago" in DEFAULT_LEGAL_EN[CLE]


# ── La migration — se retire après la MEP ────────────────────────────────────

M = charger_migration("0425")
#: La ligne propre à 5hostachy.fr n'est pas au gabarit.
DU_GABARIT = [p for p in (*M.PASSAGES, *M.QUATRIEME) if p[1] != TELEMETRIE_USAGE]


def _avant(forme) -> str:
    texte = DEFAULT_LEGAL[CLE]
    for ancien, neuf in DU_GABARIT:
        assert texte.count(neuf) == 1, neuf
        texte = texte.replace(neuf, ancien)
    return forme(texte)


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_les_passages_se_remplacent_une_fois_et_se_defont(forme):
    moteur = base_au_texte(CLE, _avant(forme))
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, M.upgrade)
        assert texte_en_base(moteur, CLE) == forme(DEFAULT_LEGAL[CLE])
    jouer_pas(moteur, M.downgrade)
    assert texte_en_base(moteur, CLE) == _avant(forme)


def test_une_ligne_reecrite_reste_et_les_autres_changent():
    (gestion, _), *autres = BASES_LEGALES
    moteur = base_au_texte(CLE, _avant(str).replace(gestion, "<li>Notre rédaction.</li>"))
    jouer_pas(moteur, M.upgrade)
    texte = texte_en_base(moteur, CLE)
    assert "<li>Notre rédaction.</li>" in texte
    assert all(neuf in texte and ancien not in texte for ancien, neuf in autres)


def test_la_quatrieme_transmission_ne_s_ajoute_pas_sans_son_compte():
    moteur = base_au_texte(CLE, _avant(str).replace(TROIS_AUTOMATIQUES, "Nos envois sont listés"))
    jouer_pas(moteur, M.upgrade)
    assert PV_AUTOMATIQUE not in texte_en_base(moteur, CLE)


def test_la_telemetrie_de_5hostachy_nomme_son_interet():
    servi = forme_de_l_editeur(f"<ul>{TELEMETRIE_USAGE_ANCIEN}</ul>\xa0")
    moteur = base_au_texte(CLE, servi)
    jouer_pas(moteur, M.upgrade)
    assert texte_en_base(moteur, CLE) == forme_de_l_editeur(f"<ul>{TELEMETRIE_USAGE}</ul>\xa0")
    jouer_pas(moteur, M.downgrade)
    assert texte_en_base(moteur, CLE) == servi
