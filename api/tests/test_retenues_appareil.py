"""Ce qu'une portée d'appareil RETIENT d'une route qu'elle ouvre (#3390) — la table et son câblage.

La retenue est une ligne de `auth/jetons_appareil.PORTEES` (`Portee.retenues`), et une seule
fonction l'applique, `deps_appareil.projeter_pour_l_appareil`. Ce balayage tient les deux :

- la table : la retenue de la TV est celle qu'a demandée #3390, la montre n'en a pas, et
  aucune retenue ne vise une route que sa portée n'ouvre pas ;
- le câblage : la route que vise chaque retenue, telle que l'application la MONTE, atteint
  la porte unique — une retenue déclarée qu'aucun routeur n'applique ne retiendrait rien,
  sans un mot.

Ce que la TV REÇOIT, sur une base : `test_television_sondage.py`.
"""

from __future__ import annotations

import inspect
import pathlib

from app.auth.jetons_appareil import PORTEES, _route_de
from app.auth.retenues import (
    CLE_QUESTION_DU_LECTEUR,
    Retenue,
    projeter,
    question_d_un_autre,
)
from app.main import app
from tests.aides_sources import APP, atteint, operations_montees

PORTE = "projeter_pour_l_appareil"


def test_la_retenue_de_la_tv_est_declaree_dans_la_table():
    assert PORTEES["tv"].retenues == {
        ("GET", "/sondages/{sondage_id}"): Retenue(
            nuls=frozenset({"mon_vote"}),
            absents=frozenset({"commentaires", "options[].reponses_libres"}),
        ),
        ("GET", "/idees"): Retenue(absents=frozenset({"[].mon_vote", "[].reponses"})),
        ("GET", "/annonces"): Retenue(absents=frozenset({"[].reponses"})),
        ("GET", "/flux"): Retenue(
            nuls=frozenset({"sante.prochains[].description", "items[].meta.evol_contenu"}),
            elements={"items": question_d_un_autre},
        ),
    }
    assert PORTEES["montre"].retenues == {}
    for nom, portee in PORTEES.items():
        assert set(portee.retenues) <= set(portee.routes), (
            f"{nom} : une retenue sur une route que la portée n'ouvre pas"
        )


def test_chaque_route_retenue_passe_par_la_porte_unique():
    montees = list(operations_montees(app))
    vues = 0
    for nom, portee in PORTEES.items():
        for methode, gabarit in portee.retenues:
            (route,) = [r for m, c, r in montees if (m, c) == (methode, gabarit)]
            #  Le FICHIER de la route, paquet compris (`routers/flux/__init__.py`) : un nom de
            #  module traduit en chemin manquait un paquet, et `atteint` n'y lisait rien.
            source = pathlib.Path(inspect.getsourcefile(route.endpoint)).resolve()
            rel = source.relative_to(APP.resolve()).as_posix()
            assert atteint(rel, route.endpoint.__name__, {PORTE}), (
                f"{nom} : {methode} {gabarit} ({rel}) n'appelle pas `{PORTE}` — "
                "sa retenue ne retiendrait rien"
            )
            vues += 1
    assert vues >= 1, "aucune retenue lue : le contrôle ne mesure plus rien"


def test_une_reponse_en_liste_se_projette_element_par_element():
    retenue = Retenue(nuls=frozenset({"[].a"}), absents=frozenset({"[].b", "[].c[].d"}))
    corps = [{"a": 1, "b": 2, "c": [{"d": 3, "e": 4}]}, {"a": 5}]
    assert projeter(retenue, corps) == [{"a": None, "c": [{"e": 4}]}, {"a": None}]
    #  Un objet n'est pas une liste : `[]` en tête ne le touche pas.
    assert projeter(retenue, {"a": 1, "b": 2}) == {"a": 1, "b": 2}


def test_la_question_d_une_autre_personne_part_entiere():
    siennes = {"type": "question_reglement", "meta": {CLE_QUESTION_DU_LECTEUR: True}}
    autres = {"type": "question_reglement", "meta": {CLE_QUESTION_DU_LECTEUR: False}}
    muette = {"type": "question_reglement", "meta": {}}
    dossier = {"type": "ticket", "meta": {}}
    corps = {"items": [siennes, autres, muette, dossier]}
    retenue = Retenue(elements={"items": question_d_un_autre})
    assert projeter(retenue, corps) == {"items": [siennes, dossier]}
    #  Une réponse sans cette liste passe telle quelle.
    assert projeter(retenue, {"autre": 1}) == {"autre": 1}


def test_une_retenue_se_lit_sur_le_chemin_demande():
    """La retenue se trouve comme la route : par le chemin DEMANDÉ, gabarit résolu."""
    retenues = PORTEES["tv"].retenues
    assert _route_de(retenues, "GET", "/sondages/12") == ("GET", "/sondages/{sondage_id}")
    assert _route_de(retenues, "GET", "/sondages") is None
    assert _route_de(retenues, "POST", "/sondages/12") is None
