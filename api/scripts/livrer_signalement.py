#!/usr/bin/env python3
"""Le LIVREUR des correctifs du robot — palier 3 (spec `remontee-bugs.md` §5, #3735), lancé
par le workflow du dépôt PRIVÉ (source : `infra/signalements/livrer-signalements.yml`).

    python scripts/livrer_signalement.py decider   [--numero N] [--travail DIR] [--ecrire]
    python scripts/livrer_signalement.py autoriser --numero N --tete SHA
    python scripts/livrer_signalement.py interrompre --numero N --passage URL [--ecrire]
    python scripts/livrer_signalement.py etat

- `decider` mesure chaque correctif proposé et joue sa décision (`livraison.decider`) :
  annoncer, attendre, arrêter, constater. Le premier qui peut partir est rendu au workflow
  (`numero`, `pr`, `tete`), avec le titre et le corps du train dans `DIR` ;
- `autoriser` est la garde de `conduire-mep.sh`, rejouée juste avant chaque fusion : un
  « STOP » arrivé entre-temps, ou une PR qui a changé, la retient ;
- `interrompre` dit à l'éditeur qu'une mise en production s'est arrêtée en route ;
- `etat` rend ce que le site annonce servir (`etat_site`), pour le conducteur — ou un code
  non nul et la raison : une annonce périmée ne prouve rien.

Aucun agent n'est appelé ici, et ce que ce script charge ne se livre pas par le robot. Le journal ne
porte que des numéros, des gestes et des phrases du robot.

Environnement : `GH_TOKEN` et `DEPOT` (dépôt privé), `GH_TOKEN_LOGICIEL` (dépôt public),
`EDITEUR` (le compte à prévenir). `etat` ne lit que les deux premières.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corriger_signalement as correcteur  # noqa: E402
import trier_signalement as robot  # noqa: E402

from app.utils import horloge  # noqa: E402
from app.utils.remontees_bug import correctif as cf  # noqa: E402
from app.utils.remontees_bug import etat_site  # noqa: E402
from app.utils.remontees_bug import livraison as lv  # noqa: E402

PAR_PAGE = 100
#: Relectures de l'état de fusion, que GitHub calcule en différé.
ESSAIS_FUSION, PAUSE_FUSION_S = 4, 5


def _instant(texte: str) -> datetime:
    return horloge.utc_naif(datetime.fromisoformat(texte.replace("Z", "+00:00")))


class DepotLu(robot.Depot):
    """Le dépôt privé, avec l'heure et l'association de chaque commentaire."""

    def echanges(self, numero: int) -> list[lv.Commentaire]:
        """TOUS les commentaires : un « STOP » au-delà de la première page compte aussi."""
        lus, page = [], 1
        while True:
            recus = self._get(f"/issues/{numero}/comments", per_page=PAR_PAGE, page=page)
            lus += recus
            if len(recus) < PAR_PAGE:
                break
            page += 1
        return [
            lv.Commentaire(
                auteur=str((c.get("user") or {}).get("login") or ""),
                corps=c["body"] or "",
                association=str(c.get("author_association") or ""),
                cree_le=_instant(c["created_at"]),
            )
            for c in lus
        ]

    def derniere_livraison(self) -> Optional[datetime]:
        """Quand le dernier ticket livré a été fermé — la cadence se compte de là."""
        fermes = self._get(
            "/issues", state="closed", labels=lv.DEPLOYE, sort="updated", per_page=PAR_PAGE
        )
        return max((_instant(t["closed_at"]) for t in fermes), default=None)

    def etat_du_site(self) -> tuple[Optional[etat_site.EtatDuSite], str]:
        """L'annonce du site et ce qui l'empêche de prouver quoi que ce soit (vide : rien)."""
        etat = etat_site.dernier(self._get("/issues", state="all", labels=etat_site.ETIQUETTE))
        return etat, etat_site.defaut(etat, horloge.maintenant())


class LogicielLu(correcteur.Logiciel):
    """Le dépôt public, en LECTURE : fusionner est le métier du conducteur de MEP."""

    def _lire(self, chemin: str, accept: str = "", **params) -> httpx.Response:
        entetes = {"Accept": accept} if accept else {}
        r = self.c.get(f"{self.base}{chemin}", params=params, headers=entetes)
        if r.status_code != 404:
            r.raise_for_status()
        return r

    def pr_du_signalement(self, numero: int) -> Optional[lv.Pr]:
        """La PR la plus récente de la branche du robot. L'auteur se JUGE ensuite
        (`livraison.defauts_de_la_pr`) : il ne filtre pas ici, ce serait taire un écart."""
        proprietaire = correcteur.LOGICIEL.split("/")[0]
        liste = self._lire(
            "/pulls", head=f"{proprietaire}:{cf.branche(numero)}", state="all", per_page=1
        ).json()
        if not liste:
            return None
        n = int(liste[0]["number"])
        p = self._lire(f"/pulls/{n}").json()
        #  GitHub calcule l'état de fusion à la première lecture : la suivante le rend.
        for _ in range(ESSAIS_FUSION):
            if p["state"] != "open" or p.get("mergeable_state") != "unknown":
                break
            time.sleep(PAUSE_FUSION_S)
            p = self._lire(f"/pulls/{n}").json()
        diff = self._lire(f"/pulls/{n}", accept="application/vnd.github.diff").text
        commits = self._lire(f"/pulls/{n}/commits", per_page=PAR_PAGE).json()
        return lv.Pr(
            numero=n,
            etat="fusionnée" if p["merged"] else "ouverte" if p["state"] == "open" else "fermée",
            auteur=str(p["user"]["login"]),
            branche=p["head"]["ref"],
            du_depot=((p["head"].get("repo") or {}).get("full_name") == correcteur.LOGICIEL),
            base=p["base"]["ref"],
            tete=p["head"]["sha"],
            cree_le=_instant(p["created_at"]),
            commits=[str((c.get("author") or {}).get("login") or "") for c in commits],
            adresse=p["html_url"],
            fichiers=cf.fichiers_du_patch(diff),
            nb_fichiers=int(p["changed_files"]),
            fusion=str(p.get("mergeable_state") or "unknown"),
        )

    def controles(self, tete: str) -> list[lv.Controle]:
        lus = self._lire(f"/commits/{tete}/check-runs", per_page=PAR_PAGE).json()
        runs = lus["check_runs"]
        #  Une liste tronquée ne vaut pas « tout est vert » : un contrôle illisible attend.
        manquants = [lv.Controle(nom="(non lus)")] if lus["total_count"] > len(runs) else []
        return manquants + [
            lv.Controle(nom=r["name"], conclusion=str(r["conclusion"] or "")) for r in runs
        ]

    def exiges(self) -> list[str]:
        protection = self._lire("/branches/main").json().get("protection") or {}
        return list((protection.get("required_status_checks") or {}).get("contexts") or [])

    def texte(self, chemin: str, ref: str = "main") -> Optional[str]:
        r = self._lire(f"/contents/{chemin}", accept="application/vnd.github.raw", ref=ref)
        return None if r.status_code == 404 else r.text

    def dev_en_avance(self) -> bool:
        r = self._lire("/compare/main...dev")
        return r.status_code != 404 and int(r.json()["ahead_by"]) > 0


def version_servie(depot: DepotLu) -> str:
    """La version que le site annonce servir, ou une chaîne vide si rien ne le prouve."""
    etat, defaut = depot.etat_du_site()
    return "" if etat is None or defaut else etat.version_logicielle


def mesurer(numero: int, depot: DepotLu, logiciel: LogicielLu) -> lv.Situation:
    pr = logiciel.pr_du_signalement(numero)
    situation = lv.Situation(numero=numero, commentaires=depot.echanges(numero), pr=pr)
    if pr is None:
        return situation
    textes = {f.chemin: logiciel.texte(f.chemin) or "" for f in pr.fichiers}
    situation.dans_main = lv.contenu_present(pr.fichiers, textes)
    if situation.dans_main:
        situation.version_main = json.loads(logiciel.texte("front/package.json") or "{}").get(
            "version", ""
        )
        situation.version_servie = version_servie(depot)
    elif pr.etat == "ouverte":
        situation.controles, situation.exiges = logiciel.controles(pr.tete), logiciel.exiges()
    else:
        situation.dev_en_avance = logiciel.dev_en_avance()
    return situation


def _acces() -> tuple[DepotLu, LogicielLu]:
    e = os.environ
    return DepotLu(e["DEPOT"], e["GH_TOKEN"]), LogicielLu(e["GH_TOKEN_LOGICIEL"])


def decider(numero_demande: Optional[int], travail: Optional[Path], ecrire: bool) -> int:
    """Joue chaque décision. Rend 1 si un correctif peut partir et que le site n'annonce plus
    rien : le passage échoue, ce qui avertit l'éditeur, au lieu de se reporter sans fin."""
    depot, logiciel = _acces()
    ouverts = depot.ouverts()
    attendent = {
        n: mesurer(n, depot, logiciel)
        for n, ticket in sorted(ouverts.items())
        if lv.a_livrer(robot.etiquettes(ticket))
    }
    maintenant = horloge.maintenant()
    retenue = lv.suspension(list(attendent.values()), depot.derniere_livraison(), maintenant)
    choisi, code = False, 0
    for numero, situation in attendent.items():
        if numero_demande and numero != numero_demande:
            continue
        decision = lv.decider(situation, maintenant)
        if decision.geste == lv.LIVRER and (retenue or choisi):
            #  Un seul correctif par passage : le train part seul.
            raison = retenue or "un autre correctif part à ce passage"
            decision = lv.GesteDeLivraison(geste=lv.ATTENDRE, raison=raison)
        print(f"#{numero} : {decision.geste}{f' — {decision.raison}' if decision.raison else ''}")
        plan = lv.planifier(situation, decision, os.environ["EDITEUR"], maintenant)
        if plan and ecrire:
            depot.jouer(numero, plan)
        if decision.geste == lv.LIVRER and travail:
            if defaut := depot.etat_du_site()[1]:
                print(f"::error::#{numero} pourrait partir, mais l’état du site manque : {defaut}")
                code = 1
                continue
            choisi = True
            correcteur.ecrire(travail, "titre.txt", lv.titre_du_train(numero))
            correcteur.ecrire(travail, "corps.md", lv.corps_du_train(numero, situation.pr.numero))
            correcteur.sortie_github("numero", str(numero))
            correcteur.sortie_github("pr", str(situation.pr.numero))
            correcteur.sortie_github("tete", situation.pr.tete)
    if not ecrire:
        print("À blanc : rien n’est écrit.")
    return code


