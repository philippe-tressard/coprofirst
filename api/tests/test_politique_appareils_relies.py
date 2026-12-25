"""La politique dit l'accès d'une montre et d'une télévision, tel que le code le donne (#4073).

Ses durées, ce que chaque appareil lit et ce qui s'en garde se confrontent au code. La
migration 0417 pose la puce dans le texte SERVI, sous ses deux formes — le gabarit, et celle de
l'éditeur d'Admin › Pages légales, que la production sert ; cette partie, et celle de la 0416,
se retirent après la MEP.
"""

from __future__ import annotations

import re
from datetime import datetime

import pytest
import sqlalchemy as sa

from app.auth.jetons_appareil import PORTEES
from app.models.ecrans import Television
from app.models.jetons import JetonAvertissement, JetonMontre
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_appareils import APPAREILS_RELIES
from tests.aides_base import moteur_de_test
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"
LU = re.sub(r"<[^>]+>", "", APPAREILS_RELIES).replace("\xa0", " ")

#: Le texte soumis à Philippe (ticket #4073) : le changer est sa décision.
SOUMIS = (
    "Montre et télévision reliées à votre compte : si vous en reliez une, ce site lui donne un "
    "accès qui lui est propre, pour lire et non pour écrire à votre place. La montre lit vos "
    "notifications ; la télévision lit vos notifications, le Fil et la Communauté, que toute "
    "personne devant l'écran peut voir. Le site garde le type de la montre ou le nom que vous "
    "donnez à la télévision, une empreinte de cet accès et les dates de sa création et de sa "
    "fin ; pour la télévision, il garde aussi la date de sa dernière lecture, affichée dans "
    "votre profil. L'accès d'une montre cesse au bout de 30 jours si votre téléphone ne le "
    "renouvelle pas, celui d'une télévision après 30 jours sans lecture. Il est effacé quand "
    "vous retirez l'appareil et à la suppression de votre compte ; il cesse aussi de servir si "
    "vous changez de mot de passe."
)

#: Ce que chaque appareil lit, dit par la puce ; le reste est déclaré, avec sa raison.
LECTURES_DITES = {
    "montre": {"/notifications": "La montre lit vos notifications"},
    "tv": {
        "/notifications": "la télévision lit vos notifications",
        "/flux": "le Fil",
        "/sondages": "la Communauté",
        "/sondages/{sondage_id}": "la Communauté",
        "/idees": "la Communauté",
        "/annonces": "la Communauté",
    },
}
TUES = {
    "/langue": "le choix d'interface, rien d'autre du compte",
    "/telemetry/collect": "la mesure d'audience, que sa propre puce décrit",
    "/auth/verifier-acces": "les fichiers de ce qui est déjà lu",
    "/uploads/{cle:path}": "les fichiers de ce qui est déjà lu",
}


def test_la_puce_est_celle_soumise_et_se_sert_une_fois():
    assert LU == SOUMIS
    assert DEFAULT_LEGAL[CLE].count(APPAREILS_RELIES) == 1


def test_les_durees_annoncees_sont_celles_du_code():
    montre, tv = PORTEES["montre"], PORTEES["tv"]
    assert f"L'accès d'une montre cesse au bout de {montre.duree.days} jours" in LU
    assert not montre.glissante, "« si votre téléphone ne le renouvelle pas » serait faux"
    assert f"celui d'une télévision après {tv.duree.days} jours sans lecture" in LU
    assert tv.glissante, "« sans lecture » serait faux"


@pytest.mark.parametrize("portee", LECTURES_DITES)
def test_chaque_lecture_ouverte_est_dite(portee):
    ouvertes = {chemin for _, chemin in PORTEES[portee].routes}
    dites = LECTURES_DITES[portee]
    assert ouvertes - set(TUES) == set(dites), "relire la puce : un appareil lit autre chose"
    for phrase in dites.values():
        assert phrase in LU


def test_ce_qui_se_garde_est_ce_que_dit_la_puce():
    """Une colonne de plus se dit, ou ne se garde pas."""
    commun = {"id", "utilisateur_id", "empreinte", "cree_le", "expire_le"}
    assert set(JetonMontre.model_fields) == commun | {"plateforme", "empreinte_compte"}
    assert set(Television.model_fields) == commun | {"nom", "vu_le"}
    assert "vu_le" not in JetonAvertissement.model_fields


# ── Les migrations — se retirent après la MEP ────────────────────────────────


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_la_puce_se_pose_une_fois_et_se_defait(forme):
    m = charger_migration("0417")
    apres = forme(DEFAULT_LEGAL[CLE])
    avant = apres.replace(forme(APPAREILS_RELIES), "")
    assert avant != apres
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, m.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, m.downgrade)
    assert texte_en_base(moteur, CLE) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = base_au_texte(CLE, "<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, charger_migration("0417").upgrade)
    assert texte_en_base(moteur, CLE) == "<p>Texte de la copropriété.</p>"


def test_les_dernieres_lectures_gardees_s_effacent_sauf_celle_de_la_tv():
    tables = [
        sa.Table(nom, sa.MetaData(), sa.Column("id", sa.Integer), sa.Column("vu_le", sa.DateTime))
        for nom in ("jeton_montre", "jeton_avertissement", "television")
    ]
    moteur = moteur_de_test(schema=False)
    lu_le = datetime(2026, 12, 25, 18, 0)
    with moteur.begin() as c:
        for t in tables:
            t.create(c)
            c.execute(t.insert(), [{"id": 1, "vu_le": lu_le}, {"id": 2, "vu_le": None}])
    jouer_pas(moteur, charger_migration("0416").upgrade)
    with moteur.connect() as c:
        lus = {
            t.name: list(c.execute(sa.select(t.c.vu_le).order_by(t.c.id)).scalars()) for t in tables
        }
    assert lus == {
        "jeton_montre": [None, None],
        "jeton_avertissement": [None, None],
        "television": [lu_le, None],
    }
