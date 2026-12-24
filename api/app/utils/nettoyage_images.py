"""Retirer les métadonnées des images stockées AVANT la v4.36.0 — à blanc par défaut.

Depuis cette version, une image versée comme document ne garde que ce qui l'affiche ; celles
d'avant sont restées telles que reçues. `commentaires_photos` les compte. Cette commande leur
applique le **même retrait**, sans réencodage (`images_metadonnees.nettoyer`).

```bash
docker compose exec -T -u app api python -m app.utils.nettoyage_images
docker compose exec -T -u app api python -m app.utils.nettoyage_images prive --appliquer
```

À blanc, elle juge tout le volume, ou les dossiers nommés, et n'écrit rien. `--appliquer` exige
de **nommer** les dossiers, et ne se lance que sur l'accord écrit de l'administrateur de la
copropriété : ce qui part ne revient que d'une sauvegarde.

## Ce qui protège une image

- **L'affichage est comparé** : l'image d'avant et celle d'après sont décodées, dans un enfant
  jetable (`images.meme_affichage`). Différentes, ou impossibles à décoder : le fichier est
  gardé tel quel, et compté.
- **Une sauvegarde récente** : sans une sauvegarde réussie depuis moins de
  `SAUVEGARDE_MAX_HEURES`, `--appliquer` refuse avant d'avoir rien lu.
- **L'écriture est d'un seul geste** (`stockage().remplacer`) : le fichier d'avant, ou celui
  d'après, jamais une moitié.

## Reprise

Une image propre ne se retouche pas : interrompue, la commande se relance et finit. La taille
gardée en base se corrige **avant** le fichier — coupée entre les deux, l'image est encore à
nettoyer, et la relance remet les deux d'accord.

## L'autre nœud, et les sauvegardes

- Le volume du pair garde les fichiers d'avant jusqu'à la bascule de nuit, qui les recouvre. Un
  failover avant elle ferait servir, puis recopier, ceux d'avant : **recompter sur le nœud actif
  après la bascule**, et relancer tant que le compte n'est pas à zéro.
- Les sauvegardes déjà faites gardent les images d'avant jusqu'à leur rotation ; la copie hors
  site, jusqu'à la sienne. Restaurer l'une d'elles demande de relancer cette commande.

Chaque passage laisse une ligne au journal de sécurité : des nombres, jamais un nom de fichier.
Code de sortie : 0 quand tout est propre ou nettoyé ; 1 quand il reste une image illisible,
gardée ou en échec ; 2 pour un usage refusé. 🔒 `test_nettoyage_images.py`.
"""

from __future__ import annotations

import collections
import sys
from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.models.diagnostics import DiagnosticRapport
from app.models.documents import Document
from app.utils import horloge
from app.utils.commentaires_photos import dossiers_illisibles, images_du_volume
from app.utils.fichiers_sans_porteur import dossier, fichiers_du_volume
from app.utils.images import meme_affichage
from app.utils.images_metadonnees import ImageNonLue, nettoyer
from app.utils.journal_securite import journaliser_securite
from app.utils.stockage import stockage

#: La sauvegarde est quotidienne : plus vieille, elle a manqué une nuit.
SAUVEGARDE_MAX_HEURES = 24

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


def sauvegarde_recente(session: Session) -> bool:
    from app.utils.backup import derniere_sauvegarde_reussie

    faite = derniere_sauvegarde_reussie(session)
    return faite is not None and horloge.maintenant() - faite < timedelta(
        hours=SAUVEGARDE_MAX_HEURES
    )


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


def _juger(octets: bytes | None) -> tuple[str, bytes]:
    """L'état d'une image, et ses octets propres quand elle est à nettoyer."""
    if octets is None:
        return _ILLISIBLE, b""
    try:
        propre = nettoyer(octets)
    except ImageNonLue:
        return _ILLISIBLE, b""
    if propre == octets:
        return _PROPRE, b""
    meme = meme_affichage(octets, propre)
    if meme is None:
        return _NON_VERIFIABLE, b""
    return (_A_NETTOYER, propre) if meme else (_CHANGE, b"")


def nettoyer_le_volume(
    session: Session, dossiers: Sequence[str] = (), *, appliquer: bool = False
) -> dict[str, collections.Counter]:
    """Juge — et, si `appliquer`, nettoie — les images stockées. Rend des nombres par dossier."""
    comptes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    if appliquer:
        stockage().retirer_les_provisoires()
    try:
        for cle, octets in images_du_volume(dossiers):
            etat, propre = _juger(octets)
            if appliquer and propre:
                etat = _remplacer(session, cle, propre, len(octets))
            comptes[dossier(cle)].update([_IMAGE, etat])
    finally:
        #  Toujours écrit, même interrompu : la ligne date ce qui a été réécrit.
        total = sum(comptes.values(), collections.Counter())
        journaliser_securite(
            "images_nettoyees",
            detail=f"{'appliqué' if appliquer else 'à blanc'} : {_en_clair(total)}",
        )
    return dict(comptes)


def _en_clair(n: collections.Counter) -> str:
    return ", ".join(f"{n[etat]} {etat}" for etat in _ORDRE if n[etat]) or "aucune image"


def _principal(arguments: list[str]) -> int:
    appliquer = "--appliquer" in arguments
    dossiers = [a.rstrip("/") for a in arguments if a != "--appliquer"]
    presents = {dossier(c) for c, _f, _e in fichiers_du_volume(stockage().racine)}
    if any(d not in presents for d in dossiers) or (appliquer and not dossiers):
        print(
            f"usage : python -m {__spec__.name} [dossier …] [--appliquer]\n"
            "Un dossier se nomme comme dans le compte, « (racine) » compris ; --appliquer exige d'en nommer.",
            file=sys.stderr,
        )
        return 2
    from app import contexte

    with contexte.nouvelle_session() as session:
        if appliquer and not sauvegarde_recente(session):
            print(
                f"REFUS : aucune sauvegarde réussie depuis {SAUVEGARDE_MAX_HEURES} h. "
                "En lancer une, puis relancer.",
                file=sys.stderr,
            )
            return 2
        try:
            comptes = nettoyer_le_volume(session, dossiers, appliquer=appliquer)
        except (OSError, SQLAlchemyError) as exc:  # le message porte la clé : son type suffit
            print(f"INTERROMPU ({type(exc).__name__}) : à relancer.", file=sys.stderr)
            return 1
    total = sum(comptes.values(), collections.Counter())
    if not total:
        print("INCONNU : aucune image lue.", file=sys.stderr)
        return 1
    print("Appliqué." if appliquer else "À blanc : rien n'est écrit.")
    for nom, n in [*sorted(comptes.items()), ("TOTAL", total)]:
        print(f"{nom} : {_en_clair(n)}")
    fermes = dossiers_illisibles()
    if fermes or any(total[etat] for etat in _RESTES):
        print(f"PARTIEL : des images restent, {fermes} dossier(s) fermé(s).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    from app.utils import commande

    sys.exit(commande.lancer(_principal))
