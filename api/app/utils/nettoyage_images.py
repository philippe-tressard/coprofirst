"""Retirer les métadonnées des images stockées AVANT la v4.36.0 — à blanc par défaut.

Depuis cette version, une image versée comme document ne garde que ce qui l'affiche ; celles
d'avant sont restées telles que reçues. `commentaires_photos` les compte. Cette commande leur
applique le **même retrait**, sans réencodage (`images_metadonnees.nettoyer`).

Il se lance DANS le processus de l'API — un interpréteur entré dans le conteneur n'ouvre pas la
base d'une application qui sert (`standards/06` §1) : `POST /admin/maintenance/images`
(administrateur de la copropriété) répond aussitôt et travaille en arrière-plan, une image à la
fois ; `GET` sur le même chemin dit où il en est. À blanc, il juge tout le volume, ou les dossiers
nommés (`?dossiers=prive`), et n'écrit rien. `?appliquer=true` exige de **nommer** les dossiers, et ne se
demande que sur l'accord écrit de l'administrateur : ce qui part ne revient que d'une sauvegarde.
Un seul nettoyage à la fois. Le lancement et le compte sont au journal de sécurité ; après un
redémarrage, l'état se dit « inconnu » et une relance finit le travail.

## Le compte de la maintenance

`POST /admin/maintenance/compte-images` (clé de maintenance) : sans décoder ni rien écrire, donc
un MAXIMUM — le nettoyage garde en plus les images dont il ne peut pas vérifier l'affichage. Pour
le rapport de `maintenance.sh`, ou seul : `maintenance.sh --compte-images`.

## Ce qui protège une image

- **L'affichage est comparé** : l'image d'avant et celle d'après sont décodées, dans un enfant
  jetable (`images.meme_affichage`). Différentes, ou impossibles à décoder : le fichier est
  gardé tel quel, et compté.
- **Une sauvegarde récente** : sans une sauvegarde réussie depuis moins de
  `SAUVEGARDE_MAX_HEURES`, `appliquer` est refusé avant d'avoir rien lu.
- **L'écriture est d'un seul geste** (`stockage().remplacer`) : le fichier d'avant, ou celui
  d'après, jamais une moitié.

## Reprise

Une image propre ne se retouche pas : interrompu, le nettoyage se relance et finit. La taille
gardée en base se corrige **avant** le fichier — coupée entre les deux, l'image est encore à
nettoyer, et la relance remet les deux d'accord.

## L'autre nœud, et les sauvegardes

- Le volume du pair garde les fichiers d'avant jusqu'à la bascule de nuit, qui les recouvre. Un
  failover avant elle ferait servir, puis recopier, ceux d'avant : **recompter sur le nœud actif
  après la bascule**, et relancer tant que le compte n'est pas à zéro.
- Les sauvegardes déjà faites gardent les images d'avant jusqu'à leur rotation ; la copie hors
  site, jusqu'à la sienne. Restaurer l'une d'elles demande de relancer ce nettoyage.

Chaque passage laisse une ligne au journal de sécurité : des nombres, jamais un nom de fichier.
`partiel` est faux seulement pour un passage fini qui ne laisse rien d'illisible, de gardé, en
échec ou fermé. 🔒 `test_nettoyage_images.py`.
"""

from __future__ import annotations

import collections
import logging
import threading
import time
from collections.abc import Callable, Sequence
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app import contexte
from app.models.diagnostics import DiagnosticRapport
from app.models.documents import Document
from app.utils.backup import SauvegardeRequise, sauvegarde_recente
from app.utils.commentaires_photos import dossiers_illisibles, images_du_volume
from app.utils.fichiers_sans_porteur import dossier, fichiers_du_volume
from app.utils.images import meme_affichage
from app.utils.images_metadonnees import ImageNonLue, nettoyer
from app.utils.journal_securite import journaliser_securite
from app.utils.stockage import stockage

logger = logging.getLogger("hostachy.nettoyage_images")

#: Les lignes qui gardent la taille de leur fichier.
_PORTEURS_D_UNE_TAILLE = (Document, DiagnosticRapport)

