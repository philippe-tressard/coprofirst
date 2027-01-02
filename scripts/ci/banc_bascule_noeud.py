"""Les commandes des deux nœuds SIMULÉS du banc de la bascule (`banc_bascule.py`, #4468).

Le banc pose, devant le PATH, un lien par commande vers ce fichier : `bascule.sh` et ses
modules s'exécutent pour de vrai, seuls `docker`, `ssh`, `systemctl`, `curl`… sont joués ici.
Le nœud courant est `BANC_NOEUD` ; `ssh` rejoue la commande reçue sur l'autre.

L'état d'un nœud tient en un fichier JSON par banc. Après chaque geste, l'invariant est
jugé : deux bases PRIMAIRES en marche en même temps s'écrivent dans `violations`.
L'horloge est virtuelle : `sleep`, une résolution lente ou un démarrage qui dépasse sa
limite l'avancent, sans attendre.
"""

from __future__ import annotations

import fcntl
import json
import os
import pathlib
import signal
import stat
import subprocess
import sys
import time

BANC = pathlib.Path(os.environ["BANC"])
NOEUD = os.environ.get("BANC_NOEUD", "rpi1")
#: Hôte, rôle et adresse de chaque nœud : la table de `lib-role.sh`, lue par le banc.
TABLE = [ligne.split(":") for ligne in os.environ["BANC_TABLE"].split()]
HOTES = {role: hote for hote, role, _ in TABLE}
ADRESSES = {ip: role for _, role, ip in TABLE}
CONTENEURS = {
    "api": "hostachy_api",
    "front": "hostachy_front",
    "caddy": "hostachy_caddy",
    "whatsapp-bridge": "hostachy_whatsapp",
    "postgres": "hostachy_postgres",
}
VERROU = ".bascule-lock"
#: L'âge (s) au bout duquel un verrou ne protège plus : `VERROU_STALE_S`, lue par le banc.
PEREMPTION = int(os.environ["BANC_PEREMPTION"])


class Etat:
    """L'état des deux nœuds, lu et réécrit sous verrou."""

    def __enter__(self) -> dict:
        self.verrou = open(BANC / "verrou", "w")
        fcntl.flock(self.verrou, fcntl.LOCK_EX)
        self.donnees = json.loads((BANC / "etat.json").read_text())
        return self.donnees

    def __exit__(self, *_exc) -> None:
        primaires = [
            n
            for n, e in self.donnees["noeuds"].items()
            if "postgres" in e["services"] and e["base"] == "primaire"
        ]
        if len(primaires) > 1:
            self.donnees["violations"].append("deux primaires en marche")
        for role, pose in self.donnees["verrous"].items():
            #  Le pair figé ne se redate pas : son verrou à lui expirera, et c'est connu.
            tenu = (BANC / role / VERROU).exists() and not (
                role == "rpi2" and self.donnees.get("fige")
            )
            if tenu and self.donnees["horloge"] - pose > PEREMPTION:
                self.donnees["defauts"].append(f"le verrou de {role} a expiré en cours de route")
        (BANC / "etat.json").write_text(json.dumps(self.donnees))
        self.verrou.close()


def geste(texte: str) -> None:
    with open(BANC / "gestes", "a") as f:
        f.write(f"{NOEUD} {texte}\n")


def panne(etat: dict, nom: str) -> bool:
    """La panne `nom` est-elle posée ? Un nombre : elle dure autant d'appels."""
    reste = etat["pannes"].get(nom, 0)
    if isinstance(reste, bool):
        return reste
    if reste > 0:
        etat["pannes"][nom] = reste - 1
        return True
    return False


def attente_du_pair(e: dict, commande: str) -> tuple[int, bool]:
    """Le SSH qui se fige, ou qui dure : 124 quand la limite posée passe d'abord, et si la
    commande finit quand même chez le pair (lent, oui ; figé, non).

    Un SSH figé sans limite ne rendrait jamais la main : le défaut se note, et l'on continue."""
    limite = float(os.environ.get("BANC_DELAI", "inf"))
    if "BANC_DELAI" in os.environ and not stat.S_ISCHR(os.fstat(0).st_mode):
        e["defauts"].append("un SSH borné garde l'entrée du script : une touche le suspendrait")
    #  Seul le retour arrière arrête le tunnel du pair : c'est là qu'il commence.
    retour = e["retour"] = e["retour"] or "stop cloudflared" in commande
    relance = retour and "api" in e["noeuds"]["rpi1"]["services"]
    arret = retour and "compose stop" in commande
    if retour and "is-active cloudflared" in commande:
        e.setdefault("relecture", e["horloge"])  # la première fois qu'il relit le pair
    depuis = e["horloge"] - e.get("relecture", float("inf"))
    duree = 0.0
    if (
        (retour and panne(e, "ssh-fige"))
        or any(debut <= depuis < fin for debut, fin in e["pannes"].get("gels", []))
        or (relance and panne(e, "ssh-fige-a-la-relance"))
        or ("GIT_CURL_VERBOSE" in commande and panne(e, "fetch-fige"))
    ):
        duree, e["fige"] = float("inf"), True
    elif arret and panne(e, "arret-fige"):
        duree = float("inf")
    elif arret and panne(e, "arret-lent"):
        duree = 80  # les délais de grâce du tunnel et des services, mis bout à bout
    elif retour and panne(e, "pair-lent"):
        duree = 40
    if duree == limite == float("inf"):
        e["defauts"].append(f"un SSH figé n'a pas de limite : « {commande[:50]} »")
        return 255, False
    passer(e, min(duree, limite))
    return (124 if duree > limite else 0), duree < float("inf")


