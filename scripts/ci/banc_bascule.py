#!/usr/bin/env python3
"""Banc de la bascule : `bascule.sh` et ses modules EXÉCUTÉS sur deux nœuds simulés (#4468).

Le 01/01/2027, une commande passée par `run` a échoué en phase 6 : le piège `trap … ERR`
n'est pas hérité dans une fonction sans `errtrace`, le retour arrière ne s'est pas joué et
le site est resté coupé douze minutes. Les fonctions de décision étaient justes et testées ;
c'est leur ENCHAÎNEMENT que rien n'exerçait. Ici, le vrai script tourne de bout en bout,
une panne posée à la fois, et l'on juge l'état où il laisse les deux nœuds.

Tenu dans chaque cas, quel que soit l'incident : jamais deux primaires en marche, jamais un
`docker compose` sans liste de services, le verrou rendu sur les deux nœuds.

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
from dataclasses import dataclass, field

ICI = pathlib.Path(__file__).resolve()
APPLICATIFS = ["api", "front", "caddy", "whatsapp-bridge"]
COMMANDES = (
    "ssh docker systemctl curl date sleep getent python3 hostname sudo timeout stat df git "
    "rsync chown chmod"
).split()
#: Les seules constantes du script raccourcies : sa racine, et l'attente de l'API (150 s réelles).
RACINE_ECRITE = "REPO=/opt/5hostachy"
ATTENTE_ECRITE = re.compile(r"^HEALTH_TIMEOUT=\d+", re.M)


@dataclass
class Cas:
    """Une panne posée, et l'état attendu après le script (rpi1 était l'actif)."""

    nom: str
    pannes: dict = field(default_factory=dict)
    resolution: dict = field(default_factory=lambda: {"rpi1": 0.02, "rpi2": 0.02})
    limite: str = "15s"
    args: tuple = ()
    sert: str | None = "rpi1"  # le nœud qui répond au public à la fin ; None : aucun
    code: int = 1
    joignable: bool = True  # le pair répond-il encore à la fin ?
    #: Ce que dit le `.active` de (rpi1, rpi2) à la fin ; None : celui qui sert, des deux côtés.
    actifs: tuple | None = None
    publics: tuple | None = None  # les nœuds dont le .env a l'origine publique ; None : qui sert
    reste: tuple = ()  # ce que la panne laisse tourner sans servir, et que le script doit DIRE
    un_instant: bool = False  # deux primaires, le temps que le script le voie et arrête le pair
    noyau: str = "exit 0"  # ce que fait noyau-standby.sh, en tout dernier
    coupure: bool = True  # le tunnel de l'actif a-t-il été arrêté ?
    dit: tuple = ()  # motifs attendus au journal
    tait: tuple = ()  # motifs refusés au journal
    courriel: str | None = None  # motif attendu dans un courriel ; None : aucun courriel


ANNULEE = "BASCULE ANNULÉE"
CAS = [
    Cas("sans panne, le pair prend la main", sert="rpi2", code=0, dit=("Bascule terminée",)),
    Cas(
        "l'API du pair met trois sondes à répondre : aucun retour arrière",
        pannes={"api-rpi2": 3},
        sert="rpi2",
        code=0,
        tait=("ÉCHEC en phase",),
    ),
    Cas(
        "01/01/2027 : le tunnel du pair ne démarre pas",
        pannes={"tunnel-rpi2": True},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="reconstruire-replique.sh --oui",
    ),
    Cas(
        "le tunnel du pair démarre au troisième essai : la bascule aboutit",
        pannes={"tunnel-rpi2": 2},
        sert="rpi2",
        code=0,
        tait=("ÉCHEC en phase",),
    ),
    Cas(
        "l'arrêt de l'application locale échoue (phase 2, par `run`)",
        pannes={"compose-stop-rpi1": 1},
        dit=("ÉCHEC en phase 2", ANNULEE),
        courriel="phase 2",
    ),
    Cas(
        "l'arrêt du primaire local échoue : le pair n'est pas promu (phase 3)",
        pannes={"compose-stop-base-rpi1": True},
        dit=("ÉCHEC en phase 3", ANNULEE),
        courriel="phase 3",
    ),
    Cas(
        "la promotion échoue",
        pannes={"promotion": True},
        dit=("ÉCHEC en phase 4", ANNULEE),
        courriel="phase 4",
    ),
    Cas(
        "les conteneurs du pair ne démarrent pas (phase 5, par `run`)",
        pannes={"compose-up-rpi2": True},
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="phase 5",
    ),
    Cas(
        "l'API du pair ne répond jamais",
        pannes={"api-rpi2": True},
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="phase 5",
    ),
    Cas(
        "l'URL publique ne répond jamais",
        pannes={"url-publique": True},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="phase 6",
    ),
    Cas(
        "le tunnel local met trois essais à repartir au retour arrière",
        pannes={"tunnel-rpi2": True, "tunnel-rpi1": 3},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="phase 6",
    ),
    Cas(
        "aucun tunnel ne démarre : le retour arrière le DIT",
        pannes={"tunnel-rpi2": True, "tunnel-rpi1": True},
        sert=None,
        actifs=("rpi1", "rpi1"),
        publics=("rpi1",),
        dit=("ÉCHEC en phase 6", "tunnel de rpi1 n'a pas démarré"),
        tait=("maintenu/relancé",),
        courriel="SITE COUPÉ",
    ),
    Cas(
        "le pair devient injoignable après sa promotion : la base locale ne repart pas",
        pannes={"ssh-apres-promotion": True},
        sert=None,
        actifs=("rpi2", "rpi1"),
        publics=("rpi1",),
        joignable=False,
        dit=("Base locale NON relancée", ".active de ce nœud → rpi2"),
        tait=("rpi1 reste actif",),
        courriel="SITE COUPÉ",
    ),
    Cas(
        "le SSH vers le pair hoquette pendant l'isolement : il se reprend",
        pannes={"ssh-apres-promotion": 4},
        dit=("ÉCHEC en phase 4", "essai 1 sur 3", ANNULEE),
        courriel="phase 4",
    ),
    Cas(
        "le pair est injoignable au retour arrière, rien n'est promu : cela se dit",
        pannes={"ssh-apres-coupure": True},
        joignable=False,
        dit=("BASCULE ANNULÉE", "n'est pas constaté à l'arrêt"),
        tait=("rpi1 sert de nouveau",),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "l'arrêt du tunnel du pair est refusé deux fois : il se reprend",
        pannes={"url-publique": True, "tunnel-stop-rpi2": 2},
        dit=("NON confirmé", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "l'arrêt du tunnel du pair est toujours refusé : deux tunnels, et cela se dit",
        pannes={"url-publique": True, "tunnel-stop-rpi2": True},
        reste=("tunnel rpi2",),
        dit=("NON confirmé", "n'est pas constaté à l'arrêt"),
        tait=("rpi1 sert de nouveau", "tunnel et application arrêtés"),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "SSH rompu en phase 5, la commande distante finit après l'isolement",
        pannes={"orpheline-conteneurs": 1},
        un_instant=True,
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "SSH rompu en phase 6, la boucle distante relance le tunnel du pair",
        pannes={"orpheline-tunnel": 1},
        dit=("ÉCHEC en phase 6", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "la promotion aboutit en retard, sur une base dont l'arrêt était refusé",
        pannes={"promotion-tardive": True, "compose-stop-base-rpi2": 3},
        un_instant=True,
        dit=("ÉCHEC en phase 4", ANNULEE),
        courriel="rpi1 sert de nouveau",
    ),
    Cas(
        "la promotion échoue net, l'arrêt du pair est refusé : le site revient, et cela se dit",
        pannes={"promotion": True, "compose-stop-base-rpi2": True},
        dit=("ÉCHEC en phase 4", "n'est pas constaté à l'arrêt"),
        courriel="n'est pas constaté à l'arrêt",
    ),
    Cas(
        "un signal arrête le script pendant la phase 5 : le retour arrière se joue",
        pannes={"signal-rpi2": 1},
        dit=("ÉCHEC en phase 5", ANNULEE),
        courriel="phase 5",
    ),
    Cas(
        "la phase 7 échoue dès son premier geste : ce nœud ne se croit plus actif",
        pannes={"chmod-rpi1": True},
        sert="rpi2",
        actifs=("rpi2", "rpi1"),
        publics=("rpi1", "rpi2"),
        dit=("ÉCHEC en phase 7",),
        courriel="sa fin a échoué",
    ),
    Cas(
        "le nouveau standby redémarre pour son noyau : ce n'est pas un échec",
        noyau='kill -TERM "$PPID"; sleep 1',
        sert="rpi2",
        code=143,
        dit=("Bascule terminée",),
        tait=("ÉCHEC",),
    ),
    Cas(
        "la réplique du pair ne reçoit pas le journal : rien n'est coupé",
        pannes={"replique-muette": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="réplique",
    ),
    Cas(
        "le pair résout les noms du tunnel en 5 s : rien n'est coupé",
        resolution={"rpi1": 0.02, "rpi2": 5.0},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="rpi2",
    ),
    Cas(
        "ce nœud résout les noms en 5 s : le retour arrière n'aurait pas de tunnel",
        resolution={"rpi1": 5.0, "rpi2": 0.02},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="rpi1",
    ),
    Cas(
        "le pair ne résout pas les noms du tunnel : rien n'est coupé",
        pannes={"noms-rpi2": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="rpi2",
    ),
    Cas(
        "le jugement meurt sans rien écrire : rien n'est coupé",
        pannes={"jugement-tue": True},
        coupure=False,
        dit=("AVANT la coupure",),
        courriel="sans réponse",
    ),
    Cas(
        "une limite de démarrage plus longue admet une résolution lente",
        resolution={"rpi1": 5.0, "rpi2": 5.0},
        limite="1min 30s",
        sert="rpi2",
        code=0,
    ),
    Cas(
        "--dry-run ne touche à rien, même quand la réplique est muette",
        pannes={"replique-muette": True},
        args=("--dry-run",),
        coupure=False,
    ),
    Cas("--dry-run ne touche à rien", args=("--dry-run",), coupure=False, code=0),
]


def table_des_noeuds(racine: pathlib.Path) -> list[list[str]]:
    """La table hôte ⇄ rôle ⇄ adresse de `lib-role.sh`, jamais recopiée (#3467)."""
    trouvee = re.search(
        r'^ROLE_TABLE="([^"]+)"', (racine / "scripts/lib/lib-role.sh").read_text(), re.M
    )
    assert trouvee, "ROLE_TABLE introuvable dans lib-role.sh"
    return [ligne.split(":") for ligne in trouvee.group(1).split()]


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
            f"#!{sys.executable}\n" + (ICI.parent / "banc_bascule_noeud.py").read_text()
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
                    "violations": [],
                }
            )
        )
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
            timeout=180,
        )
        return _ecarts(cas, banc, r)


