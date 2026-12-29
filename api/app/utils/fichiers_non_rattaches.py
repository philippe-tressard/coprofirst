"""Les fichiers envoyés que rien ne cite, au bout de trente jours — le relevé de la nuit.

Un fichier se téléverse AVANT l'objet qui le cite (`models/fichiers_recus`) : un formulaire
abandonné laisse le sien sur le disque, sans rien qui le montre. Ce module les relève chaque
nuit et **n'efface rien** : il en consigne la liste.

## Ce qui entre dans la liste

- l'envoi est **noté** dans `fichier_recu` — un fichier d'avant cette table n'y entre jamais ;
- il date de **plus de `AGE_JOURS` jours**. Aucun client ne garde un formulaire commencé : ni
  le site, ni les deux apps n'écrivent sur l'appareil l'adresse d'un fichier envoyé, et une
  session inactive se ferme bien avant (`refresh_token_expire_days`) ;
- **rien ne le désigne** : ni `photos.citations`, ni aucune valeur de la base.

## Comment une citation se reconnaît

Par le **préfixe unique** du nom stocké (`fichiers.nom_stocke`, 32 chiffres hexadécimaux), et
non par l'adresse : il se retrouve quelle que soit la façon dont elle est écrite — encodée dans
un texte riche, échappée dans un JSON, ou réduite au nom, comme le logo dans les réglages.
TOUTES les colonnes de texte de la base sont relues (`valeurs_de_la_base`) : une colonne neuve
est couverte d'elle-même. Celles qui citent un fichier sans être connues (`colonne_connue`) sont
nommées au relevé, et 🔒 le test refuse un nom de colonne qui en a l'air sans être déclaré.

## Au moindre doute, rien

Une valeur illisible, une table non lue, une erreur : le relevé se dit `inconnu` et sa liste est
VIDE. Un nom sans préfixe reconnu n'entre pas dans la liste ; il est compté.

## Où la liste se lit

Au journal de sécurité du nœud actif, une ligne par passage : pour chaque fichier, l'identifiant
de sa ligne, son jour d'envoi, son type et sa taille — ni son nom, ni qui l'a envoyé.
🔒 `test_fichiers_non_rattaches.py`.
"""

from __future__ import annotations

import re
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import PurePosixPath

from sqlmodel import Session, select

from app.models.fichiers_recus import FichierRecu
from app.utils import horloge
from app.utils.fichiers_sans_porteur import dossier
from app.utils.journal_securite import journaliser_securite
from app.utils.photos import (
    COLONNES_D_UNE_ADRESSE,
    COLONNES_D_UNE_CLE,
    COLONNES_DE_FICHIERS,
    citations,
)
from app.utils.stockage import stockage
from app.utils.valeurs_de_la_base import valeurs

#: L'âge d'un envoi, en jours, avant d'entrer dans la liste (accord de Philippe, 29/12/2026).
AGE_JOURS = 30

#: Les fichiers nommés dans une ligne de journal ; au-delà, leur nombre. La résidence en compte
#: une vingtaine, toute son histoire réunie (29/12/2026).
LISTE_MAX = 200

#: Le préfixe unique d'un nom stocké, en tête du nom.
_PREFIXE = re.compile(r"[0-9a-f]{32}(?=_)")
#: Le même, n'importe où dans une valeur — chevauchements compris : dans `%2F3a…`, le `f` de
#: l'encodage est lui aussi un chiffre hexadécimal, et décalerait une lecture simple.
_PARTOUT = re.compile(r"(?=([0-9a-f]{32}))")

#: Les textes et réglages où l'adresse d'un fichier peut se trouver, hors des colonnes prévues.
AUTRES_COLONNES = frozenset({"config_site.valeur"})


@dataclass(frozen=True)
class NonRattache:
    id: int
    envoye_le: datetime
    nature: str  #: son dossier et son extension
    octets: int
    cle: str = field(repr=False)  #: jamais au journal : elle porte le nom du fichier envoyé

    def __str__(self) -> str:
        return f"{self.id}:{self.envoye_le:%Y-%m-%d}:{self.nature}:{self.octets}"


@dataclass
class Releve:
    etat: str = "complet"
    motif: str = ""
    envois: int = 0
    cites: int = 0
    sans_fichier: int = 0
    sans_prefixe: int = 0
    colonnes_inconnues: set[str] = field(default_factory=set)
    fichiers: list[NonRattache] = field(default_factory=list)


def colonne_connue(table: str, colonne: str) -> bool:
    return (
        colonne in (*COLONNES_DE_FICHIERS, *COLONNES_D_UNE_ADRESSE, *COLONNES_D_UNE_CLE)
        or f"{table}.{colonne}" in AUTRES_COLONNES
    )


