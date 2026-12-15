"""Une coroutine de l'API attend quelque chose — sinon c'est une fonction (#3427).

## Le défaut

FastAPI exécute une route `def` dans son pool de fils, et une route `async def`
SUR la boucle d'événements. L'API sert d'un seul processus (`api/start.sh`,
uvicorn sans `--workers`) : tant qu'une coroutine travaille sans rien attendre,
aucune autre requête n'est servie — `/auth/verifier-acces` de chaque image et
`/health` compris.

Trois routes de téléversement (`upload_document`, `upload_rapport`,
`upload_releve_photo`) étaient `async def` sans un seul `await` : elles lisaient
jusqu'à 30 Mo, les écrivaient, puis commitaient — et `upload_document` sonnait
la cloche de chaque compte actif — sur la boucle. Quatre imports de tableur
attendaient `lire_tableur_recu`… une coroutine qui n'attendait rien : leur
`await` ne cédait jamais la main, et l'analyse du classeur suivait sur la boucle.

## Ce que ce fichier tient

Toute `async def` de `api/app` porte, dans son PROPRE corps (fonctions imbriquées
exclues), au moins un `await`, un `async for` ou un `async with`. Une exception se
déclare dans `EXCEPTIONS` avec sa raison, et le contrôle échoue si elle cesse de
servir.

Une coroutine qui attend (le modèle d'IA, un courriel) ne lit ni n'écrit la base dans
son propre corps : un `session.…` y tournerait SUR la boucle, et figerait le site le
temps de son aller-retour avec PostgreSQL. Vingt et une le faisaient (#3481) ; le motif
qui les en a sorties est `run_in_threadpool(f, …)`, `f` une fonction `def` qui porte la
lecture, la règle et le commit. Elle ne PASSE pas davantage la session à une fonction
synchrone (`config_llm(session, …)`, `ou_404`) : onze le faisaient (#3500). Ces relevés
ne voient que le code : le FAIT — aucune
instruction SQL émise dans le fil de la boucle — se mesure dans
`test_base_hors_boucle.py` et dans les tests qui jouent `aides_boucle`.
"""

from __future__ import annotations

import ast

from tests.aides_sources import modules_app

#: (module relatif à `app/`, nom de la coroutine) → pourquoi elle n'attend rien.
EXCEPTIONS: dict[tuple[str, str], str] = {
    ("main.py", "lifespan"): (
        "le protocole `lifespan` de FastAPI exige un générateur ASYNCHRONE "
        "(`@asynccontextmanager`) ; il ne tourne qu'au démarrage et à l'arrêt, "
        "aucune requête n'attend derrière lui"
    ),
}

#: Coroutines qui appellent `session.…` dans leur propre corps : 21 au relevé du
#: 13/12/2026, aucune depuis #3481. Le contrôle échoue au-dessus.
PLAFOND_BASE_SUR_LA_BOUCLE = 0

#: Coroutines qui PASSENT la session à une fonction synchrone dans leur propre corps
#: (`config_llm(session, …)`, `ou_404(session, …)`) : la fonction lit la base sur la
#: boucle, et `_touche_la_base` ne le voit pas. 11 au relevé du 13/12/2026 (#3500),
#: aucune depuis. Le contrôle échoue au-dessus.
PLAFOND_SESSION_PASSEE = 0

#: (module, coroutine, fonction appelée) → pourquoi la passer n'émet aucune requête.
SESSION_PASSEE_SANS_REQUETE: dict[tuple[str, str, str], str] = {
    ("utils/email/__init__.py", nom, "_session_ou_neuve"): (
        "rend la session reçue, ou en ouvre une sans requête ; le courriel est mesuré "
        "hors de la boucle par `test_base_hors_boucle.py` (#3481)"
    )
    for nom in ("send_email", "send_email_group")
}