def autoriser(numero: int, tete: str) -> int:
    """0 si ce correctif peut encore partir : tout se relit, « STOP » compris."""
    depot, logiciel = _acces()
    situation = mesurer(numero, depot, logiciel)
    decision = lv.decider(situation, horloge.maintenant())
    if decision.geste == lv.LIVRER and situation.pr.tete == tete:
        print(f"#{numero} : autorisé")
        return 0
    print(f"#{numero} : retenu — {decision.geste} {decision.raison}")
    return 1


def interrompre(numero: int, passage: str, ecrire: bool) -> None:
    corps = lv.interruption(os.environ["EDITEUR"], passage)
    print(f"#{numero} : mise en production interrompue")
    if ecrire:
        plan = robot.tri.Plan(commentaires=[corps], poser=(cf.PROPOSE,), retirer=())
        robot.Depot(os.environ["DEPOT"], os.environ["GH_TOKEN"]).jouer(numero, plan)


def etat() -> int:
    """L'annonce du site, en JSON, si elle prouve quelque chose — sinon 1, et la raison."""
    annonce, defaut = DepotLu(os.environ["DEPOT"], os.environ["GH_TOKEN"]).etat_du_site()
    if annonce is None or defaut:
        print(f"état du site : {defaut}", file=sys.stderr)
        return 1
    print(annonce.model_dump_json())
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("geste", choices=("decider", "autoriser", "interrompre", "etat"))
    p.add_argument("--numero", type=int)
    p.add_argument("--tete", default="")
    p.add_argument("--passage", default="")
    p.add_argument("--travail", type=Path)
    p.add_argument("--ecrire", action="store_true")
    a = p.parse_args()
    if a.geste == "etat":
        return etat()
    if a.geste == "autoriser":
        return autoriser(a.numero, a.tete)
    if a.geste == "interrompre":
        interrompre(a.numero, a.passage, a.ecrire)
        return 0
    return decider(a.numero, a.travail, a.ecrire)


if __name__ == "__main__":
    sys.exit(main())