def prendre_la_main(promue: bool) -> None:
    """Le pair s'est figé, a redémarré, et sa surveillance le fait passer actif.

    Ce nœud est isolé par la vraie commande de `lib-failover.sh`. Non promue : la promotion
    du pair échoue, ou dure encore ; son verrou à LUI est alors posé."""
    with Etat() as e:
        e["verrous"].clear()  # le verrou de la bascule a expiré, c'est ce qui le lui permet
        e["horloge"] += 960
    modules = "for m in applicatifs verrou failover env-role; do . scripts/lib/lib-$m.sh; done; "
    isoler = 'eval "$(isoler_ancien_actif_sh rpi2 1 | sed "s#/opt/5hostachy#$PWD#")"'
    gestes = {"rpi1": isoler, "rpi2": "env_role_appliquer .env actif" if promue else ":"}
    for noeud, commande in gestes.items():
        subprocess.run(
            [os.environ["BANC_BASH"], "-c", modules + commande],
            cwd=BANC / noeud,
            env={**os.environ, "BANC_NOEUD": noeud},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            check=True,
        )
    (BANC / "rpi2" / VERROU).unlink(missing_ok=True)
    if not promue:
        (BANC / "rpi2" / VERROU).touch()
        return
    (BANC / "rpi2/.active").write_text("rpi2\n")
    with Etat() as e:
        e["noeuds"]["rpi2"] = {
            "services": list(CONTENEURS),
            "base": "primaire",
            "tunnel": "active",
        }


def ssh(args: list[str]) -> int:
    while args and args[0].startswith("-"):
        args = args[2:]
    cible = ADRESSES[args[0].split("@")[1]]
    commande = " ".join(args[1:])
    with Etat() as e:
        if e.get("partition") or panne(e, "ssh"):
            return 255
        code, finit = attente_du_pair(e, commande)
        if code and not finit:
            return code
        prise = e["pannes"].get("prise-de-main", {})
        depuis = e.get(prise.get("depuis", "coupe"))  # la coupure, ou le retour arrière
        if not (depuis and prise and prise["pendant"] in commande):
            prise = {}
        elif e["pannes"].pop("prise-de-main") and not prise.get("apres"):
            commande = "exit 255"  # la commande d'ici était suspendue : elle tombe
        if e.get("coupe") and panne(e, "active-vide"):
            (BANC / "rpi1/.active").write_text("")
        #  Le réseau local se rompt quand le pair démarre son tunnel : lui sert, seul.
        if "while" in commande and panne(e, "partition"):
            e["partition"] = True
            e["noeuds"][cible]["tunnel"] = "active"
            return 255
        if e["promu"] and panne(e, "ssh-apres-promotion"):
            return 255
        if e.get("coupe") and panne(e, "ssh-apres-coupure"):
            return 255
        #  Le SSH se rompt, la commande distante continue : elle finira APRÈS l'isolement.
        if "demarrer_conteneurs" in commande and panne(e, "orpheline-conteneurs"):
            e["differee"] = commande.replace("/opt/5hostachy", str(BANC / cible))
            return 255
        if "while" in commande and panne(e, "orpheline-tunnel"):
            e["boucle_jusqu_a"] = e["horloge"] + 90
            return 255
        if "while" in commande and panne(e, "orpheline-tardive"):
            e["tunnel_a"] = e["horloge"] + 12  # après une première relecture du pair à vide
            return 255
        #  La phase 7 commence, et le pair ne répond plus à son tout premier appel.
        if "/.active" in commande and "echo" in commande and panne(e, "ssh-phase-7"):
            return 255
        #  Le sous-shell qui JUGE, avant la coupure, meurt sans rien écrire.
        if "getent" in commande and panne(e, "jugement-tue"):
            os.kill(_enfant_du_script(), signal.SIGKILL)
    env = {**os.environ, "BANC_NOEUD": cible}
    env.pop("BANC_DELAI", None)  # la limite est celle du SSH, pas de la commande distante
    commande = commande.replace("/opt/5hostachy", str(BANC / cible))
    sortie = subprocess.DEVNULL if code else None
    r = subprocess.run([os.environ["BANC_BASH"], "-c", commande], env=env, stdout=sortie)
    if prise:
        prendre_la_main(prise["promue"])
    return code or r.returncode


def _enfant_du_script() -> int:
    """Le processus né directement du script, dont celui-ci descend."""
    script, pid = int((BANC / "pid").read_text()), os.getpid()
    while True:
        parent = int(subprocess.check_output(["ps", "-o", "ppid=", "-p", str(pid)]))
        if parent == script:
            return pid
        assert parent > 1, "le script n'est pas un ancêtre"
        pid = parent


def passer(e: dict, secondes: float) -> None:
    """Le temps passe — une boucle orpheline, chez le pair, relance son tunnel ; ici, systemd."""
    e["horloge"] += secondes
    if e["horloge"] < e.get("boucle_jusqu_a", 0):
        e["noeuds"]["rpi2"]["tunnel"] = "active"
    if e["horloge"] >= e.get("tunnel_a", float("inf")):
        del e["tunnel_a"]
        e["noeuds"]["rpi2"]["tunnel"] = "active"
    if e["horloge"] >= e.get("relance_a", float("inf")):
        e["noeuds"]["rpi1"]["tunnel"] = "active"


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
    table["touch"] = touch
    if nom in table:
        return table[nom](args)
    if nom == "getent":
        return resoudre()
    if nom == "python3":
        return python(args)
    if nom in ("chmod", "rsync"):
        with Etat() as e:
            return int(panne(e, f"{nom}-{NOEUD}"))
    return 0  # chown : sans objet ici


if __name__ == "__main__":
    sys.exit(main())
