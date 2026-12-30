"""Un fichier effacé sur le nœud qui sert part aussi de l'autre (#3878).

## Le fait

La base est répliquée en flux vers le pair ; le volume `uploads` ne l'est pas. La
bascule de 02:00 le copie de l'actif vers le pair par un AJOUT sans retrait
(`scripts/lib/lib-volumes.sh`, « Un ajout, jamais une purge » : une copie qui vide la
destination effacerait le volume du pair sur une source vide), et le failover ne copie
rien. Un fichier que l'application effaçait sur l'actif — la photo d'un compte supprimé
(#3805), une photo remplacée ou retirée (#3832) — restait donc sur le pair, et revenait
quand celui-ci prenait la main : l'effacement promis par la politique de
confidentialité n'était tenu que sur un nœud.

## La règle

- Tout effacement passe par `stockage().supprimer`, qui **note** l'empreinte de la clé
  dans la base (`fichier_efface`) AVANT d'effacer — l'empreinte, jamais la clé : celle
  d'une photo de profil porte le nom du fichier envoyé, souvent celui de la personne.
  La note voyage avec la base, failover compris. La ligne `fichier_recu`, qui garde la
  clé en clair, part APRÈS le fichier : un disque qui refuse la laisse, et lui avec.
- Le nœud qui prend la main **rejoue** les notes sur SON volume, une minute après le
  démarrage de l'API (`ID_TACHE`, `TACHES_PERMANENTES`). Il n'efface un fichier que si
  son empreinte est notée, qu'aucune valeur de la base ne le cite plus
  (`photos.citations`), et qu'il n'a pas été réécrit depuis son effacement (sa date
  d'écriture, que `cp -a` conserve, n'est pas postérieure à `efface_le`). Une valeur
  illisible en base suspend tout effacement.
- **Armement** : tant que `REJEU_EFFACEMENTS` n'est pas vrai dans le `.env` du nœud, le
  rejeu COMPTE et n'efface rien — un effacement sans personne pour le regarder ne
  s'arme que sur l'accord écrit de l'administrateur (#3878).
- Chaque passage laisse une ligne au journal de sécurité : des nombres par dossier,
  jamais une clé.

## La borne

Le fichier reste sur le disque du pair jusqu'à ce que celui-ci serve — la bascule de
nuit : au plus un jour —, et dans les sauvegardes jusqu'à leur rotation, ce que la
politique dit (`seed/contenus_legaux_sauvegardes`). 🔒 `test_effacements_rejoues.py`.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from sqlmodel import Session, delete, select

from app.models.fichiers_recus import FichierEfface, FichierRecu
from app.utils import horloge
from app.utils.fichiers_sans_porteur import dossier, fichiers_du_volume
from app.utils.photos import citations

logger = logging.getLogger(__name__)

#: L'identifiant de la tâche permanente (`TACHES_PERMANENTES`) et de sa ligne au journal —
#: écrit en littéral aux appels : les deux relevés (`test_taches_planifiees_declarees`,
#: `test_journal_securite`) lisent le code.
ID_TACHE = "effacements_rejoues"

#: Le rejeu attend que l'API ait démarré : il lit la base et parcourt le volume.
DELAI_SECONDES = 60


def empreinte(cle: str) -> str:
    """Ce que la base garde d'une clé effacée : son SHA-256, qui ne se lit pas en nom."""
    from app.utils.stockage import cle_valide  # stockage → effacements à l'appel, jamais l'inverse

    return hashlib.sha256(cle_valide(cle).encode()).hexdigest()


def noter_effacement(cle: str) -> None:
    """Note, AVANT l'effacement, que la clé part — dans une transaction à elle.

    Ne lève jamais : l'effacement local se fait quand même, et l'échec se dit — le pair
    gardera ce fichier jusqu'à un rattrapage."""
    from app import contexte

    try:
        e = empreinte(cle)
        with contexte.nouvelle_session() as s:
            note = s.exec(select(FichierEfface).where(FichierEfface.empreinte == e)).first()
            note = note or FichierEfface(empreinte=e)
            note.efface_le = horloge.maintenant()
            s.add(note)
            s.commit()
    except Exception as exc:  # noqa: BLE001 — l'effacement local ne dépend pas de la note
        logger.warning(
            "Effacement non noté (%s/), le pair gardera le fichier : %s",
            dossier(cle),
            type(exc).__name__,
        )


