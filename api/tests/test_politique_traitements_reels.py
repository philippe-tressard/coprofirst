"""La politique de confidentialité nomme chaque usage de l'assistant (#3801, 21/12/2026).

Relevé en rédigeant le registre des traitements (#3563) : deux usages de l'assistant
transmettaient des dossiers sans que la politique les nomme. Les autres
capacités se tiennent par `EXIGENCES` (`test_politique_confidentialite_couvre_le_code`).
"""

from __future__ import annotations

import re

from tests.aides_exigences_politique import MENTIONS_PAR_USAGE, USAGES_SANS_MENTION


def _texte() -> str:
    from app.seed.contenus_legaux import DEFAULT_LEGAL

    sans_balises = re.sub(r"<[^>]+>", " ", DEFAULT_LEGAL["politique_confidentialite"])
    return re.sub(r"\s+", " ", sans_balises.replace("\xa0", " ")).lower()


def test_chaque_usage_de_l_assistant_est_nomme_dans_la_politique():
    """Un usage neuf de `USAGES` fait échouer la CI tant que la politique ne le nomme pas,
    ou qu'il n'est pas déclaré sans donnée de personne ; une exception qui ne sert plus
    aussi."""
    from app.utils.llm_usages import USAGES

    assert USAGES, "aucun usage lu dans `llm_usages.USAGES` : INCONNU"
    sans_entree = sorted(set(USAGES) - set(MENTIONS_PAR_USAGE) - set(USAGES_SANS_MENTION))
    assert not sans_entree, (
        f"usages de l'assistant sans mention attendue dans la politique : {sans_entree} — "
        "ajouter la phrase au gabarit (et au texte servi, par une migration), puis "
        "l'entrée à `MENTIONS_PAR_USAGE`"
    )
    perimees = sorted((set(MENTIONS_PAR_USAGE) | set(USAGES_SANS_MENTION)) - set(USAGES))
    assert not perimees, f"entrées pour des usages disparus : {perimees}"
    texte = _texte()
    absentes = {c: m for c, m in MENTIONS_PAR_USAGE.items() if m.lower() not in texte}
    assert not absentes, f"usages transmis sans être nommés par la politique : {absentes}"
