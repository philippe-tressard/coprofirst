"""Un fichier qu'un geste cesse de citer part — s'il n'est plus cité nulle part (#3832).

## Le défaut

La suppression d'un compte effaçait ses fichiers (#3805), mais quatre gestes
ordinaires laissaient le leur sur le disque, sans plus aucune ligne qui le cite :
remplacer sa photo de profil, retirer une photo d'une petite annonce, supprimer une
annonce — et la politique de confidentialité promet qu'une donnée sans usage part.

## La règle, écrite une fois

Le geste nomme les adresses qu'il vient de lâcher (`effacer_apres_validation`). Elles
attendent la validation de la transaction (`utils/apres_validation`) : un `rollback`
les garde. Après elle, une NOUVELLE lecture de la base dit lesquelles sont encore
citées ailleurs (`photos.citations`) — une affaire qui a repris la même photo, une
affiche — et seules les autres partent. Une valeur illisible en base suspend tout
effacement : ce qu'elle cite, on ne le sait pas.

Un fichier qui résiste ne fait pas échouer le geste, déjà validé : il se journalise
par son DOSSIER seulement — la clé d'une photo de profil porte le nom du fichier
envoyé, souvent celui de la personne.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path

from sqlmodel import Session

from app.utils.apres_validation import retenir
from app.utils.photos import citations
from app.utils.stockage import cle_de_url, stockage

logger = logging.getLogger(__name__)

#: Dans `session.info` : les clés lâchées par la transaction en cours.
_LACHEES = "fichiers_laches"


def effacer_apres_validation(session: Session, urls: Iterable[str | None]) -> None:
    """Les fichiers de `urls` partiront après le prochain `commit` de `session`, sauf
    ceux qu'une ligne cite encore à cet instant. Une adresse étrangère est ignorée."""
    cles = {c for u in urls if (c := cle_de_url(u))}
    if cles:
        moteur = session.get_bind()
        retenir(session, _LACHEES, set, lambda lachees: _effacer(moteur, lachees)).update(cles)


def dossier(cle: str) -> str:
    """Ce qu'un journal peut dire d'une clé : son dossier, jamais le nom du fichier — et
    « (racine) » pour un fichier posé à la racine du volume, dont la clé EST le nom (#3878)."""
    return cle.split("/", 1)[0] if "/" in cle else "(racine)"


def fichiers_du_volume(
    racine: Path, dossiers: Iterable[str] = ("",)
) -> Iterator[tuple[str, Path, datetime]]:
    """Chaque fichier sous `racine` — ou sous ses `dossiers` — : sa clé, son chemin, et sa
    date d'écriture en UTC naïf, la forme des dates de la base. Un lien symbolique est
    sauté : il mènerait hors du volume. Le rattrapage de #3832 et le rejeu des
    effacements (#3878) le parcourent ainsi."""
    for nom in dossiers:
        if not (racine / nom).is_dir():
            continue
        for chemin in sorted((racine / nom).rglob("*")):
            if chemin.is_symlink() or not chemin.is_file():
                continue
            ecrit = datetime.fromtimestamp(chemin.stat().st_mtime, timezone.utc)
            yield chemin.relative_to(racine).as_posix(), chemin, ecrit.replace(tzinfo=None)


def _effacer(moteur, cles: set[str]) -> None:
    """Après la validation, sur une session neuve : la transaction validée ne lit plus.

    Ne lève jamais : le geste est déjà validé, et une exception sortirait de son `commit`
    — une réponse 500 pour un geste fait, et les autres actions retenues jamais parties."""
    try:
        with Session(moteur) as s:
            citees, illisibles = citations(s)
    except Exception as exc:  # noqa: BLE001 — base illisible : on garde tout, on le dit
        logger.warning("%d fichier(s) lâché(s) gardé(s) : %s", len(cles), type(exc).__name__)
        return
    if illisibles:
        logger.warning(
            "%d fichier(s) lâché(s) gardé(s) : %d valeur(s) illisible(s) en base",
            len(cles),
            illisibles,
        )
        return
    st = stockage()
    for cle in sorted(cles - citees):
        try:
            st.supprimer(cle)
        except Exception as exc:  # noqa: BLE001 — le geste est validé ; le fichier se signale
            logger.warning("Fichier lâché non effacé (%s/) : %s", dossier(cle), type(exc).__name__)


__all__ = ["dossier", "effacer_apres_validation", "fichiers_du_volume"]
