"""Aucun libellé servi ne retombe sur le français sans le dire (#3389).

Une fonction « à langue » (`langue: str = LANGUE_PAR_DEFAUT`) rend le français à qui
oublie de lui passer la langue — sans un mot. C'est la CLASSE du défaut de #3389 : l'état
d'une affaire (`libelle_etat`) et son échéance étaient servis en français au lecteur
anglais, la traduction existant au catalogue. Plutôt qu'une correction champ par champ,
ce contrôle refuse tout appel qui laisse la langue à son défaut (`aides_langue_explicite`).

Ce qui reste en français À DESSEIN, ou n'est pas encore traduit, est déclaré ci-dessous :
un PLAFOND par fichier et par fonction, qui ne fait que baisser. Un appel de plus échoue ;
un appel de moins échoue aussi, pour que le plafond baisse avec lui. Passer `langue`
explicitement — `LANGUE_PAR_DEFAUT` compris, pour un texte qui reste français (le compte
rendu du conseil, un courriel du seed) — suffit à sortir de la liste : la décision se lit
alors à l'appel.
"""

from __future__ import annotations

import pathlib

from tests.aides_langue_explicite import (
    appels_a_langue,
    appels_sans_langue,
    lectures_directes_de_tables,
    routes_rendues_sans_langue,
    schemas_rendus_sans_langue,
)
from tests.aides_sources import Module

#: `fichier:fonction` → appels tolérés sans langue. VIDE depuis le 13/12/2026 (#3392) : tous
#: les libellés servis reçoivent la langue de la requête. Ce qui reste en français À DESSEIN
#: le dit à l'appel, `langue=LANGUE_PAR_DEFAUT` : le compte rendu du conseil (#3338), les
#: textes juridiques (le français fait foi, #3303), le seed français des courriels, un contenu
#: ÉCRIT en base (évolution, historique d'une correction, suite, annexe, en-tête d'un courriel
#: relevé, synthèse, sommaire d'une archive), l'affiche de hall, un prompt de l'assistant, le
#: relevé du suivi (traduit au rendu par son PDF et par l'écran, #3495), un message de l'opérateur, et la phrase, la
#: cloche ou le refus composés en français, que `cloche.rediger` et le catalogue traduisent
#: entiers. Rien ne s'y rajoute : un appel neuf sans langue est un défaut.
TOLERES: dict[str, int] = {}


def test_la_detection_voit_les_appels_a_langue():
    """Le cas zéro : un relevé vide passerait les deux contrôles suivants sans rien voir.
    Il compte TOUS les appels résolus, langue passée ou non — un plancher sur les seuls
    oublis tomberait avec la dette (#3392, partie 2)."""
    appels = appels_a_langue()
    assert len(appels) >= 200, (
        f"relevé trop maigre ({len(appels)}) : la détection ne voit plus rien"
    )
    assert sum(passee for *_, passee in appels) >= 150, "aucun appel qui passe `langue` n'est vu"


def _module(rel: str, source: str) -> Module:
    return Module(pathlib.Path(rel), rel, source)


def test_la_detection_suit_une_fonction_reexportee_par_un_paquet():
    """Cas zéro (#3537) : `from app.utils.paquet import dire` — le nom vient du `__init__`
    du paquet, qui le réexporte. L'appel qui oublie la langue est compté comme l'appel direct,
    et sous la forme `paquet.dire(…)` aussi ; celui qui la passe ne l'est pas."""
    modules = [
        _module("utils/paquet/__init__.py", "from app.utils.paquet.libelles import dire\n"),
        _module("utils/paquet/libelles.py", "def dire(x, langue='fr'):\n    return x\n"),
        _module(
            "routers/direct.py",
            "from app.utils.paquet.libelles import dire\n\ndef f():\n    return dire(1)\n",
        ),
        _module(
            "routers/reexport.py",
            "from app.utils.paquet import dire\n\n"
            "def f(langue):\n    return dire(1), dire(2, langue)\n",
        ),
        _module(
            "routers/attribut.py",
            "from app.utils import paquet\n\ndef f():\n    return paquet.dire(1)\n",
        ),
    ]
    assert appels_sans_langue(modules) == {
        "routers/direct.py:dire": 1,
        "routers/reexport.py:dire": 1,
        "routers/attribut.py:dire": 1,
    }


def test_aucun_appel_neuf_ne_laisse_la_langue_au_francais():
    oublis = appels_sans_langue()
    neufs = sorted(
        f"{cle} : {n} appel(s), {TOLERES.get(cle, 0)} toléré(s)"
        for cle, n in oublis.items()
        if n > TOLERES.get(cle, 0)
    )
    assert not neufs, (
        "langue laissée à son défaut — passer `langue` (celle de la requête, "
        "`langue_de_la_requete`, ou de l'envoi, `langue_des_envois`) :\n" + "\n".join(neufs)
    )


def test_le_plafond_baisse_avec_les_corrections():
    oublis = appels_sans_langue()
    perimes = sorted(
        f"{cle} : {TOLERES[cle]} toléré(s), {oublis.get(cle, 0)} trouvé(s)"
        for cle in TOLERES
        if oublis.get(cle, 0) < TOLERES[cle]
    )
    assert not perimes, "plafonds à baisser dans `TOLERES` :\n" + "\n".join(perimes)


