"""La politique dit tout ce que le téléphone lit d'une alerte, et ce qu'une montre en reprend (#4072).

Les textes acceptés se servent tels quels, et chaque champ que rend `GET /appareils/avertissement`
est dit ou déclaré.
"""

from __future__ import annotations

import re

from app.routers.appareils_schemas import AvertissementLu
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_notifications import DETAIL_ALERTE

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