_ATTENTES = (ast.Await, ast.AsyncFor, ast.AsyncWith)
_PORTEES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def _attend(fonction: ast.AsyncFunctionDef) -> bool:
    """Le corps PROPRE de la coroutine attend-il ? Une fonction imbriquée ne compte pas."""
    pile = list(ast.iter_child_nodes(fonction))
    while pile:
        noeud = pile.pop()
        if isinstance(noeud, _ATTENTES):
            return True
        if not isinstance(noeud, _PORTEES):
            pile.extend(ast.iter_child_nodes(noeud))
    return False


def _touche_la_base(fonction: ast.AsyncFunctionDef) -> bool:
    """Le corps PROPRE de la coroutine appelle-t-il `session.<geste>(…)` ?

    Portée déclarée : le nom `session`, que tout le code de l'API donne à sa session
    (motif établi) ; une session nommée autrement échapperait au relevé.
    """
    pile = list(ast.iter_child_nodes(fonction))
    while pile:
        noeud = pile.pop()
        if (
            isinstance(noeud, ast.Call)
            and isinstance(noeud.func, ast.Attribute)
            and isinstance(noeud.func.value, ast.Name)
            and noeud.func.value.id == "session"
        ):
            return True
        if not isinstance(noeud, _PORTEES):
            pile.extend(ast.iter_child_nodes(noeud))
    return False


def _coroutines_muettes(arbre: ast.AST) -> list[tuple[str, int]]:
    return [
        (n.name, n.lineno)
        for n in ast.walk(arbre)
        if isinstance(n, ast.AsyncFunctionDef) and not _attend(n)
    ]


def _releve() -> dict[tuple[str, str], int]:
    return {
        (m.rel, nom): ligne
        for m in modules_app("", minimum=100)
        for nom, ligne in _coroutines_muettes(m.arbre)
    }


def test_aucune_coroutine_ne_travaille_sans_attendre():
    fautes = [
        f"app/{rel}:{ligne} — `async def {nom}` n'attend rien"
        for (rel, nom), ligne in sorted(_releve().items())
        if (rel, nom) not in EXCEPTIONS
    ]
    assert not fautes, (
        "Coroutine sans `await` : elle tourne SUR la boucle d'événements, et l'API, "
        "qui sert d'un seul processus, ne répond à personne d'autre pendant ce temps. "
        "L'écrire `def` (FastAPI l'exécute alors dans son pool de fils), ou déclarer "
        "l'exception dans EXCEPTIONS avec sa raison :\n" + "\n".join(fautes)
    )


def test_chaque_exception_sert_encore():
    releve = _releve()
    inutiles = [f"{rel}:{nom}" for rel, nom in EXCEPTIONS if (rel, nom) not in releve]
    assert not inutiles, f"exception(s) qui ne servent plus — les retirer : {inutiles}"


def test_le_releve_sait_refuser():
    """Témoin : le relevé refuse ce qu'il doit refuser — sinon il est vert par construction."""
    source = (
        "async def muette():\n    return 1\n"
        "async def attend():\n    await x()\n"
        "async def boucle():\n    async for _ in y():\n        pass\n"
        "async def contexte():\n    async with z():\n        pass\n"
        "async def imbriquee():\n    async def dedans():\n        await x()\n    return dedans\n"
        "def synchrone():\n    return 1\n"
    )
    assert _coroutines_muettes(ast.parse(source)) == [("muette", 1), ("imbriquee", 11)]


def _base_sur_la_boucle(arbre: ast.AST) -> list[str]:
    return [
        n.name
        for n in ast.walk(arbre)
        if isinstance(n, ast.AsyncFunctionDef) and _touche_la_base(n)
    ]


def test_la_base_sur_la_boucle_ne_fait_que_baisser():
    trouvees = sorted(
        f"app/{m.rel}:{nom}"
        for m in modules_app("", minimum=100)
        for nom in _base_sur_la_boucle(m.arbre)
    )
    assert len(trouvees) <= PLAFOND_BASE_SUR_LA_BOUCLE, (
        "Coroutine de plus qui lit ou écrit la base sur la boucle d'événements : passer "
        "le geste par `run_in_threadpool`, ou écrire la fonction `def`.\n" + "\n".join(trouvees)
    )
    assert len(trouvees) >= PLAFOND_BASE_SUR_LA_BOUCLE, (
        f"{len(trouvees)} coroutines touchent encore la base sur la boucle : baisser "
        f"PLAFOND_BASE_SUR_LA_BOUCLE à {len(trouvees)}."
    )


