"""La politique dit tout ce que le téléphone lit d'une alerte, et ce qu'une montre en reprend (#4072).

Les textes acceptés se servent tels quels, et chaque champ que rend `GET /appareils/avertissement`
est dit ou déclaré. La migration 0421 les pose dans le texte SERVI, sous ses deux formes — le
gabarit, et celle de l'éditeur d'Admin › Pages légales ; cette partie se retire après la MEP.
"""

from __future__ import annotations

import re

import pytest

from app.routers.appareils_schemas import AvertissementLu
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_notifications import DETAIL_ALERTE
from tests.aides_migrations import (
    base_au_texte,
    charger_migration,
    forme_de_l_editeur,
    jouer_pas,
    texte_en_base,
)

CLE = "politique_confidentialite"

#: Les textes acceptés par Philippe le 25/12/2026 (ticket #4072) : les changer est sa décision.
#: Entre les deux premiers, la phrase de #4073 (`test_politique_appareils_relies.py`).
ACCEPTES = (
    "Pour afficher le détail de l'alerte dans la notification — le titre, les étiquettes (par "
    "exemple l'urgence, le lieu ou la catégorie) et le début du texte —, l'application le lit "
    "elle-même sur ce site, sans passer par Apple, Google ni CoproFirst, au moyen d'un accès "
    "propre à votre téléphone qui n'ouvre que la dernière alerte.",
    "Selon les réglages d'aperçu de votre téléphone, ce détail peut apparaître sur l'écran "
    "verrouillé.",
    "Une montre reliée au téléphone peut reprendre l'alerte telle que le téléphone l'affiche, "
    "avec son détail s'il y est.",
)

#: Ce que le téléphone lit, dit par la politique ; le reste est déclaré, avec sa raison.
DITS = {
    "titre": "le titre",
    "etiquettes": "les étiquettes",
    "extrait": "le début du texte",
    "urgente": "l'urgence",
}
TUS = {
    "notification_id": "le numéro de l'alerte, pour ne pas la montrer deux fois",
    "lien": "l'adresse de la page que l'alerte ouvre, sur ce site",
}


def test_les_passages_sont_ceux_acceptes_et_remplacent_les_anciens():
    lu = re.sub(r"<[^>]+>", "", DEFAULT_LEGAL[CLE]).replace("\xa0", " ")
    for accepte in ACCEPTES:
        assert lu.count(accepte) == 1
    for avant, _ in DETAIL_ALERTE:
        assert avant not in DEFAULT_LEGAL[CLE]


def test_chaque_champ_lu_par_le_telephone_est_dit():
    assert set(AvertissementLu.model_fields) == set(DITS) | set(TUS), (
        "relire la politique : le téléphone lit autre chose d'une alerte"
    )
    for mots in DITS.values():
        assert mots in ACCEPTES[0]


# ── La migration — se retire après la MEP ────────────────────────────────────


@pytest.mark.parametrize("forme", [str, forme_de_l_editeur], ids=["gabarit", "editeur"])
def test_les_passages_se_posent_une_fois_et_se_defont(forme):
    m = charger_migration("0421")
    avant = apres = forme(DEFAULT_LEGAL[CLE])
    for ancien, servi in DETAIL_ALERTE:
        assert avant.count(forme(servi)) == 1
        avant = avant.replace(forme(servi), forme(ancien))
    moteur = base_au_texte(CLE, avant)
    for _ in range(2):  # rejouée, elle n'écrit rien de plus
        jouer_pas(moteur, m.upgrade)
        assert texte_en_base(moteur, CLE) == apres
    jouer_pas(moteur, m.downgrade)
    assert texte_en_base(moteur, CLE) == avant


def test_un_texte_reecrit_ne_change_pas():
    moteur = base_au_texte(CLE, "<p>Texte de la copropriété.</p>")
    jouer_pas(moteur, charger_migration("0421").upgrade)
    assert texte_en_base(moteur, CLE) == "<p>Texte de la copropriété.</p>"
