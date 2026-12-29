"""Chacun son tour — la file des traitements lourds, une seule pour toute l'API.

Rendre un PDF, décoder une photo, lire un classeur, écrire une archive : chacun occupe
un cœur ou des centaines de mégaoctets du Raspberry Pi. Rien n'en bornait le nombre
simultané. Ce module donne à chaque sorte de traitement un nombre de places ; au-delà,
on ATTEND son tour, et l'on n'est refusé que si la file elle-même est pleine.

## Une file en mémoire suffit

L'API tourne en UN processus (`start.sh`, un seul worker uvicorn). Le jour où elle en
aurait deux, chaque file compterait à part : 🔒 `test_tours.py` lit `start.sh`.

## Personne n'en bloque un autre

- **Le tour va à qui occupe le moins de places** dans la file, puis au plus ancien : une
  personne qui en demande dix ne fait pas attendre la suivante derrière les dix.
- **Une personne n'engage pas plus de `PAR_VISITEUR_MAX` demandes** à la fois, en cours
  ou en attente. La personne est le compte connecté (`nommer_le_compte`, posé par
  `auth/deps`), sinon son réseau.
- **Une demande qui attend tient sa connexion à la base** (quinze pour tout le site,
  `connexions_tenues`) : `ENGAGEES_MAX` les borne toutes ensemble, et en laisse au reste.

## Qui n'est jamais refusé

Une tâche planifiée, la relève des courriels, une tâche de fond — la réponse est déjà
partie —, et tout bloc `sans_refus()` : ils attendent le temps qu'il faut, à égalité de
tour avec les autres. Un refus y perdrait un envoi que personne ne redemanderait.
"""

from __future__ import annotations

import itertools
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

PDF = "pdf"
IMAGE = "image"
CLASSEUR = "classeur"
ARCHIVE = "archive"

#: Les places de chaque file. Mesures (29/12/2026, poste) : un rendu de PDF occupe un cœur
#: de 2 à 20 s ; une photo de 12 Mpx, 0,2 s et 170 Mo, et l'enfant qui la décode est plafonné
#: à 1,5 Go (`images.MEMOIRE_MAX_OCTETS`). Le Raspberry Pi a quatre cœurs : deux places par
#: file en laissent au reste du site. Un classeur se lit dans le process de l'API, et une
#: archive relit toute la base et tous les fichiers : un à la fois.
PLACES = {PDF: 2, IMAGE: 2, CLASSEUR: 1, ARCHIVE: 1}

#: Les demandes de tous les visiteurs, en cours ou en attente, toutes files réunies. Chacune
#: tient une connexion : huit sur quinze. Le site voit une dizaine de requêtes par MINUTE,
#: toutes routes réunies (`pdf_rendu`) : huit traitements lourds au même instant en sont loin.
ENGAGEES_MAX = 8

#: Au-delà de `ENGAGEES_MAX`, la PREMIÈRE demande de quelqu'un passe encore jusqu'ici : deux
#: personnes à leur part pleine n'en font refuser aucune autre. Cinq connexions restent au site.
PREMIERES_MAX = 10

#: Celles d'une même personne. Le site et les deux apps envoient leurs fichiers un par un.
PAR_VISITEUR_MAX = 4

#: L'attente d'un visiteur. Huit demandes devant deux places passent en moins de vingt
#: secondes ; au-delà de celle-ci, le navigateur ou Cloudflare (100 s) renoncerait.
ATTENTE_MAX_S = 45.0

#: Le refus, dans les deux langues au catalogue (`utils/messages_api.json`).
TROP_EN_MEME_TEMPS = "Trop de demandes en même temps : patientez une minute, puis réessayez."


@dataclass
class _Visiteur:
    """Qui demande, le temps d'une requête. `servi` : sa réponse est partie."""

    cle: str
    servi: bool = False


@dataclass(eq=False)
class _Demande:
    file: str
    cle: str | None  #: `None` : un traitement interne, jamais refusé
    rang: int
    en_cours: bool = False


@dataclass
class _Etat:
    """Les demandes engagées, toutes files réunies, sous une seule condition."""

    demandes: list[_Demande] = field(default_factory=list)
    change: threading.Condition = field(default_factory=threading.Condition)


