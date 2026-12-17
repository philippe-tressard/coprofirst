"""L'arbre d'essai des accès — un patrimoine complet, sans aucun code du seed réel.

Partagé par `test_acces_choix.py` (ce qu'un badge a le droit d'ouvrir) et
`test_acces_portillons.py` (les portillons d'office, 17/12/2026) : une aide partagée vit
dans un `tests/aides_*.py`, jamais dans un fichier de tests
(`test_aides_de_tests_source_unique.py`).

`from tests.aides_arbre_acces import fixture_arbre_dessai  # noqa: F401 — la fixture
`arbre_dessai``, nommée autrement que son paramètre (sinon F811).
"""

from __future__ import annotations

import json

import pytest
from sqlmodel import select

from app import contexte
from app.models.copropriete import Batiment, Copropriete
from app.models.core import ConfigSite
from app.models.perimetre import Perimetre
from app.utils.acces_choix import cle_config
from app.utils.perimetres import invalider_cache
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_purge import vider_patrimoine

#: Les portails de l'arbre d'essai — deux nœuds de second niveau, sous deux
#: parents différents : c'est la forme exacte de la demande (« parking » ET
#: « AFUL »), et elle interdit de s'en tirer avec un seul parent.
PORTAILS = ["parc:portail", "tiers:portail"]

#: Ce qu'un vigik ouvre **en plus** de son bâtiment — ajouté le 15/09/2026 sur
#: correction. Un portillon ne dépend d'aucun lot : il s'ouvre pareil pour tout le
#: monde, et c'est ce que « accès fixe » veut dire.
PORTILLONS = ["dehors:portillon"]


@pytest.fixture(name="arbre_dessai")
def fixture_arbre_dessai():
    """Une copropriété complète en base : deux bâtiments, deux portails.

    ⚠️ Les lignes sont **retirées** à la fin, et le cache de l'arbre invalidé des
    deux côtés : `arbre()` est un état de module, et un test qui le laisserait
    chargé ferait passer — ou échouer — le suivant pour une raison qui ne le
    concerne pas.
    """
    invalider_cache()
    with contexte.nouvelle_session() as s:
        copro = Copropriete(nom="Essai", adresse="1 rue de l'Essai")
        s.add(copro)
        s.commit()
        s.refresh(copro)

        batiments = []
        for numero in (1, 2):
            b = Batiment(copropriete_id=copro.id, numero=numero, nb_etages=4)
            s.add(b)
            s.commit()
            s.refresh(b)
            batiments.append(b)

        def noeud(code, libelle, **kw):
            n = Perimetre(code=code, libelle=libelle, **kw)
            s.add(n)
            s.commit()
            s.refresh(n)
            return n

        noeud("copro:tout", "Copropriété entière", portee_globale=True, ordre=0)
        groupe = noeud("copro:bats", "Bâtiments", selectionnable=False, ordre=1)
        for rang, b in enumerate(batiments):
            noeud(
                f"copro:b{b.numero}",
                f"Bâtiment {b.numero}",
                parent_id=groupe.id,
                batiment_id=b.id,
                ordre=10 + rang,
            )
        parc = noeud("parc", "Parking résidence", ordre=20)
        noeud("parc:portail", "Portail d'accès", parent_id=parc.id, ordre=21)
        tiers = noeud("tiers", "AFUL", hors_copropriete=True, ordre=30)
        noeud("tiers:portail", "Portail public", parent_id=tiers.id, ordre=31)
        dehors = noeud("dehors", "Extérieurs", ordre=40)
        noeud("dehors:portillon", "Portillons", parent_id=dehors.id, ordre=41)

        for type_acces, codes in ((TELECOMMANDE, PORTAILS), (VIGIK, PORTILLONS)):
            s.add(
                ConfigSite(
                    cle=cle_config(type_acces),
                    valeur=json.dumps(codes, ensure_ascii=False),
                )
            )
        s.commit()
        invalider_cache()
        yield s, batiments

        for ligne in s.exec(select(ConfigSite)).all():
            s.delete(ligne)
        #  Le patrimoine ENTIER — arbre, bâtiments, copropriété : la fixture ne
        #  retirait que l'arbre, et la copropriété et ses deux bâtiments restaient
        #  dans la base du processus pour le test suivant (#2223). L'arbre part
        #  par vagues, des enfants vers les parents (`vider_perimetres`).
        vider_patrimoine(s)
    invalider_cache()
