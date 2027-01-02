"""Les commandes des deux nœuds SIMULÉS du banc de la bascule (`banc_bascule.py`, #4468).

Le banc pose, devant le PATH, un lien par commande vers ce fichier : `bascule.sh` et ses
modules s'exécutent pour de vrai, seuls `docker`, `ssh`, `systemctl`, `curl`… sont joués ici.
Le nœud courant est `BANC_NOEUD` ; `ssh` rejoue la commande reçue sur l'autre.

L'état vit dans `banc_bascule_etat.py`, le lien entre les nœuds dans `banc_bascule_ssh.py`.
L'horloge est virtuelle : `sleep`, une résolution lente ou un démarrage qui dépasse sa
limite l'avancent, sans attendre.
"""

from __future__ import annotations

import os
import pathlib
import signal
import subprocess
import sys
import time

from banc_bascule_etat import (
    ADRESSES,
    BANC,
    CONTENEURS,
    HOTES,
    NOEUD,
    VERROU,
    Etat,
    geste,
    panne,
    passer,
)
from banc_bascule_ssh import rsync, ssh


def psql(requete: str) -> int:
    with Etat() as e:
        n = e["noeuds"][NOEUD]
        if "postgres" not in n["services"]:
            return 1
        if "pg_promote" in requete:
            if panne(e, "promotion"):
                return 1
            if panne(e, "promotion-tardive"):
                e["promotion_en_attente"] = True
                print("f")
                return 0
            n["base"] = "primaire"
            e["promu"] = True
            geste("promotion")
            print("t")
        elif "pg_is_in_recovery" in requete:
            print("f" if n["base"] == "primaire" else "t")
        elif "pg_stat_wal_receiver" in requete:
            print("" if e["pannes"].get("replique-muette") else "streaming")
        elif "pg_wal_lsn_diff" in requete:
            print("1000")
    return 0


def docker(args: list[str]) -> int:
    if args[0] == "ps":
        with Etat() as e:
            if panne(e, f"docker-ps-{NOEUD}"):
                return 1
            print("\n".join(CONTENEURS[s] for s in e["noeuds"][NOEUD]["services"]))
        return 0
    if args[0] == "exec" and "psql" in args:
        return psql(
            args[args.index("-c") + 1]
            if "-c" in args
            else args[-1]
            if args[-1].startswith("select")
            else sys.stdin.read()
        )
    if args[0] == "exec" and "curl" in args:
        with Etat() as e:
            pret = "api" in e["noeuds"][NOEUD]["services"] and not panne(e, f"api-{NOEUD}")
        print("200" if pret else "000", end="")
        return 0 if pret else 7
    if args[:2] == ["volume", "inspect"]:
        with Etat() as e:
            if panne(e, "volume"):
                return 1
        print(BANC / NOEUD)
        return 0
    if args[:2] == ["compose", "stop"] or args[:2] == ["compose", "up"]:
        services = [a for a in args[2:] if not a.startswith("-")]
        if not services:
            geste(f"INTERDIT compose {args[1]} sans liste")
            return 1
        with Etat() as e:
            en_marche = e["noeuds"][NOEUD]["services"]
            base = "-base" if services == ["postgres"] else ""
            if panne(e, f"compose-{args[1]}{base}-{NOEUD}"):
                return 1
            for s in services:
                if args[1] == "up" and s not in en_marche:
                    en_marche.append(s)
                elif args[1] == "stop" and s in en_marche:
                    en_marche.remove(s)
            geste(f"{args[1]} {' '.join(services)}")
            if base and args[1] == "stop" and NOEUD == "rpi1":
                e["base_arretee"] = True
            if args[1] == "up" and panne(e, f"signal-{NOEUD}"):
                os.kill(int((BANC / "pid").read_text()), signal.SIGTERM)
            differee = None
            if args[1] == "up" and NOEUD == "rpi1" and "api" in services:
                passer(e, 300 if panne(e, "relance-lente") else 5)
                differee = e.pop("differee", None)
                if (
                    e.pop("promotion_en_attente", False)
                    and "postgres" in e["noeuds"]["rpi2"]["services"]
                ):
                    e["noeuds"]["rpi2"]["base"] = "primaire"
        if differee:
            env = {**os.environ, "BANC_NOEUD": "rpi2"}
            subprocess.run([os.environ["BANC_BASH"], "-c", differee], env=env)
    return 0