def _ecarts(cas: Cas, banc: pathlib.Path, r: subprocess.CompletedProcess) -> list[str]:
    etat = json.loads((banc / "etat.json").read_text())
    gestes = (banc / "gestes").read_text()
    courriels = (banc / "courriels").read_text()
    journal = r.stdout + r.stderr
    ecarts = [] if cas.un_instant else sorted(set(etat["violations"]))
    if cas.un_instant and not etat["violations"]:
        ecarts.append("la panne posée n'a pas produit deux primaires : le cas n'éprouve rien")
    if r.returncode != cas.code:
        ecarts.append(f"code {r.returncode}, attendu {cas.code}")
    if "INTERDIT" in gestes:
        ecarts.append("un `docker compose` sans liste de services")
    if ("rpi1 tunnel stop" in gestes) != cas.coupure:
        ecarts.append("le site a été coupé" if not cas.coupure else "le tunnel n'a pas été arrêté")
    if not cas.coupure and gestes:
        ecarts.append(f"des gestes alors que rien ne devait bouger : {gestes.split(chr(10))[:3]}")
    for n in ("rpi1", "rpi2"):
        if (banc / n / ".bascule-lock").exists() and (cas.joignable or n == "rpi1"):
            ecarts.append(f"le verrou reste posé sur {n}")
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
    if ecarts and os.environ.get("BANC_BAVARD"):
        ecarts.append("\n" + journal + "\n--gestes\n" + gestes + "\n--courriels\n" + courriels)
    return ecarts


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
    print("== banc de la bascule : TOUS OK ==" if not echec else f"== {echec} ÉCHEC(S) ==")
    return 1 if echec else 0


if __name__ == "__main__":
    sys.exit(main())
