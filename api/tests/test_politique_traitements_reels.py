"""La politique de confidentialité suit les traitements réels (#3801, #3802, 21/12/2026).

Relevé en rédigeant le registre des traitements (#3563) : deux usages de l'assistant
transmettaient des dossiers sans que la politique les nomme, et elle disait des
sauvegardes « selon la configuration » quand le code en fixe la rotation. Les autres
capacités se tiennent par `EXIGENCES` (`test_politique_confidentialite_couvre_le_code`).
"""

from __future__ import annotations

import pathlib
import re

from tests.aides_exigences_politique import MENTIONS_PAR_USAGE, USAGES_SANS_MENTION

_RACINE = pathlib.Path(__file__).resolve().parents[2]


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


def test_la_conservation_annoncee_des_sauvegardes_est_celle_du_code():
    """#3802 : la phrase répète les rotations que le code applique — sauvegardes (réglage
    par défaut), exports complets, copie hors site —, et « selon la configuration » part."""
    from app.routers.admin.export_copropriete import GARDER
    from app.seed import contenus_legaux_sauvegardes as s
    from app.seed.contenus_legaux import DEFAULT_LEGAL

    script = (_RACINE / "scripts/poste/export-hors-site.sh").read_text(encoding="utf-8")
    m = re.search(r'^EXPORT_KEEP="\$\{EXPORT_KEEP:-(\d+)\}"', script, re.MULTILINE)
    assert m, "défaut d'EXPORT_KEEP introuvable dans export-hors-site.sh : INCONNU"
    assert s.COPIES_HORS_SITE_GARDEES == int(m.group(1))
    assert s.EXPORTS_GARDES == GARDER
    assert f"{s.VERSIONS_SAUVEGARDE}\xa0dernières" in s.SAUVEGARDES
    politique = DEFAULT_LEGAL["politique_confidentialite"]
    assert s.SAUVEGARDES in politique
    assert s.SAUVEGARDES_ANCIEN not in politique


def test_la_garde_hors_ligne_annoncee_est_celle_que_le_poste_applique():
    """#3802 : le poste supprime chaque archive au bout de N ans, la politique dit N."""
    from app.seed.contenus_legaux_conservation import (
        CONSERVATION_AFFAIRES,
        CONSERVATION_HORS_LIGNE_ANS,
    )

    script = _RACINE / "scripts/lib/lib-export-hors-site.sh"
    trouve = re.findall(
        r"^CONSERVATION_AFFAIRES_ANS=(\d+)$", script.read_text("utf-8"), re.MULTILINE
    )
    assert trouve == [str(CONSERVATION_HORS_LIGNE_ANS)], trouve
    assert f"{CONSERVATION_HORS_LIGNE_ANS}\xa0ans</strong> après leur mise de côté" in (
        CONSERVATION_AFFAIRES
    )
