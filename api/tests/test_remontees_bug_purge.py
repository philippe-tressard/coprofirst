"""La durée annoncée d'un signalement est celle que la purge applique (#3731).

La purge n'est pas dans l'API : c'est le workflow du dépôt PRIVÉ des signalements, dont
la source vit ici (`infra/signalements/purge-signalements.yml`) — supprimer un ticket
exige un droit que la clé des nœuds n'a pas. Trois écritures d'une même durée, que ce
test tient ensemble : la constante (`remontees_bug.contrat.CONSERVATION_JOURS`), le
`JOURS` du workflow, et la phrase de la politique (FR et EN), composée de la constante.
Une durée qu'aucune purge n'applique serait fictive (`standards/14` §1).
"""

from __future__ import annotations

import pathlib
import re

from app.seed import contenus_legaux as gabarit
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.seed.contenus_legaux_signalements import (
    SIGNALEMENTS_EDITEUR,
    SIGNALEMENTS_EDITEUR_ANCIEN,
)
from app.utils.dates_fr import duree_conservation
from app.utils.remontees_bug.contrat import CONSERVATION_JOURS

WORKFLOW = (
    pathlib.Path(__file__).resolve().parents[2]
    / "infra"
    / "signalements"
    / "purge-signalements.yml"
)


def _jours_du_workflow() -> int:
    trouves = re.findall(r'^\s*JOURS:\s*"(\d+)"\s*$', WORKFLOW.read_text(encoding="utf-8"), re.M)
    assert len(trouves) == 1, f"JOURS du workflow : {trouves} — INCONNU"
    return int(trouves[0])


def test_le_workflow_purge_a_la_duree_de_la_constante():
    assert _jours_du_workflow() == CONSERVATION_JOURS


def test_la_politique_annonce_la_duree_de_la_purge():
    fr = f"supprimé du dépôt {duree_conservation(CONSERVATION_JOURS, chr(0xA0))} après"
    assert fr in SIGNALEMENTS_EDITEUR
    assert SIGNALEMENTS_EDITEUR in gabarit.DEFAULT_LEGAL["politique_confidentialite"]
    en = f"deleted from the repository {duree_conservation(CONSERVATION_JOURS, chr(0xA0), 'en')}"
    assert en in DEFAULT_LEGAL_EN["politique_confidentialite"]


def test_la_redaction_d_avant_est_bien_remplacee():
    """Le `replace` qui compose la puce neuve ne doit pas rendre l'ancienne en silence."""
    assert SIGNALEMENTS_EDITEUR != SIGNALEMENTS_EDITEUR_ANCIEN
    assert "jusqu'à ce qu'il l'efface" in SIGNALEMENTS_EDITEUR_ANCIEN
    assert "jusqu'à ce qu'il l'efface" not in SIGNALEMENTS_EDITEUR


def test_le_workflow_ne_supprime_que_les_signalements_et_ne_journalise_aucun_titre():
    texte = WORKFLOW.read_text(encoding="utf-8")
    assert "ETIQUETTE: signalement-utilisateur" in texte
    assert '--label "$ETIQUETTE"' in texte
    #  Un titre est le texte d'un utilisateur : le journal ne porte que des numéros.
    assert "title" not in texte.split("jobs:", 1)[1]
    #  Rien d'autre qu'une action épinglée par son commit.
    for action in re.findall(r"uses:\s*(\S+)", texte):
        assert re.search(r"@[0-9a-f]{40}$", action), action