_IMAGE, _ILLISIBLE, _ECHEC = "image(s)", "illisible(s)", "en échec"
_NETTOYEE, _A_NETTOYER, _PROPRE = "nettoyée(s)", "à nettoyer", "déjà propre(s)"
_NON_VERIFIABLE = "gardée(s), affichage non vérifiable"
_CHANGE = "gardée(s), affichage changé"
#: Ce qui laisse du travail, ou un doute.
_RESTES = (_ILLISIBLE, _NON_VERIFIABLE, _CHANGE, _ECHEC)
#: L'ordre dans lequel un compte se lit.
_ORDRE = (_IMAGE, _NETTOYEE, _A_NETTOYER, _PROPRE, *_RESTES)

#: Au-delà, le compte s'arrête : le script de maintenance attend la réponse 120 s (`lib-rapport.sh`).
DUREE_MAX_COMPTE_S = 90


def _noter_la_taille(session: Session, cle: str, taille: int) -> None:
    for modele in _PORTEURS_D_UNE_TAILLE:
        session.execute(
            update(modele).where(modele.fichier_cle == cle).values(taille_octets=taille)
        )
    session.commit()


def _remplacer(session: Session, cle: str, propre: bytes, taille_d_avant: int) -> str:
    """Écrit l'image propre, et la taille que la base en dit. Rend l'état obtenu."""
    _noter_la_taille(session, cle, len(propre))
    try:
        stockage().remplacer(cle, propre)
    except OSError:
        _noter_la_taille(session, cle, taille_d_avant)  # le fichier est resté celui d'avant
        return _ECHEC
    return _NETTOYEE


def _depouiller(octets: bytes | None) -> tuple[str, bytes]:
    """Sans décoder : illisible, déjà propre, ou à nettoyer — avec alors ses octets propres."""
    if octets is None:
        return _ILLISIBLE, b""
    try:
        propre = nettoyer(octets)
    except ImageNonLue:
        return _ILLISIBLE, b""
    if propre == octets:
        return _PROPRE, b""
    return _A_NETTOYER, propre


def _juger(octets: bytes | None) -> tuple[str, bytes]:
    """L'état d'une image, et ses octets propres quand elle est à nettoyer."""
    etat, propre = _depouiller(octets)
    if etat != _A_NETTOYER:
        return etat, propre
    meme = meme_affichage(octets, propre)
    if meme is None:
        return _NON_VERIFIABLE, b""
    return (_A_NETTOYER, propre) if meme else (_CHANGE, b"")


def compter_sans_decoder() -> dict:
    """Ce que le retrait toucherait AU PLUS : aucune image décodée, rien d'écrit.

    Un fichier à la fois. Passé `DUREE_MAX_COMPTE_S`, devant un dossier fermé, un parcours
    interrompu ou aucune image, il ne rend AUCUN total — les images lues et la cause : inconnu,
    jamais zéro."""
    fin = time.monotonic() + DUREE_MAX_COMPTE_S
    vues: collections.Counter = collections.Counter()
    cause = ""
    try:
        for _cle, octets in images_du_volume():
            if time.monotonic() >= fin:
                cause = "limite de durée atteinte"
                break
            vues[_depouiller(octets)[0]] += 1
        else:
            if dossiers_illisibles():
                cause = "un dossier est fermé"
            elif not vues:
                cause = "aucune image lue"
    except OSError as exc:  # le message porte un chemin : son type suffit
        logger.error("compte des images interrompu : %s", type(exc).__name__)
        cause = "parcours interrompu"
    comptes = {"images_lues": sum(vues.values())}
    if not cause:
        comptes["images_a_nettoyer_au_plus"] = vues[_A_NETTOYER]
        comptes["images_illisibles"] = vues[_ILLISIBLE]
    return {"comptes": comptes, "erreurs": [cause] if cause else []}


class DemandeRefusee(Exception):
    """Appliquer sans nommer de dossier, ou nommer un dossier que le volume n'a pas."""


class DejaEnCours(Exception):
    """Un nettoyage tourne : un second effacerait ses fichiers provisoires."""


