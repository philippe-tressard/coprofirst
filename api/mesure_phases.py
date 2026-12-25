"""Mesure jetable (#4063) : où part le temps de la suite. Jamais fusionné."""
import collections, json, os, time
T = collections.defaultdict(float); N = collections.Counter(); PAR_FICHIER = collections.defaultdict(float)

def _enrober(module, nom):
    f = getattr(module, nom)
    def g(*a, **k):
        t = time.perf_counter()
        try:
            return f(*a, **k)
        finally:
            T[nom] += time.perf_counter() - t; N[nom] += 1
    setattr(module, nom, g)

def pytest_configure(config):
    if hasattr(config, "workerinput"):
        import app.dialecte as d, tests.aides_base as b, tests.aides_purge as p
        for m, n in ((d, "poser_schema"), (d, "_retirer_schema_en_lots"), (b, "creer_les_tables"), (p, "remettre_a_neuf")):
            _enrober(m, n)
    config._debut_mesure = time.perf_counter()

def pytest_runtest_logreport(report):
    if os.environ.get("PYTEST_XDIST_WORKER"):
        T["phase:" + report.when] += report.duration; N["phase:" + report.when] += 1
        PAR_FICHIER[report.nodeid.split("::")[0]] += report.duration

def pytest_sessionfinish(session):
    w = os.environ.get("PYTEST_XDIST_WORKER")
    if w:
        T["session"] = time.perf_counter() - session.config._debut_mesure
        json.dump({"t": T, "n": N, "f": PAR_FICHIER}, open(f"/tmp/mesure-{w}.json", "w"))
