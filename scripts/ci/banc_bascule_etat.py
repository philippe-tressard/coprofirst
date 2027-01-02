"""L'état des deux nœuds simulés du banc de la bascule (`banc_bascule.py`, #4468).

Un fichier JSON par banc, lu et réécrit sous verrou. Après chaque geste, l'invariant est
jugé : deux bases PRIMAIRES en marche en même temps s'écrivent dans `violations`.
L'horloge est virtuelle : `passer` l'avance, sans attendre.
"""

from __future__ import annotations

import fcntl
import json
import os
import pathlib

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
