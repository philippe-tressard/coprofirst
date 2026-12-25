"""Autotest des décisions de `arbre_deja_vert.py` (`--selftest`), joué par la CI.

Séparé du juge pour que celui-ci tienne sous 500 lignes (#3464). Chaque cas refusé
est une forme fautive réelle ou exigée par la coordination (11/11/2026) : un artefact
forgé ne pèse rien, il ne fait que désigner une exécution, que l'on relit entière.
"""

from __future__ import annotations

from arbre_deja_vert import JOBS_REQUIS, WORKFLOW, base_de_la_pr, bases_du_moment, juger

TESTS = JOBS_REQUIS["e2e-frontend"]["etape_tranche"]
PYTEST = JOBS_REQUIS["test-backend"]["tranches"] + "1"


def lancer() -> int:
    a, b, depot = "a" * 40, "b" * 40, 42
    exe = {
        "path": WORKFLOW,
        "event": "push",
        "head_sha": "c" * 40,
        "repository": {"id": depot},
        "head_repository": {"id": depot},
    }
    pr = {**exe, "event": "pull_request"}
    ok = {"conclusion": "success"}
    jobs = [
        {**ok, "name": "Lint Python (Ruff)"},
        {**ok, "name": "Tests Python (pytest)"},
        {**ok, "name": "Tests de navigateur (Playwright)"},
        {**ok, "name": "Tests de navigateur — Chromium 1/4", "steps": [{**ok, "name": TESTS}]},
        {
            **ok,
            "name": "Tests de navigateur — WebKit, mise en page",
            "steps": [{**ok, "name": TESTS}],
        },
        {**ok, "name": PYTEST, "steps": [{**ok, "name": "Lancer pytest"}]},
    ]

    def refus(job, execution=exe, liste=jobs, arbre_exe=a, base=None, arbre=a):
        return juger(job, execution, liste, arbre_exe, base, arbre, depot)

    sans_pytest = [
        {**x, "steps": [{"name": "Lancer pytest", "conclusion": "skipped"}]}
        if x["name"] == PYTEST
        else x
        for x in jobs
    ]
    tranche_sautee = jobs[:4] + [{**jobs[4], "conclusion": "skipped"}]
    tests_sautes = jobs[:4] + [{**jobs[4], "steps": [{"name": TESTS, "conclusion": "skipped"}]}]
    sans_etape = jobs[:4] + [{**jobs[4], "steps": []}]
    sans_tete = {k: v for k, v in exe.items() if k != "head_repository"}
    prouve = [
        ("push du même arbre, job vert", refus("lint-backend")),
        ("PR à base ancêtre de la tête", refus("lint-backend", pr, base=True)),
        ("Playwright : agrégat et toutes les tranches verts", refus("e2e-frontend")),
        ("pytest réellement joué", refus("test-backend")),
    ]
    # 🔒 Les cas fautifs exigés par la coordination (11/11/2026). Un artefact FORGÉ ne
    # pèse rien : il ne fait que désigner une exécution, que l'on relit entière.
    refuse = [
        ("artefact forgé vers une exécution d'un autre arbre", refus("lint-backend", arbre_exe=b)),
        ("arbre courant modifié : la marque ne sert pas", refus("lint-backend", arbre=b)),
        ("arbre de l'exécution illisible", refus("lint-backend", arbre_exe=None)),
        (
            "autre fichier de workflow",
            refus("lint-backend", {**exe, "path": ".github/workflows/autre.yml"}),
        ),
        ("exécution d'un autre dépôt", refus("lint-backend", {**exe, "repository": {"id": 99}})),
        ("tête venue d'une fourche", refus("lint-backend", {**exe, "head_repository": {"id": 99}})),
        ("champ du dépôt de tête absent", refus("lint-backend", sans_tete)),
        ("événement non retenu (schedule)", refus("lint-backend", {**exe, "event": "schedule"})),
        (
            "PR à base non ancêtre : la fusion jugée avait un autre arbre",
            refus("lint-backend", pr, base=False),
        ),
        ("PR, ancestralité inconnue", refus("lint-backend", pr, base=None)),
        ("job rouge", refus("lint-backend", liste=[{**jobs[0], "conclusion": "failure"}])),
        (
            "job SAUTÉ : aucune chaîne de sauts",
            refus("lint-backend", liste=[{**jobs[0], "conclusion": "skipped"}]),
        ),
        ("job absent de l'exécution", refus("build-frontend")),
        ("job en double", refus("lint-backend", liste=jobs + [jobs[0]])),
        ("pytest non joué par une tranche", refus("test-backend", liste=sans_pytest)),
        ("aucune tranche (exécution vers main)", refus("test-backend", liste=jobs[:5])),
        ("une tranche sautée", refus("e2e-frontend", liste=tranche_sautee)),
        ("agrégat vert sans tranche", refus("e2e-frontend", liste=jobs[:3])),
        #  #3454 : une tranche dont les tests ont été SAUTÉS conclut `success` — la suite
        #  avancée sur une PR vers `dev`. Elle ne prouve rien.
        ("tranche verte, tests sautés", refus("e2e-frontend", liste=tests_sautes)),
        ("tranche verte, étape des tests absente", refus("e2e-frontend", liste=sans_etape)),
        ("job inconnu du juge (CodeQL)", refus("codeql")),
        ("arbre courant illisible", refus("lint-backend", arbre="", arbre_exe="")),
    ]
    journal = [
        {"timestamp": "2026-11-11T09:00:00Z", "after": "1" * 40},
        {"timestamp": "2026-11-11T09:27:08Z", "after": "2" * 40},
        {"timestamp": "2026-11-11T09:47:01Z", "after": "0" * 40},
        {"timestamp": "2026-11-11T09:47:06Z", "after": "3" * 40},
    ]
    bases = [
        (
            "la pointe d'alors, pas l'actuelle",
            bases_du_moment(journal, "2026-11-11T09:32:20Z"),
            ["2" * 40],
        ),
        (
            "une pointe posée dans la marge compte aussi",
            bases_du_moment(journal, "2026-11-11T09:28:00Z"),
            ["1" * 40, "2" * 40],
        ),
        (
            "branche supprimée dans la marge : inconnu",
            bases_du_moment(journal, "2026-11-11T09:47:03Z"),
            None,
        ),
        (
            "un mouvement APRÈS la création ne change plus la fusion",
            bases_du_moment(journal, "2026-11-11T09:26:00Z"),
            ["1" * 40],
        ),
        ("journal trop court : inconnu", bases_du_moment(journal, "2026-11-11T08:00:00Z"), None),
        ("instant illisible : inconnu", bases_du_moment(journal, ""), None),
        (
            "horodatage illisible : inconnu",
            bases_du_moment(
                journal + [{"timestamp": "x", "after": "4" * 40}], "2026-11-11T09:32:20Z"
            ),
            None,
        ),
    ]
    #  #3464 — au push sur `main`, la PR est fermée et `pull_requests` est vide : la
    #  branche de base se lit dans les PR du commit de tête (`/commits/{sha}/pulls`).
    tete = exe["head_sha"]
    vers_dev = {"head": {"sha": tete}, "base": {"ref": "dev"}}
    vers_main = {"head": {"sha": tete}, "base": {"ref": "main"}}
    bases += [
        (
            "PR encore ouverte : sa base",
            base_de_la_pr({**pr, "pull_requests": [vers_main]}, []),
            "main",
        ),
        ("push sur main : la PR fusionnée du commit", base_de_la_pr(pr, [vers_main]), "main"),
        (
            "deux PR de la tête vers deux bases : inconnu",
            base_de_la_pr(pr, [vers_main, vers_dev]),
            None,
        ),
        (
            "une PR d'une autre tête ne compte pas",
            base_de_la_pr(pr, [{**vers_main, "head": {"sha": a}}]),
            None,
        ),
        ("aucune PR : inconnu", base_de_la_pr(pr, []), None),
    ]
    #  Dire « non mesuré » quand ce n'est pas mesuré : ce n'est pas « pas un ancêtre ».
    inconnue, fausse = refus("lint-backend", pr, base=None), refus("lint-backend", pr, base=False)
    bases += [
        ("ancestralité inconnue : dite NON MESURÉE", "NON MESURÉE" in (inconnue or ""), True),
        ("ancestralité fausse : dite pas un ancêtre", "pas un ancêtre" in (fausse or ""), True),
    ]
    echecs = [f"ÉCHEC base — {n} : {o!r}" for n, o, x in bases if o != x]
    echecs += [f"ÉCHEC prouvé attendu — {n} : {m}" for n, m in prouve if m is not None]
    echecs += [f"ÉCHEC refus attendu — {n}" for n, m in refuse if m is None]
    for e in echecs:
        print(e)
    total = len(bases) + len(prouve) + len(refuse)
    print(f"selftest arbre_deja_vert : {total - len(echecs)}/{total} OK")
    return 1 if echecs else 0