def test_le_releve_de_la_base_sait_refuser():
    source = (
        "async def ecrit():\n    await x()\n    session.commit()\n"
        "async def deleguee():\n    await run_in_threadpool(lambda: session.commit())\n"
        "async def autre():\n    await y.commit()\n"
    )
    assert _base_sur_la_boucle(ast.parse(source)) == ["ecrit"]


def _passe_la_session(fonction: ast.AsyncFunctionDef) -> list[str]:
    """Les fonctions appelées SANS `await` dans le corps propre de la coroutine, qui
    reçoivent `session` en argument — hors `run_in_threadpool`, qui l'emmène au pool.

    Un appel attendu (`await demander(session, …)`) est une coroutine : elle répond
    d'elle-même, et ce relevé la lit à son tour.
    """
    attendus: set[int] = set()
    appelees: list[str] = []
    pile = list(ast.iter_child_nodes(fonction))
    while pile:
        noeud = pile.pop()
        if isinstance(noeud, ast.Await) and isinstance(noeud.value, ast.Call):
            attendus.add(id(noeud.value))
        if isinstance(noeud, ast.Call) and id(noeud) not in attendus:
            nom = ast.unparse(noeud.func)
            arguments = [*noeud.args, *(k.value for k in noeud.keywords)]
            if not nom.endswith("run_in_threadpool") and any(
                isinstance(a, ast.Name) and a.id == "session" for a in arguments
            ):
                appelees.append(nom)
        if not isinstance(noeud, _PORTEES):
            pile.extend(ast.iter_child_nodes(noeud))
    return appelees


def _sessions_passees() -> dict[tuple[str, str, str], None]:
    return {
        (m.rel, n.name, appelee): None
        for m in modules_app("", minimum=100)
        for n in ast.walk(m.arbre)
        if isinstance(n, ast.AsyncFunctionDef)
        for appelee in _passe_la_session(n)
    }


def test_la_session_ne_passe_pas_a_une_fonction_synchrone_sur_la_boucle():
    coroutines = sorted(
        {
            f"app/{rel}:{nom} → {appelee}(session, …)"
            for rel, nom, appelee in _sessions_passees()
            if (rel, nom, appelee) not in SESSION_PASSEE_SANS_REQUETE
        }
    )
    assert len({c.split(" → ")[0] for c in coroutines}) <= PLAFOND_SESSION_PASSEE, (
        "Une coroutine passe la session à une fonction synchrone : celle-ci lit la base "
        "SUR la boucle. La lecture, la règle et le commit vont dans une fonction `def` "
        "passée à `run_in_threadpool` (api-scaffold §4) :\n" + "\n".join(coroutines)
    )


def test_chaque_session_passee_sans_requete_sert_encore():
    inutiles = [c for c in SESSION_PASSEE_SANS_REQUETE if c not in _sessions_passees()]
    assert not inutiles, f"exception(s) qui ne servent plus — les retirer : {inutiles}"


def test_le_releve_des_sessions_passees_sait_refuser():
    source = (
        "async def lit():\n    cfg = config_llm(session, 'u')\n    await x()\n"
        "async def pool():\n    await run_in_threadpool(config_llm, session, 'u')\n"
        "async def attend():\n    await demander(session, usage='u')\n"
        "async def nomme():\n    await x()\n    ou_404(session=session, m=1)\n"
        "async def imbriquee():\n    def f():\n        lire(session)\n    await g(f)\n"
    )
    arbre = ast.parse(source)
    vus = {n.name: _passe_la_session(n) for n in arbre.body}
    assert vus == {
        "lit": ["config_llm"],
        "pool": [],
        "attend": [],
        "nomme": ["ou_404"],
        "imbriquee": [],
    }