def oublier_l_envoi(cle: str) -> None:
    """Retire, APRÈS l'effacement, la ligne `fichier_recu` qui gardait la clé en clair
    (#3888) : elle porte souvent le nom du fichier envoyé, et ne dit plus rien d'un fichier
    parti. Après, jamais avant : un fichier que le disque refuse d'effacer garde la sienne,
    par quoi on le retrouve (`fichiers_non_rattaches`).

    Ne lève jamais : le fichier est parti, et une ligne restée se compte « sans fichier »."""
    from app import contexte

    try:
        from app.utils.stockage import cle_valide

        with contexte.nouvelle_session() as s:
            s.exec(delete(FichierRecu).where(FichierRecu.cle == cle_valide(cle)))
            s.commit()
    except Exception as exc:  # noqa: BLE001 — le fichier est déjà parti
        logger.warning("Ligne d'envoi non retirée (%s/) : %s", dossier(cle), type(exc).__name__)


def rejouer_effacements(
    session: Session | None = None,
    *,
    racine: Path | None = None,
    appliquer: bool | None = None,
) -> dict:
    """Rejoue les effacements notés sur le volume de CE nœud — à blanc s'il n'est pas armé.

    Rend des nombres par dossier, jamais une clé. ⚠️ Ne lève jamais : tâche planifiée.
    """
    from app import contexte
    from app.config import get_settings
    from app.utils.journal_securite import journaliser_securite
    from app.utils.stockage import StockageDisque, stockage

    propre = session is None
    session = session or contexte.nouvelle_session()
    racine = racine or stockage().racine
    if appliquer is None:
        appliquer = get_settings().rejeu_effacements
    rendu: dict = {
        "mode": "appliqué" if appliquer else "à blanc",
        "fichiers": {},
        "valeurs_illisibles": 0,
        "fichiers_effaces": 0,
        "fichiers_en_echec": 0,
    }
    try:
        notes = dict(session.exec(select(FichierEfface.empreinte, FichierEfface.efface_le)).all())
        if notes:
            citees, rendu["valeurs_illisibles"] = citations(session)
            volume = StockageDisque(racine)  # sans note : ces clés le sont déjà
            for cle, _chemin, ecrit in fichiers_du_volume(racine):
                efface_le = notes.get(empreinte(cle))
                if efface_le is None or cle in citees or ecrit > efface_le:
                    continue
                rendu["fichiers"][dossier(cle)] = rendu["fichiers"].get(dossier(cle), 0) + 1
                if not appliquer or rendu["valeurs_illisibles"]:
                    continue
                try:
                    volume.supprimer(cle)
                    rendu["fichiers_effaces"] += 1
                    oublier_l_envoi(cle)  # restée si le disque de l'autre nœud avait refusé
                except OSError:
                    rendu["fichiers_en_echec"] += 1
    except Exception as exc:  # noqa: BLE001 — la tâche planifiée ne meurt pas
        rendu["erreur"] = type(exc).__name__
    finally:
        if propre:
            session.close()
        #  Toujours écrit, rien à rejouer compris : un battement qu'on n'entend pas ne se
        #  distingue pas d'une tâche morte (`standards/07`).
        journaliser_securite(
            "effacements_rejoues",
            detail=(
                f"{rendu['mode']} : {sum(rendu['fichiers'].values())} fichier(s) effacé(s) "
                f"ailleurs {rendu['fichiers']}, {rendu['fichiers_effaces']} effacé(s) ici, "
                f"{rendu['fichiers_en_echec']} en échec, {rendu['valeurs_illisibles']} "
                f"illisible(s){', erreur ' + rendu['erreur'] if 'erreur' in rendu else ''}"
            ),
        )
    return rendu


def enregistrer(planificateur) -> None:
    """La tâche permanente : le rejeu, `DELAI_SECONDES` après le démarrage de l'API — le
    pair démarre la sienne quand il prend la main, bascule ou failover —, pour chaque
    copropriété, sur sa racine."""
    from datetime import timedelta

    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(rejouer_effacements, "effacements_rejoues"),
        "date",
        #  Conscient, donc indépendant du fuseau du planificateur (#1565).
        run_date=horloge.a_paris(horloge.maintenant()) + timedelta(seconds=DELAI_SECONDES),
        id="effacements_rejoues",
    )


__all__ = [
    "DELAI_SECONDES",
    "ID_TACHE",
    "empreinte",
    "enregistrer",
    "noter_effacement",
    "oublier_l_envoi",
    "rejouer_effacements",
]