def prefixe(cle: str) -> str | None:
    """Le préfixe unique d'une clé, ou `None` si son nom n'en porte pas."""
    trouve = _PREFIXE.match(PurePosixPath(cle).name)
    return trouve.group() if trouve else None


def _cites(session: Session, prefixes: set[str]) -> dict[str, set[str]]:
    """Ceux des `prefixes` qu'une valeur de la base porte, et les colonnes qui le font —
    `fichier_recu` mise à part, qui note l'envoi et ne cite pas."""
    trouves: dict[str, set[str]] = {}
    for table, colonne, valeur in valeurs(
        session, lambda _colonne, texte: texte.regexp_match("[0-9a-f]{32}", flags="i")
    ):
        if table == FichierRecu.__tablename__:
            continue
        for lu in _PARTOUT.findall(valeur.lower()):
            if lu in prefixes:
                trouves.setdefault(lu, set()).add(f"{table}.{colonne}")
    return trouves


def relever(session: Session, maintenant: datetime | None = None) -> Releve:
    """Les fichiers envoyés depuis plus de `AGE_JOURS` jours que rien ne cite. N'efface rien.

    Les citations se lisent APRÈS les envois : un objet créé entre les deux protège le sien."""
    limite = (maintenant or horloge.maintenant()) - timedelta(days=AGE_JOURS)
    envois = session.exec(
        select(FichierRecu).where(FichierRecu.cree_le < limite).order_by(FichierRecu.id)
    ).all()
    releve = Releve(envois=len(envois))
    par_prefixe = {p: e for e in envois if (p := prefixe(e.cle))}
    releve.sans_prefixe = len(envois) - len(par_prefixe)
    citees, illisibles = citations(session)
    if illisibles:
        return Releve(etat="inconnu", motif=f"{illisibles} valeur(s) illisible(s)")
    trouves = _cites(session, set(par_prefixe))
    st = stockage()
    for p, envoi in par_prefixe.items():
        if p in trouves or envoi.cle in citees:
            releve.cites += 1
            releve.colonnes_inconnues |= {
                c for c in trouves.get(p, ()) if not colonne_connue(*c.split(".", 1))
            }
        elif not st.existe(envoi.cle):
            releve.sans_fichier += 1
        else:
            extension = PurePosixPath(envoi.cle).suffix.lstrip(".").lower() or "?"
            releve.fichiers.append(
                NonRattache(
                    id=envoi.id,
                    envoye_le=envoi.cree_le,
                    nature=f"{dossier(envoi.cle)}/{extension}",
                    octets=st.chemin(envoi.cle).stat().st_size,
                    cle=envoi.cle,
                )
            )
    return releve


def en_clair(r: Releve) -> str:
    if r.etat != "complet":
        return f"à blanc : INCONNU ({r.motif}), aucune liste"
    texte = (
        f"à blanc : {len(r.fichiers)} fichier(s) non rattaché(s), "
        f"{sum(f.octets for f in r.fichiers)} octet(s), sur {r.envois} envoi(s) de plus de "
        f"{AGE_JOURS} jours ; {r.cites} cité(s), {r.sans_fichier} sans fichier, "
        f"{r.sans_prefixe} sans préfixe"
    )
    if r.colonnes_inconnues:
        texte += f" ; colonnes non déclarées : {', '.join(sorted(r.colonnes_inconnues))}"
    if r.fichiers:
        texte += " ; id:envoi:type:octets " + " ".join(map(str, r.fichiers[:LISTE_MAX]))
    if (reste := len(r.fichiers) - LISTE_MAX) > 0:
        texte += f" … et {reste} autre(s)"
    return texte


def relever_chaque_nuit(session: Session | None = None) -> Releve:
    """La tâche permanente. ⚠️ Ne lève jamais ; une erreur se dit INCONNU, sans liste."""
    from app import contexte

    try:
        with nullcontext(session) if session else contexte.nouvelle_session() as s:
            releve = relever(s)
    except Exception as exc:  # noqa: BLE001 — une lecture qui échoue ne conclut rien
        #  Le TYPE seul : le message d'une erreur de fichier porte un chemin, donc un nom.
        releve = Releve(etat="inconnu", motif=type(exc).__name__)
    journaliser_securite("fichiers_non_rattaches", detail=en_clair(releve))
    return releve


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 05:20 — loin de la bascule (02:00) et après les purges
    de 04:30 à 05:00 —, pour chaque copropriété. L'API ne tourne que sur le nœud actif."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(relever_chaque_nuit, "fichiers_non_rattaches"),
        "cron",
        hour=5,
        minute=20,
        id="fichiers_non_rattaches",
    )


__all__ = [
    "AGE_JOURS",
    "AUTRES_COLONNES",
    "LISTE_MAX",
    "NonRattache",
    "Releve",
    "colonne_connue",
    "en_clair",
    "enregistrer",
    "prefixe",
    "relever",
    "relever_chaque_nuit",
]
