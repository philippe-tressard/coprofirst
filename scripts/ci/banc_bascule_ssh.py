"""Le SSH d'un nœud à l'autre, tel que le banc de la bascule le simule (#4468).

`ssh` rejoue sur l'autre nœud la commande reçue, et `rsync` passe par lui. Un pair vivant
répond aux signaux de vie même quand sa commande dure ; un pair muet n'y répond plus.
"""

from __future__ import annotations

import os
import pathlib
import signal
import stat
import subprocess

from banc_bascule_etat import ADRESSES, BANC, CONTENEURS, NOEUD, VERROU, Etat, panne, passer


#: Ce qu'une connexion muette peut tenir (s) : au-delà, le site coupé attend pour rien.
SILENCE_ADMIS = 90


def options_ssh(args: list[str]) -> dict[str, str]:
    """Les `-o Nom=valeur` d'une commande ssh : comme le vrai client, la PREMIÈRE l'emporte."""
    lues: dict[str, str] = {}
    for avant, mot in zip(args, args[1:], strict=False):
        if avant == "-o" and "=" in mot:
            lues.setdefault(*mot.split("=", 1))
    return lues


def connexion_muette(e: dict, options: dict[str, str], commande: str) -> int | None:
    """Le pair ne répond plus, pas même aux signaux de vie. None : il répond.

    `muet` dit quand : `pendant` (un morceau de la commande), `depuis` (après quel geste),
    `reveil` (s, sinon jamais). La connexion en cours est perdue, sauf s'il `reprend`.
    Les signaux coupent au premier contrôle qui SUIT le nombre de silences admis."""
    m = e["pannes"].get("muet")
    if not m:
        return None
    en_cours = "muet_a" not in e
    if en_cours:
        if not e.get(m.get("depuis", "verrous")) or m["pendant"] not in commande:
            return None
        e["muet_a"], e["fige"] = e["horloge"], True
    eveil = e["muet_a"] + m.get("reveil", float("inf")) - e["horloge"]
    if eveil <= 0:
        return None
    limite = float(os.environ.get("BANC_DELAI", "inf"))
    if en_cours:
        #  300 : ce que Debian pose d'office sous `BatchMode=yes`, soit 20 minutes.
        signaux = int(options.get("ServerAliveInterval", 300))
        vie = signaux * (int(options.get("ServerAliveCountMax", 3)) + 1) or float("inf")
        tient = eveil if m.get("reprend") else float("inf")
    else:
        vie, tient = float(options["ConnectTimeout"]), eveil
    duree = min(vie, tient, limite)
    if duree > SILENCE_ADMIS and "BANC_DELAI" not in os.environ:
        e["defauts"].append(f"une connexion muette n'est pas coupée : « {commande[:50]} »")
    passer(e, duree if duree < float("inf") else 0)
    return None if duree == tient < float("inf") else 124 if limite < vie else 255


def rsync(args: list[str]) -> int:
    """Il passe par le SSH de son `-e` : coupé, il échoue, et rien ne s'installe."""
    with Etat() as e:
        commande = f"rsync {args[-1]}"
        if code := connexion_muette(e, options_ssh(args[args.index("-e") + 1].split()), commande):
            return code
        passer(e, duree_longue(e, commande))
        return int(panne(e, f"rsync-{NOEUD}"))


def duree_longue(e: dict, commande: str) -> float:
    """Une commande longue et sans sortie, chez un pair vivant."""
    return max((d for m, d in e["pannes"].get("longues", {}).items() if m in commande), default=0)


def attente_du_pair(e: dict, commande: str) -> tuple[int, bool]:
    """La COMMANDE qui se fige, ou qui dure, chez un pair qui répond encore aux signaux de
    vie : 124 quand la limite posée passe d'abord, et si la commande finit quand même chez
    lui (lente, oui ; figée, non). Le pair qui ne répond plus : `connexion_muette`.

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
    duree = float(duree_longue(e, commande))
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
    options = options_ssh(args)
    while args and args[0].startswith("-"):
        args = args[2:]
    cible = ADRESSES[args[0].split("@")[1]]
    commande = " ".join(args[1:])
    with Etat() as e:
        if e.get("partition") or panne(e, "ssh"):
            return 255
        if code := connexion_muette(e, options, commande):
            #  Une seule connexion est perdue en route : sa commande peut finir chez lui.
            finit = e["pannes"]["muet"].pop("finit", False)
        else:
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