_etat = _Etat()
_rangs = itertools.count()
_visiteur: ContextVar[_Visiteur | None] = ContextVar("visiteur", default=None)
_sans_refus: ContextVar[bool] = ContextVar("tours_sans_refus", default=False)


@contextmanager
def visite(reseau: str, send) -> Iterator[Callable]:
    """Le bloc d'une requête (`contexte.ResolutionCopropriete`) : ses traitements portent
    `reseau`. Rend le `send` qui note que la réponse est partie — ce qui suit est une tâche
    de fond."""
    visiteur = _Visiteur(cle=f"reseau:{reseau}")
    jeton = _visiteur.set(visiteur)

    async def envoyer(message) -> None:
        await send(message)
        if message.get("type") == "http.response.body" and not message.get("more_body"):
            visiteur.servi = True

    try:
        yield envoyer
    finally:
        _visiteur.reset(jeton)


def nommer_le_compte(copropriete: str, compte_id: int) -> None:
    """La requête est celle de ce compte : une famille derrière une même box compte alors par
    personne, et un compte garde sa part d'un réseau à l'autre."""
    if (visiteur := _visiteur.get()) is not None:
        visiteur.cle = f"compte:{copropriete}:{compte_id}"


@contextmanager
def sans_refus() -> Iterator[None]:
    """Le bloc attend son tour aussi longtemps qu'il faut : ce qu'il produit accompagne un
    geste déjà enregistré, et personne ne le redemanderait."""
    jeton = _sans_refus.set(True)
    try:
        yield
    finally:
        _sans_refus.reset(jeton)


def pour_un_visiteur() -> bool:
    """Le geste en cours est-il celui de quelqu'un qui attend une réponse, et non d'une tâche ?"""
    return _cle_courante() is not None


def _cle_courante() -> str | None:
    visiteur = _visiteur.get()
    if visiteur is None or visiteur.servi or _sans_refus.get():
        return None
    return visiteur.cle


def _refus():
    from fastapi import HTTPException  # différé : l'enfant de `process_isole` importe ce module

    return HTTPException(429, TROP_EN_MEME_TEMPS, headers={"Retry-After": "60"})


def _prochaine(file: str) -> _Demande | None:
    """PURE sur l'état : la demande dont c'est le tour, s'il reste une place."""
    miennes = [d for d in _etat.demandes if d.file == file]
    occupees = [d.cle for d in miennes if d.en_cours]
    en_attente = [d for d in miennes if not d.en_cours]
    if len(occupees) >= PLACES[file] or not en_attente:
        return None
    return min(en_attente, key=lambda d: (occupees.count(d.cle), d.rang))


def _engager(file: str, cle: str | None) -> _Demande:
    if cle is not None:
        engagees = [d.cle for d in _etat.demandes if d.cle is not None]
        siennes = engagees.count(cle)
        plafond = ENGAGEES_MAX if siennes else PREMIERES_MAX
        if len(engagees) >= plafond or siennes >= PAR_VISITEUR_MAX:
            raise _refus()
    demande = _Demande(file, cle, next(_rangs))
    _etat.demandes.append(demande)
    return demande


@contextmanager
def tour(file: str) -> Iterator[None]:
    """Attend une place de `file`, et la tient le temps du bloc — ou de la fonction décorée.

    Lève le refus 429 (`TROP_EN_MEME_TEMPS`) quand la file est pleine ou l'attente trop
    longue, pour un visiteur seulement. ⚠️ Elle bloque son fil : jamais depuis une coroutine
    (`run_in_threadpool`), et jamais un tour pris DANS un autre de la même file.
    """
    cle = _cle_courante()
    with _etat.change:
        demande = _engager(file, cle)
        fin = None if cle is None else time.monotonic() + ATTENTE_MAX_S
        try:
            while _prochaine(file) is not demande:
                reste = None if fin is None else fin - time.monotonic()
                if reste is not None and reste <= 0:
                    raise _refus()
                _etat.change.wait(reste)
            demande.en_cours = True
        except BaseException:
            _liberer(demande)
            raise
        #  S'il reste une place, le suivant n'attend pas la fin de celui-ci.
        _etat.change.notify_all()
    try:
        yield
    finally:
        with _etat.change:
            _liberer(demande)


def _liberer(demande: _Demande) -> None:
    _etat.demandes.remove(demande)
    _etat.change.notify_all()
