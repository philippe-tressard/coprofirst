"""La politique ne promet l'effacement des fichiers jamais rattachés que là où il tourne (#4233)."""

from __future__ import annotations

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.seed.contenus_legaux_fichiers import AVANT_FICHIER_NON_RATTACHE, FICHIER_NON_RATTACHE
from app.utils import effacement_non_rattaches, installation
from app.utils.fichiers_non_rattaches import Releve
from tests.aides_politique import texte_lu

CLE = "politique_confidentialite"

#: Le texte accepté par Philippe le 30/12/2026 (ticket #4233) : le changer est sa décision.
ACCEPTE = (
    "Fichier envoyé et jamais rattaché à une publication, une demande ou un document : "
    "supprimé après 30 jours."
)


def test_la_phrase_est_celle_acceptee():
    assert texte_lu(FICHIER_NON_RATTACHE) == ACCEPTE


def test_la_puce_qui_la_precede_est_la_derniere_des_durees():
    assert DEFAULT_LEGAL[CLE].count(AVANT_FICHIER_NON_RATTACHE + "</ul><h2>6. ") == 1


def test_le_gabarit_se_tait_tant_que_l_effacement_ne_tourne_que_sur_la_reference(monkeypatch):
    """Le gabarit sert à toutes les installations. Le jour où l'effacement s'y étend, la phrase
    y entre dans le même lot, en français et en anglais (texte anglais accepté : #4233)."""
    monkeypatch.setattr(installation, "est_reference", lambda: False)
    arret = effacement_non_rattaches._empechement(Releve())
    assert arret == "hors de la résidence de référence"
    assert "jamais rattaché" not in texte_lu(DEFAULT_LEGAL[CLE])
    assert "never attached" not in texte_lu(DEFAULT_LEGAL_EN[CLE])