#: Un seul processus sert l'API (`start.sh`) : un passage à la fois, toutes copropriétés.
_EN_COURS = threading.Lock()
#: Le dernier passage, par copropriété (`contexte.etat`). Perdu au redémarrage : le journal reste.
_ETAT = "nettoyage_images"


def _compte_rendu(statut: str, appliquer: bool | None = None, comptes: dict | None = None) -> dict:
    """Ce qui se lit : des nombres par dossier, jamais un nom de fichier."""
    comptes = comptes or {}
    total = sum(comptes.values(), collections.Counter())
    fermes = dossiers_illisibles() if statut == "terminé" else 0
    restes = any(total[etat] for etat in _RESTES)
    return {
        "statut": statut,
        "mode": None if appliquer is None else "appliqué" if appliquer else "à blanc",
        "dossiers": {nom: dict(n) for nom, n in sorted(comptes.items())},
        "total": dict(total),
        "dossiers_illisibles": fermes,
        #  Seul un passage fini, qui a vu des images et n'en laisse aucune, est complet.
        "partiel": statut != "terminé" or not total or bool(fermes) or restes,
    }


def etat_du_nettoyage() -> dict:
    """Le passage en cours, ou le dernier. « inconnu » depuis le démarrage : voir le journal."""
    return contexte.etat(_ETAT).get("dernier") or _compte_rendu("inconnu")


def lancer_le_nettoyage(
    session: Session,
    planifier: Callable[..., object],
    dossiers: Sequence[str] = (),
    *,
    appliquer: bool = False,
    acteur_id: int | None = None,
) -> dict:
    """Juge — et, si `appliquer`, nettoie — les images stockées, en arrière-plan.

    Le SEUL chemin : les refus tombent ici, avant de répondre ; le travail part par `planifier`."""
    dossiers = [d.rstrip("/") for d in dossiers]
    presents = {dossier(c) for c, _f, _e in fichiers_du_volume(stockage().racine)}
    if any(d not in presents for d in dossiers) or (appliquer and not dossiers):
        raise DemandeRefusee
    if appliquer and not sauvegarde_recente(session):
        raise SauvegardeRequise
    if not _EN_COURS.acquire(blocking=False):
        raise DejaEnCours
    try:
        en_cours = contexte.etat(_ETAT)["dernier"] = _compte_rendu("en cours", appliquer)
        #  Écrit dès le départ : un redémarrage en route ne laisserait sinon aucune trace.
        journaliser_securite("images_nettoyage_lance", acteur_id=acteur_id, detail=en_cours["mode"])
        planifier(_traiter, dossiers, appliquer, acteur_id)
    except BaseException:
        _EN_COURS.release()
        raise
    return en_cours


def _traiter(dossiers: list[str], appliquer: bool, acteur_id: int | None) -> None:
    """La tâche de fond, avec sa propre session : celle de la requête est fermée."""
    comptes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    statut = "interrompu"
    try:
        with contexte.nouvelle_session() as session:
            if appliquer:
                stockage().retirer_les_provisoires()
            #  Une image à la fois, décodée hors de ce processus : le nœud reste servi.
            for cle, octets in images_du_volume(dossiers):
                etat, propre = _juger(octets)
                if appliquer and propre:
                    etat = _remplacer(session, cle, propre, len(octets))
                comptes[dossier(cle)].update([_IMAGE, etat])
        statut = "terminé"
    except (OSError, SQLAlchemyError) as exc:  # le message porte un chemin : son type suffit
        logger.error("nettoyage des images interrompu : %s", type(exc).__name__)
    finally:
        try:
            rendu = contexte.etat(_ETAT)["dernier"] = _compte_rendu(statut, appliquer, comptes)
            #  Toujours écrit, même interrompu : la ligne date ce qui a été réécrit.
            journaliser_securite(
                "images_nettoyees",
                acteur_id=acteur_id,
                detail=f"{rendu['mode']}, {statut} : {_en_clair(collections.Counter(rendu['total']))}",
            )
        finally:
            _EN_COURS.release()


def _en_clair(n: collections.Counter) -> str:
    return ", ".join(f"{n[etat]} {etat}" for etat in _ORDRE if n[etat]) or "aucune image"
