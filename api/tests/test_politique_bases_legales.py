"""Un intérêt légitime se NOMME (RGPD art. 13-1-d), et l'inscription dit la base de la politique.

La politique fondait les échanges sur l'exécution d'un contrat, l'écran d'inscription toute la
gestion sur l'article 6-1-b quand la politique disait 6-1-f (#3303).
"""

from __future__ import annotations

import re

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_assistant import (
    NOM_JAMAIS_TRANSMIS,
    PV_AUTOMATIQUE,
    QUATRE_AUTOMATIQUES,
    QUESTION_TELLE_QUELLE,
    RESUME_EXACT,
    SYNTHESE_EXACTE,
)
from app.seed.contenus_legaux_bases import AUTEUR_TRANSFERE, SON_NOM_PEUT_RESTER
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.utils.llm_usages import USAGES
from app.utils.question_reglement import transcription
from app.utils.question_reglement.format import construire_message
from tests.aides_compose import RACINE

CLE = "politique_confidentialite"
INSCRIPTION = RACINE / "front/src/lib/components/InformationRgpd.svelte"
PROFIL = RACINE / "front/src/lib/components/TexteDroitsRgpd.svelte"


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
    profil = PROFIL.read_text("utf-8").split('<p class="texte-droits">')[1].split("</p>")[0]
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


def test_la_politique_dit_ce_que_par_leur_role_ne_couvre_pas():
    """Le comportement, relié à ces phrases : `test_entete_courriel_assistant`."""
    fr, en = DEFAULT_LEGAL[CLE], DEFAULT_LEGAL_EN[CLE]
    for servi, exact in (*RESUME_EXACT, *SYNTHESE_EXACTE):
        assert fr.count(exact) == 1 and servi not in fr.replace(exact, ""), servi
    assert SON_NOM_PEUT_RESTER in fr and AUTEUR_TRANSFERE in fr
    assert "the case may keep the name of their first author" in en
    #  La même réserve pour le résumé (et la fusion), puis pour la synthèse.
    assert en.count("texts are sent as they are, names included if they contain any") == 2
    assert en.count("even one that is confidential or reserved for the co-owners' council") == 2
    assert "A name or an e-mail address may therefore remain" in en
    assert "votre nom peut y rester" in " ".join(INSCRIPTION.read_text("utf-8").split())


def test_un_pv_se_transcrit_d_office_dans_le_delai_annonce():
    jours = transcription.AGE_MAX_AUTO.days
    assert f"depuis moins de {jours}\xa0jours" in PV_AUTOMATIQUE
    assert f"less than {jours} days ago" in DEFAULT_LEGAL_EN[CLE]
