"""L'autotest de `rendement_controles.py` — décisions pures, sur un workflow piégé."""

from __future__ import annotations

from collections import Counter
from datetime import date

import rendement_controles as r

WORKFLOW = """\
jobs:
  test-scripts:
    steps:
      - name: Bits d'exécution
        run: bash bits.sh
  build-frontend:
    steps:
      - uses: actions/checkout@x
      - name: Installer les dépendances
        run: npm ci
      # un commentaire
      - name: ESLint
        working-directory: front
        run: npm run lint:eslint
      - name: La famille
        working-directory: front
        run: |
          python3 ../scripts/ci/lancer_en_parallele.py <<'COMMANDES'
          # ▸ Ancienne étape A
          # pourquoi : `npm run lint:cite` ne compte pas
          npm run lint:a

          # ▸ Ancienne étape B
          npm run lint:b
          npm run lint:b2
          COMMANDES
      - name: Alerte d'échec
        if: failure()
        run: echo
  e2e-frontend:
    steps:
      - name: Playwright
        run: npm run e2e
"""


def _faits(**plus) -> dict:
    vide = {"rouges": Counter(), "durees": {}}
    vide |= {k: set() for k in ("douteux", "tranches", "jeunes", "sensibles")}
    return vide | plus


def autotest(attentes) -> int:
    echecs, attendre = attentes()
    cs = r.lire_controles(WORKFLOW)
    par = {c["cle"]: c for c in cs}
    attendre("inventaire : étapes et commandes, ni préparation ni navigateur", list(par),
             ["Bits d'exécution", "ESLint", "npm run lint:a", "npm run lint:b", "npm run lint:b2"])
    attendre("le titre suit sa commande", par["npm run lint:b2"]["titre"], "Ancienne étape B")
    attendre("annotation lue", r.commande_nommee("échec (code 1) : npm run lint:a"), "npm run lint:a")
    attendre("autre annotation", r.commande_nommee("Process completed with exit code 1."), None)

    rouges, douteux, inconnus = r.compter(
        cs, [("Ancienne étape A", []), ("La famille", ["npm run lint:b"]), ("ESLint", []), ("Disparue", [])]
    )
    attendre("l'historique d'avant le regroupement est attribué", rouges["npm run lint:a"], 1)
    attendre("la commande nommée seule est rouge",
             (rouges["npm run lint:b"], rouges["npm run lint:b2"]), (1, 0))
    attendre("rien de douteux quand la commande est nommée", douteux, set())
    attendre("une étape disparue se dit", dict(inconnus), {"Disparue": 1})
    _, douteux, _ = r.compter(cs, [("La famille", [])])
    attendre("famille rouge sans nom : tous douteux", len(douteux), 3)
    _, douteux, _ = r.compter(cs, [("La famille", ["npm run lint:b"] * r.ANNOTATIONS_MAX)])
    attendre("annotations saturées : tous douteux", len(douteux), 3)

    def rejeu(jour: str, etape: str) -> str:
        return "\t".join([f"{jour} 10:00:00", "r", "sha", "c", "build-frontend", etape, "1", "FAIL", "9"])

    rouge = "2026-12-20 10:00:01\tnpm run lint:a"
    attendre("poste : le détail nomme la commande, la famille n'est pas douteuse",
             r.lire_journaux(cs, rejeu("2026-12-20", "La famille"), rouge, "2026-12-01"),
             [("", ["npm run lint:a"])])
    attendre("poste : sans détail ce jour-là, la famille reste douteuse",
             r.lire_journaux(cs, rejeu("2026-12-21", "La famille"), rouge, "2026-12-01")[1:],
             [("La famille", [])])
    attendre("poste : avant la fenêtre, rien",
             r.lire_journaux(cs, rejeu("2026-11-01", "ESLint"), "", "2026-12-01"), [])

    a = par["npm run lint:a"]
    attendre("silencieux", r.juger(a, _faits()), "silencieux")
    attendre("rouge", r.juger(a, _faits(rouges=Counter({a["cle"]: 1}))), "rouge")
    attendre("trop jeune : non mesuré", r.juger(a, _faits(jeunes={a["cle"]})), "non_mesure")
    attendre("douteux : non mesuré", r.juger(a, _faits(douteux={a["cle"]})), "non_mesure")
    attendre("sensible : protégé", r.juger(a, _faits(sensibles={a["cle"]})), "protege")
    attendre("tranché", r.juger(a, _faits(tranches={a["cle"]})), "tranche")
    attendre("hors du front : protégé", r.juger(par["Bits d'exécution"], _faits()), "protege")
    attendre("un autotest suit son contrôle : protégé",
             r.juger(a | {"cle": "node x.mjs --selftest"}, _faits()), "protege")

    p = r.proposer(cs, _faits(durees={"npm run lint:b2": 2.0, "ESLint": 12.0},
                              rouges=Counter({"npm run lint:a": 3})))
    attendre("à relire : le plus coûteux d'abord", [c["cle"] for c in p["relire"]],
             ["npm run lint:b2", "npm run lint:b"])
    attendre("à accélérer", [c["cle"] for c in p["accelerer"]], ["ESLint"])
    attendre("à jouer plus tôt", [c["cle"] for c in p["plus_tot"]], ["npm run lint:a"])

    jour, ok = date(2026, 12, 28), {"verdict": "garder", "motif": "m"}
    attendre("décision valable", r.decisions_valides({"x": ok | {"le": "2026-12-01"}}, {"x"}, jour),
             ({"x"}, []))
    attendre("décision expirée : reposée, sans faute",
             r.decisions_valides({"x": ok | {"le": "2025-12-01"}}, {"x"}, jour), (set(), []))
    for nom, d, cles in (("contrôle disparu", ok | {"le": "2026-12-01"}, set()),
                         ("sans motif", {"verdict": "garder", "motif": " ", "le": "2026-12-01"}, {"x"}),
                         ("date à venir", ok | {"le": "2027-01-01"}, {"x"}),
                         ("autre verdict", ok | {"verdict": "retirer", "le": "2026-12-01"}, {"x"})):
        attendre(f"décision refusée : {nom}", len(r.decisions_valides({"x": d}, cles, jour)[1]), 1)

    #  Le dépôt lui-même : l'inventaire se lit, et chaque décision vise un contrôle vivant.
    reels = r.lire_controles((r.RACINE / r.CI).read_text(encoding="utf-8"))
    attendre("cas zéro : ci.yml se lit", len(reels) >= r.PLANCHER_CONTROLES, True)
    attendre("chaque famille protégée existe",
             r.FAMILLES_PROTEGEES <= {c["etape"] for c in reels}, True)
    decisions = r.json.loads(r.DECISIONS.read_text(encoding="utf-8"))
    attendre("les décisions du dépôt sont valables",
             r.decisions_valides(decisions, {c["cle"] for c in reels}, date.today())[1], [])
    sensibles = r.controles_sensibles(reels)
    attendre("lint:html (bac à sable, XSS) est protégé", "npm run lint:html" in sensibles, True)

    if echecs:
        print("FAIL rendement_controles :", *echecs, sep="\n  ")
        return 1
    print("OK rendement_controles — inventaire, attribution, protection, décisions")
    return 0