def test_un_schema_a_libelles_se_rend_dans_la_langue():
    """Un champ calculé (`statut_libelle`…) lit la langue que la lecture pose
    (`schemas_libelles_langue`) : un schéma rendu sans elle parle français à tous."""
    fautifs = schemas_rendus_sans_langue()
    assert not fautifs, "schéma rendu sans `.dans_la_langue(langue)` :\n" + "\n".join(fautifs)


#: `fichier:route` → pourquoi elle rend encore un schéma à libellés SANS langue (#3534) : elle
#: rend l'objet de la base ou un dictionnaire, que FastAPI convertit au français. Le relevé
#: doit ÉGALER cette table : une route de plus échoue, une route corrigée aussi — sa ligne
#: se retire, et la table ne fait que baisser.
ROUTES_SANS_LANGUE_TOLEREES: dict[str, str] = {}


_TEMOIN = """
@router.get("/brut", response_model=list[LuRead])
def brut(session):
    return session.exec(select(Objet)).all()

def _lire(objet, langue):
    return LuRead.model_validate(objet).dans_la_langue(langue)

@router.get("/lu", response_model=LuRead)
def lu(session, request: Request = None):
    return _lire(session.get(Objet, 1), langue_de_la_requete(request))

@router.get("/autre", response_model=AutreRead)
def autre(session):
    return session.get(Objet, 1)
"""


def test_la_detection_voit_une_route_rendue_sans_langue():
    """Témoin : la route qui rend l'objet de la base est vue ; celle qui passe par une aide
    qui pose la langue ne l'est pas, ni celle d'un schéma sans libellés calculés."""
    temoin = Module(pathlib.Path("routers/temoin.py"), "routers/temoin.py", _TEMOIN)
    trouvees = routes_rendues_sans_langue(modules=[temoin], noms={"LuRead"})
    assert trouvees == {"routers/temoin.py:brut"}


def test_une_route_a_libelles_les_rend_dans_la_langue():
    """Une route dont le `response_model` porte des libellés calculés pose la langue sur ce
    qu'elle rend — sinon FastAPI construit le schéma lui-même, en français pour tous."""
    trouvees = routes_rendues_sans_langue()
    neuves = sorted(trouvees - ROUTES_SANS_LANGUE_TOLEREES.keys())
    corrigees = sorted(ROUTES_SANS_LANGUE_TOLEREES.keys() - trouvees)
    assert not neuves, "route rendue sans `.dans_la_langue(langue)` :\n" + "\n".join(neuves)
    assert not corrigees, "routes corrigées, à retirer de la table :\n" + "\n".join(corrigees)


#: `fichier:TABLE` → lectures directes d'une table de libellés français tolérées dans un
#: routeur, au 13/12/2026 (#3392). Elles ne servent pas un libellé à un lecteur :
#: - les badges du fil sont traduits au service par `badges_fil.servir` (#3325), qui
#:   reconnaît le texte français ;
#: - les états lus par l'historique d'une affaire, la relance du syndic (un destinataire
#:   sans compte : le français), le titre d'une cloche (traduit à la pose par
#:   `cloche.rediger`) et le journal d'une correction sont des textes COMPOSÉS en français.
#:   L'historique d'une affaire est traduit (#3322) ; ces lectures-là restent à #3392.
TABLES_LUES_TOLEREES: dict[str, int] = {
    "routers/flux/commun.py:LIBELLES_BADGE_FIL": 4,
    "routers/flux/communaute.py:LIBELLES_BADGE_ANNONCE": 1,
    "routers/flux/communaute.py:LIBELLES_BADGE_FIL": 2,
    "routers/flux/communaute.py:LIBELLES_BADGE_IDEE": 1,
    "routers/flux/ressources.py:LIBELLES_BADGE_FIL": 1,
    "routers/tickets/evolutions.py:STATUT_LABELS": 1,
    "routers/tickets/mise_a_jour.py:STATUT_LABELS": 5,
    "routers/tickets/notifier_auteur.py:STATUT_LABELS": 1,
}


def test_aucun_routeur_ne_sert_une_table_de_libelles_en_direct():
    """`STATUT_LABELS.get(code)` sert le français sans appeler de fonction « à langue » :
    le libellé passe par la sienne (`libelle_etat(code, langue)`, `messages_api.texte`)."""
    lectures = lectures_directes_de_tables()
    assert sum(lectures.values()) >= 10, "relevé trop maigre : la détection ne voit plus rien"
    neuves = sorted(
        f"{cle} : {n} lecture(s), {TABLES_LUES_TOLEREES.get(cle, 0)} tolérée(s)"
        for cle, n in lectures.items()
        if n > TABLES_LUES_TOLEREES.get(cle, 0)
    )
    assert not neuves, "table de libellés lue en direct dans un routeur :\n" + "\n".join(neuves)


def test_le_plafond_des_tables_baisse_avec_les_corrections():
    lectures = lectures_directes_de_tables()
    perimes = sorted(
        f"{cle} : {TABLES_LUES_TOLEREES[cle]} tolérée(s), {lectures.get(cle, 0)} trouvée(s)"
        for cle in TABLES_LUES_TOLEREES
        if lectures.get(cle, 0) < TABLES_LUES_TOLEREES[cle]
    )
    assert not perimes, "plafonds à baisser dans `TABLES_LUES_TOLEREES` :\n" + "\n".join(perimes)