def systemctl(args: list[str]) -> int:
    with Etat() as e:
        n = e["noeuds"][NOEUD]
        if args[0] == "is-active":
            print(n["tunnel"])
            return 0 if n["tunnel"] == "active" else 3
        if args[0] == "show":
            print(e["limite"])
            return 0
        geste(f"tunnel {args[0]}")
        if args[0] == "start" and n["tunnel"] != "active":
            if panne(e, f"tunnel-{NOEUD}"):
                n["tunnel"] = "activating"
                if panne(e, f"tunnel-tardif-{NOEUD}"):  # après les 120 s où le script insiste
                    e["relance_a"] = e["horloge"] + 180
                e["horloge"] += 15
                print(
                    "Job for cloudflared.service failed because a timeout was exceeded.",
                    file=sys.stderr,
                )
                return 1
            n["tunnel"] = "active"
        elif args[0] == "stop":
            if panne(e, f"tunnel-stop-{NOEUD}"):
                return 1
            n["tunnel"] = "inactive"
            e["coupe"] = e.get("coupe") or NOEUD == "rpi1"
    return 0


def curl(args: list[str]) -> int:
    url = next(a for a in args if a.startswith("http"))
    with Etat() as e:
        noeuds = e["noeuds"]
        voisin = ADRESSES.get(url.split("/")[2])
        if "localhost" in url:
            pret = {"api", "caddy"} <= set(noeuds[NOEUD]["services"])
            if panne(e, f"api-muette-{NOEUD}"):  # toute l'attente du script y passe
                passer(e, 90)
                pret = False
            if e["pannes"].get(f"api-tardive-{NOEUD}"):
                pret = pret and e["horloge"] >= e.setdefault("api_a", e["horloge"] + 110)
        elif voisin:
            pret = {"api", "caddy"} <= set(noeuds[voisin]["services"])
            pret = pret and not e.get("partition")
        else:
            avec = [n for n in noeuds.values() if n["tunnel"] == "active"]
            pret = bool(avec) and all("api" in n["services"] for n in avec)
            pret = pret and not e["pannes"].get("url-publique")
    print("200" if pret else "503", end="")
    return 0


def horloge(args: list[str]) -> int:
    with Etat() as e:
        ms = int(time.time() * 1000) + int(e["horloge"] * 1000)
    if args == ["+%s%3N"]:
        print(ms)
    elif args == ["+%s"]:
        print(ms // 1000)
    else:
        return subprocess.run(["/bin/date", *args]).returncode
    return 0


def avancer(secondes: float) -> int:
    with Etat() as e:
        passer(e, secondes)
    return 0


def resoudre() -> int:
    with Etat() as e:
        e["horloge"] += e["resolution"][NOEUD]
        muet = bool(e["pannes"].get(f"noms-{NOEUD}"))
    return 2 if muet else 0


def python(args: list[str]) -> int:
    """Le moteur d'envoi de `lib-alert.sh` (`python3 - <sujet> <corps> …`) : capté.

    Chaque envoi dit dans quel état il part : les verrous encore posés, et son délai."""
    if args and args[0] == "-":
        sys.stdin.read()
        verrous = [role for role in HOTES if (BANC / role / VERROU).exists()]
        delai = os.environ.get("BANC_DELAI")
        with Etat() as e:
            e["envois"].append({"verrous": verrous, "delai": delai})
            if panne(e, "courriel-muet"):
                passer(e, float(delai or 0))
                return 124
        with open(BANC / "courriels", "a") as f:
            f.write(f"{args[1]}\n{args[2]}\n")
        return 0
    return subprocess.run([sys.executable, *args]).returncode


def touch(args: list[str]) -> int:
    for chemin in map(pathlib.Path, args):
        chemin.touch()
        if chemin.name == VERROU:
            with Etat() as e:
                e["verrous"][chemin.parent.name] = e["horloge"]
    return 0


def main() -> int:
    nom, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
    if nom == "hostname":
        print(HOTES[NOEUD])
        return 0
    if nom == "sudo":
        return subprocess.run([a for a in args if a != "-n"]).returncode
    if nom == "timeout":
        args = args[2:] if args[0] == "-k" else args
        return subprocess.run(args[1:], env={**os.environ, "BANC_DELAI": args[0]}).returncode
    if nom == "stat":
        print(100)
        return 0
    if nom == "df":
        with Etat() as e:
            e["mesure"] = args[0]
            if panne(e, f"df-{NOEUD}"):
                return 1
            sans_mesure = panne(e, f"df-tiret-{NOEUD}")  # `df` écrit « - » quand il ne sait pas
            libre = "-" if sans_mesure else "50" if panne(e, f"disque-{NOEUD}") else "50000"
            print(f"Avail\n{libre}")
        return 0
    if nom == "git":
        with Etat() as e:
            if "fetch" in args and panne(e, f"fetch-{NOEUD}"):
                return 128
        print("abcdef1234567890")
        return 0
    if nom == "sleep":
        return avancer(float(args[0]))
    table = {"ssh": ssh, "docker": docker, "systemctl": systemctl, "curl": curl, "date": horloge}
    table |= {"touch": touch, "rsync": rsync}
    if nom in table:
        return table[nom](args)
    if nom == "getent":
        return resoudre()
    if nom == "python3":
        return python(args)
    if nom == "chmod":
        with Etat() as e:
            return int(panne(e, f"chmod-{NOEUD}"))
    return 0  # chown : sans objet ici
