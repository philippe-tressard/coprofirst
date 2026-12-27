"""Une valeur gardée en mémoire et relue en base passe par `utils/cache_relu` (#3897).

Trois modules écrivaient le même montage — une durée de vie, puis une seconde session
ouverte pour relire —, et aucun des trois ne savait ce qui a figé le site le 22/12/2026 :
ne jamais relire dans le fil de la boucle, ne pas recommencer à chaque appel après un
échec. La quatrième copie reviendrait sans ces règles.

Le relevé, sur l'AST de `app/` : un module qui demande un état de copropriété
(`contexte.etat`) ET ouvre lui-même une session (`contexte.nouvelle_session`,
`contexte.moteur`) garde vraisemblablement une valeur qu'il relit. Il passe par
`cache_relu`, ou se déclare ici avec sa raison.

Ce qu'il ne voit pas : une valeur gardée ailleurs que dans `contexte.etat` — mais
`test_etat_module_par_copropriete.py` refuse tout autre état de module.
"""

from __future__ import annotations

import ast

from tests.aides_sources import modules_app

ETAT = frozenset({"etat"})
SESSION = frozenset({"nouvelle_session", "moteur"})

#: Les modules qui gardent un état et ouvrent une session sans passer par la porte.
DECLARES = {
    "utils/maintenance.py": "un verrou, pas une valeur : il réserve la purge à un passage à "
    "la fois et ne garde rien de la base (#4107)",
    "utils/cache_relu.py": "la porte elle-même",
    "utils/nettoyage_images.py": (
        "l'état du dernier passage (#4159) : rien n'y est relu en base — la session sert "
        "la tâche de fond qui réécrit les images, hors de la boucle"
    ),
    "installation_commune/bases_pretes.py": (
        "« cette base est-elle prête ? » se garde et se relit par son propre moteur, à "
        "l'entrée de la requête, dans un fil, avant toute connexion tenue (`base_prete`) ; "
        "la session de `bilan` sert la sonde de santé et ne garde rien"
    ),
}


def demandes_au_contexte(source: str) -> set[str]:
    """Les fonctions de `contexte` qu'un module appelle : `contexte.etat(…)` → `etat`."""
    return {
        noeud.func.attr
        for noeud in ast.walk(ast.parse(source))
        if isinstance(noeud, ast.Call)
        and isinstance(noeud.func, ast.Attribute)
        and isinstance(noeud.func.value, ast.Name)
        and noeud.func.value.id == "contexte"
    }


def garde_et_relit(source: str) -> bool:
    demandes = demandes_au_contexte(source)
    return bool(demandes & ETAT) and bool(demandes & SESSION)


def releve() -> set[str]:
    return {m.rel for m in modules_app() if garde_et_relit(m.source)}


def test_aucun_module_ne_garde_et_relit_hors_de_la_porte():
    trouves = releve()
    de_trop = sorted(trouves - set(DECLARES))
    assert not de_trop, (
        f"{de_trop} : garde un état de copropriété et ouvre une session — une valeur "
        "relue en base passe par `utils/cache_relu.valeur` (jamais relue dans le fil de "
        "la boucle, un seul fil à la fois, un échec retenu), ou se déclare dans DECLARES"
    )
    perimees = sorted(set(DECLARES) - trouves)
    assert not perimees, f"{perimees} : déclaré, mais ne garde plus rien — retirer l'entrée"


def test_le_releve_sait_refuser():
    fautif = (
        "from app import contexte\n"
        "def lus():\n"
        "    cache = contexte.etat('lus')\n"
        "    with contexte.nouvelle_session() as session:\n"
        "        cache['lus'] = session.exec(...).all()\n"
        "    return cache['lus']\n"
    )
    assert garde_et_relit(fautif)
    assert garde_et_relit(
        fautif.replace("contexte.nouvelle_session()", "Session(contexte.moteur())")
    )
    assert not garde_et_relit("from app import contexte\ndef f():\n    return contexte.etat('a')\n")
    assert not garde_et_relit(
        "from app import contexte\ndef f():\n    return contexte.nouvelle_session()\n"
    )
    assert not garde_et_relit(
        "from app.utils import cache_relu\n"
        "def f():\n    return cache_relu.valeur('a', 1, lire, repli=0, illisible=print)\n"
    )


def test_les_trois_caches_d_origine_passent_par_la_porte():
    """Le cas zéro : l'arbre, les bâtiments d'un compte, les statuts hérités."""
    par_module = {m.rel: m.source for m in modules_app()}
    for module in ("utils/perimetres/arbre.py", "utils/mes_batiments.py", "utils/statuts_lus.py"):
        source = par_module[module]
        assert "cache_relu.valeur(" in source, module
        assert not demandes_au_contexte(source) & (ETAT | SESSION), module
