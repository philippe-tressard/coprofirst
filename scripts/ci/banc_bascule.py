#!/usr/bin/env python3
"""Banc de la bascule : `bascule.sh` et ses modules EXÉCUTÉS sur deux nœuds simulés (#4468).

Le 01/01/2027, une commande passée par `run` a échoué en phase 6 : le piège `trap … ERR`
n'est pas hérité dans une fonction sans `errtrace`, le retour arrière ne s'est pas joué et
le site est resté coupé douze minutes. Les fonctions de décision étaient justes et testées ;
c'est leur ENCHAÎNEMENT que rien n'exerçait. Ici, le vrai script tourne de bout en bout,
une panne posée à la fois, et l'on juge l'état où il laisse les deux nœuds.

Tenu dans chaque cas, quel que soit l'incident : jamais deux primaires en marche, jamais un
`docker compose` sans liste de services, le verrou rendu sur les deux nœuds, jamais expiré en
cours de route, un courriel au plus, parti les verrous rendus et sous un délai, et dont les
commandes se recopient sans risque (`conseils_faux`).

    python scripts/ci/banc_bascule.py --selftest [--racine <arbre à juger>]
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from banc_bascule_cas import CAS as CAS_COMMUNS
from banc_bascule_cas import Cas
from banc_bascule_cas_muet import CAS_MUETS
from banc_bascule_cas_pair import CAS_DU_PAIR

CAS = CAS_COMMUNS + CAS_DU_PAIR + CAS_MUETS
ICI = pathlib.Path(__file__).resolve()
APPLICATIFS = ["api", "front", "caddy", "whatsapp-bridge"]
COMMANDES = (
    "ssh docker systemctl curl date sleep getent python3 hostname sudo timeout stat df git "
    "rsync chown chmod touch"
).split()
#: Les seules constantes du script raccourcies : sa racine, et l'attente de l'API (150 s réelles).
RACINE_ECRITE = "REPO=/opt/5hostachy"
ATTENTE_ECRITE = re.compile(r"^HEALTH_TIMEOUT=\d+", re.M)


def table_des_noeuds(racine: pathlib.Path) -> list[list[str]]:
    """La table hôte ⇄ rôle ⇄ adresse de `lib-role.sh`, jamais recopiée (#3467)."""
    trouvee = re.search(
        r'^ROLE_TABLE="([^"]+)"', (racine / "scripts/lib/lib-role.sh").read_text(), re.M
    )
    assert trouvee, "ROLE_TABLE introuvable dans lib-role.sh"
    return [ligne.split(":") for ligne in trouvee.group(1).split()]


def peremption(racine: pathlib.Path) -> str:
    """Le seuil de `lib-verrou.sh`, jamais recopié."""
    texte = (racine / "scripts/lib/lib-verrou.sh").read_text()
    trouvee = re.search(r"^VERROU_STALE_S=\$\{VERROU_STALE_S:-(\d+)\}", texte, re.M)
    assert trouvee, "VERROU_STALE_S introuvable dans lib-verrou.sh"
    return trouvee.group(1)


def _noeud(
    banc: pathlib.Path, racine: pathlib.Path, nom: str, ip: str, actif: bool, noyau: str
) -> None:
    depot = banc / nom
    (depot / "scripts" / "exploitation").mkdir(parents=True)
    (depot / "scripts" / "lib").symlink_to(racine / "scripts" / "lib")
    (depot / ".active").write_text("rpi1\n")
    origine = "https://5hostachy.fr" if actif else f"http://{ip}"
    (depot / ".env").write_text(
        f"DATABASE_URL=postgresql+psycopg://essai@postgres:5432/essai\nORIGIN={origine}\n"
        "MAIL_SERVER=courriel.test\nMAIL_USERNAME=essai\n"
    )
    (depot / "creds.json").write_text("{}")
    (depot / "scripts/exploitation/noyau-standby.sh").write_text(f"#!/bin/sh\n{noyau}\n")
    (depot / "scripts/exploitation/noyau-standby.sh").chmod(0o755)
    (depot / "scripts/exploitation/reconstruire-replique.sh").write_text("exit 0\n")


def jouer(cas: Cas, racine: pathlib.Path) -> list[str]:
    """Joue le script sous la panne du cas ; rend les écarts constatés (vide : conforme)."""
    bash = shutil.which("bash")
    assert bash, "bash introuvable"
    with tempfile.TemporaryDirectory() as d:
        banc = pathlib.Path(d).resolve()
        table = table_des_noeuds(racine)
        for _, role, ip in table:
            _noeud(banc, racine, role, ip, role == "rpi1", cas.noyau)
        (banc / "bin").mkdir()
        faux = banc / "faux"
        faux.write_text(
            f"#!{sys.executable}\nimport sys\n\nsys.path.insert(0, {str(ICI.parent)!r})\n"
            "from banc_bascule_noeud import main\n\nsys.exit(main())\n"
        )
        faux.chmod(0o755)
        for c in COMMANDES:
            (banc / "bin" / c).symlink_to(faux)
        for f in ("gestes", "courriels"):
            (banc / f).touch()
        (banc / "etat.json").write_text(
            json.dumps(
                {
                    "noeuds": {
                        "rpi1": {
                            "services": [*APPLICATIFS, "postgres"],
                            "base": "primaire",
                            "tunnel": "active",
                        },
                        "rpi2": {
                            "services": ["postgres"],
                            "base": "replique",
                            "tunnel": "inactive",
                        },
                    },
                    "pannes": cas.pannes,
                    "resolution": cas.resolution,
                    "limite": cas.limite,
                    "horloge": 0,
                    "promu": False,
                    "retour": False,
                    "verrous": {},
                    "violations": [],
                    "defauts": [],
                    "envois": [],
                }
            )
        )
        if cas.verrous_d_un_autre:
            for n in ("rpi1", "rpi2"):
                (banc / n / ".bascule-lock").touch()
        texte = (racine / "scripts/exploitation/bascule.sh").read_text()
        assert RACINE_ECRITE in texte and ATTENTE_ECRITE.search(texte), "constantes introuvables"
        texte = texte.replace(RACINE_ECRITE, f"REPO={banc / 'rpi1'}; echo $$ > {banc}/pid")
        script = banc / "rpi1/scripts/exploitation/bascule.sh"
        script.write_text(ATTENTE_ECRITE.sub("HEALTH_TIMEOUT=2", texte))
        env = {
            "PATH": f"{banc / 'bin'}:{os.environ['PATH']}",
            "HOME": str(banc),
            "BANC": str(banc),
            "BANC_BASH": bash,
            "BANC_NOEUD": "rpi1",
            "BANC_TABLE": " ".join(":".join(n) for n in table),
            "BANC_PEREMPTION": peremption(racine),
            "ALERT_COOLDOWN_FILE": str(banc / "silence"),
            "ATTENTE_API_RETOUR": "2",
            "ALERT_REPO": str(banc / "rpi1"),
            "LC_ALL": os.environ.get("LC_ALL", "C.UTF-8"),
        }
        r = subprocess.run(
            [bash, str(script), *cas.args],
            env=env,
            capture_output=True,
            text=True,
            input="",  # un tube : `</dev/null` s'y reconnaît
            timeout=180,
        )
        return _ecarts(cas, banc, r)


def _ecarts(cas: Cas, banc: pathlib.Path, r: subprocess.CompletedProcess) -> list[str]:
    etat = json.loads((banc / "etat.json").read_text())
    gestes = (banc / "gestes").read_text()
    courriels = (banc / "courriels").read_text()
    journal = r.stdout + r.stderr
    if "tunnel_a" in etat:  # une commande orpheline finit, que le script ait attendu ou non
        etat["noeuds"]["rpi2"]["tunnel"] = "active"
    ecarts = [] if cas.un_instant else sorted(set(etat["violations"]))
    if cas.un_instant and not etat["violations"]:
        ecarts.append("la panne posée n'a pas produit deux primaires : le cas n'éprouve rien")
    if r.returncode != cas.code:
        ecarts.append(f"code {r.returncode}, attendu {cas.code}")
    if ": command not found" in journal:  # un module appelé avant d'être chargé
        ecarts.append("une commande ou une fonction du script n'existe pas")
    if "INTERDIT" in gestes:
        ecarts.append("un `docker compose` sans liste de services")
    if ("rpi1 tunnel stop" in gestes) != cas.coupure:
        ecarts.append("le site a été coupé" if not cas.coupure else "le tunnel n'a pas été arrêté")
    if not cas.coupure and gestes:
        ecarts.append(f"des gestes alors que rien ne devait bouger : {gestes.split(chr(10))[:3]}")
    for n in ("rpi1", "rpi2"):
        pose = (banc / n / ".bascule-lock").exists()
        if cas.verrous_d_un_autre or (cas.verrou_du_pair and n == "rpi2"):
            ecarts += [] if pose else [f"le verrou d'un autre a été retiré de {n}"]
        elif cas.joignable or n == "rpi1":  # injoignable, le verrou du pair ne se rend pas
            ecarts += [f"le verrou reste posé sur {n}"] if pose else []
            if any(n in v["verrous"] for v in etat["envois"]):
                ecarts.append(f"un courriel part, le verrou de {n} encore posé")
    if any(v["delai"] is None for v in etat["envois"]):
        ecarts.append("un courriel part sans délai : un serveur muet retiendrait le script")
    if len(etat["envois"]) > 1:
        ecarts.append(f"{len(etat['envois'])} courriels pour un seul passage")
    complet = {*APPLICATIFS, "postgres"}
    sert = [
        n
        for n, e in etat["noeuds"].items()
        if e["tunnel"] == "active" and complet <= set(e["services"]) and e["base"] == "primaire"
    ]
    #  L'état final se juge dans TOUS les cas : un cas où personne ne sert aussi.
    if sert != ([cas.sert] if cas.sert else []):
        ecarts.append(f"sert : {sert or 'personne'}, attendu {cas.sert} — {etat['noeuds']}")
    reste = tuple(
        f"tunnel {n}"
        for n, e in etat["noeuds"].items()
        if n not in sert and e["tunnel"] == "active"
    )
    if reste != cas.reste:
        ecarts.append(f"actif sur un nœud qui ne sert pas : {reste}, attendu {cas.reste}")
    primaires = [
        n
        for n, e in etat["noeuds"].items()
        if "postgres" in e["services"] and e["base"] == "primaire"
    ]
    if len(primaires) > 1:
        ecarts.append("deux primaires à la fin")
    ecarts += sorted(set(etat["defauts"])) + conseils_faux(courriels, etat, primaires)
    publics = cas.publics if cas.publics is not None else (cas.sert,)
    for n, attendu in zip(("rpi1", "rpi2"), cas.actifs or (cas.sert, cas.sert), strict=True):
        actif = (banc / n / ".active").read_text().strip()
        if actif != attendu:
            ecarts.append(f".active de {n} dit {actif}, attendu {attendu}")
        if ("ORIGIN=https://" in (banc / n / ".env").read_text()) != (n in publics):
            ecarts.append(f"le .env de {n} n'a pas l'origine de son rôle")
    ecarts += [f"journal muet sur « {m} »" for m in cas.dit if m not in journal]
    ecarts += [f"le journal dit « {m} »" for m in cas.tait if m in journal]
    if cas.courriel is None and courriels:
        ecarts.append(f"courriel inattendu : {courriels.splitlines()[0]}")
    if cas.courriel and cas.courriel not in courriels:
        ecarts.append(f"aucun courriel ne dit « {cas.courriel} »")
    if cas.courriel_tait and cas.courriel_tait in courriels:
        ecarts.append(f"un courriel dit « {cas.courriel_tait} »")
    if ecarts and os.environ.get("BANC_BAVARD"):
        ecarts.append("\n" + journal + "\n--gestes\n" + gestes + "\n--courriels\n" + courriels)
    return ecarts


#: Les règles de `conseils_faux` qui ont eu un courriel à juger ; `main` les exige toutes.
REGLES = {"réplique", "site coupé", "ne pas arrêter", "disque"}
REGLES_JOUEES: set[str] = set()


def conseils_faux(courriel: str, etat: dict, primaires: list[str]) -> list[str]:
    """Un courriel se recopie tel quel : sur quel nœud, et dans quel ordre (rpi1 a basculé)."""
    faux = []

    def juge(regle: str, tenue: bool, ecart: str) -> None:
        REGLES_JOUEES.add(regle)
        faux.extend([] if tenue else [f"courriel : {ecart}"])

    #  Elle EFFACE la base du nœud où on la lance : jamais celui du primaire.
    for m in re.finditer(r"reconstruire-replique\.sh", courriel):
        ou = re.findall(r"[Ss]ur (rpi\d)", courriel[: m.start()])[-1:]
        juge("réplique", bool(ou) and ou[0] not in primaires, f"la réplique se referait sur {ou}")
    garde_la_base = "NE PAS arrêter la base" in courriel
    if "SITE COUPÉ" in courriel and not garde_la_base:
        #  La base du pair s'arrête après l'avoir mesuré, et AVANT que celle d'ici reparte.
        etapes = (
            r"Si rpi2 répond 200 depuis.*ne rien y arrêter",
            r"sur rpi2 : .*docker compose stop .*postgres",
            r"sur rpi1 : .*docker compose up -d --no-recreate postgres",
        )
        ordre = "(?s:.*)".join(etapes)
        juge("site coupé", bool(re.search(ordre, courriel)), "garde, arrêt du pair, relance ici")
    if garde_la_base:
        #  Comme la phase 7 : sans cela, un redémarrage rendrait le tunnel à l'ancien actif.
        ordre = (
            r"sur rpi1 : .*systemctl stop cloudflared && sudo systemctl disable cloudflared.*\n"
            r" *sur rpi2 : .*systemctl enable cloudflared && sudo systemctl start cloudflared"
        )
        juge("ne pas arrêter", bool(re.search(ordre, courriel)), "tunnels laissés au redémarrage")
    for chemin in re.findall(r"df -h (\S+)", courriel):
        juge("disque", chemin == etat["mesure"], f"df {chemin}, mesuré sur {etat['mesure']}")
    return faux


#: Un piège ERR qui DÉCIDE : sans `errtrace` il ne voit pas l'intérieur d'une fonction, et
#: jamais une variable absente (`set -u`) ni un `exit`. Une décision se prend à la SORTIE.
PIEGE_ERR = re.compile(r"^\s*trap\s+(?!-\s).*\bERR\b")
#: Le filet de `lib-journal.sh` ne fait que RETENIR la commande à citer, sous `errtrace`.
PIEGES_ADMIS = {"scripts/lib/lib-journal.sh"}


def pieges_err(racine: pathlib.Path) -> list[str]:
    fautifs = []
    lus = sorted((racine / "scripts").rglob("*.sh"))
    assert len(lus) > 50, f"{len(lus)} scripts lus sous {racine} : le contrôle ne voit rien"
    for f in lus:
        nom = f.relative_to(racine).as_posix()
        for i, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if PIEGE_ERR.search(ligne) and nom not in PIEGES_ADMIS:
                fautifs.append(f"{nom}:{i} : {ligne.strip()}")
    return fautifs


def main() -> int:
    if "--selftest" not in sys.argv[1:]:
        print(__doc__)
        return 2
    racine = ICI.parents[2]
    if "--racine" in sys.argv:
        racine = pathlib.Path(sys.argv[sys.argv.index("--racine") + 1]).resolve()
    echec = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for cas, ecarts in zip(CAS, pool.map(lambda c: jouer(c, racine), CAS), strict=True):
            print(f"{'FAIL' if ecarts else 'PASS'}  {cas.nom}")
            for e in ecarts:
                print(f"        {e}")
            echec += bool(ecarts)
    fautifs = pieges_err(racine)
    print(
        f"{'FAIL' if fautifs else 'PASS'}  aucun piège ERR ne décide (hors {', '.join(PIEGES_ADMIS)})"
    )
    for f in fautifs:
        print(f"        {f}")
    echec += bool(fautifs)
    muettes = sorted(REGLES - REGLES_JOUEES)  # une règle sans courriel à juger ne prouve rien
    print(f"{'FAIL' if muettes else 'PASS'}  chaque règle sur les courriels en a jugé un")
    print("".join(f"        aucun courriel pour « {r} »\n" for r in muettes), end="")
    echec += bool(muettes)
    print("== banc de la bascule : TOUS OK ==" if not echec else f"== {echec} ÉCHEC(S) ==")
    return 1 if echec else 0


if __name__ == "__main__":
    sys.exit(main())
