"""Le contexte d'un envoi vers le groupe de la résidence, posé pour un test (#3462).

Le canal allumé, l'adresse du site, l'arbre des périmètres, et un membre du conseil
syndical : `test_groupe_affaire_reservee` et `test_groupe_sondage_reserve` portaient
la même fixture. Chacun garde son propre `config_diffusion`, lu là où SA route le lit.
"""

from __future__ import annotations

from sqlmodel import Session

from app.database import engine
from app.models.core import RoleUtilisateur
from app.utils.perimetres import arbre
from tests.aides_adresse import poser_adresse_du_site
from tests.aides_base import compte


def contexte_du_conseil(monkeypatch, batiments):
    """Rend `(session, membre du CS, bâtiments)` le temps du test (générateur de fixture)."""
    poser_adresse_du_site(monkeypatch, "https://5hostachy.fr")
    arbre()
    with Session(engine) as s:
        cs = compte(
            s,
            prefixe="cs",
            prenom="C",
            nom="S",
            roles_json=RoleUtilisateur.conseil_syndical.value,
        )
        yield s, cs, batiments
