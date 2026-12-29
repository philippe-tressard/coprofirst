"""Système de sauvegarde — APScheduler + rotation automatique."""

import glob
import os
import re
import tarfile
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from app.utils import horloge, tours

from sqlmodel import Session, select

from app.utils.declenchement import AUTOMATIQUE
from app import contexte
from app.utils.stockage import stockage
from app.dialecte import verifier_integrite
from app.models.core import ConfigSauvegarde, HistoriqueSauvegarde, StatutSauvegarde

from app.utils.noeud import noeud_courant

#  Nommage des archives — convention PORTEUSE DE SENS, pas cosmétique.
#  L'horodatage dans le nom est déjà ce sur quoi repose la rotation (tri
#  lexicographique = tri chronologique). `export-hors-site.sh` le remonte à
#  l'API, et `health_monitor` le relit pour distinguer « l'export tourne » de
#  « la copie hors site est fraîche ». Trois lecteurs, donc UN SEUL endroit où
#  la convention est écrite, et un seul parseur.
#
#  🔴 Le préfixe ne nomme pas la résidence (#2653) : une réplique d'une autre
#  copropriété écrivait `hostachy_backup_…`, le nom de la nôtre chez elle. Il est
#  écrit ici, et `scripts/lib/lib-export-hors-site.sh` le relit (même valeur,
#  tenue par `test_sauvegarde_hors_site_plateforme.py`).
#  L'ancien préfixe n'est plus LU depuis #2659 : constaté le 25/11/2026, plus aucune
#  archive ne le portait, ni sur les deux nœuds ni dans la copie hors site.
PREFIXE_ARCHIVE = "sauvegarde_copropriete_"
_FORMAT_HORODATAGE = "%Y%m%d_%H%M%S"
_SUFFIXE_ARCHIVE = ".tar.gz"
#  🔴 Le nom ÉCRIT son fuseau (#1611). Il portait l'horloge UTC sans le dire :
#  `…_020000` désignait une sauvegarde prise à 04:00, l'heure que le planificateur
#  règle. Il dit désormais l'heure de Paris, et le suffixe distingue une archive
#  nouvelle d'une ancienne (UTC, sans suffixe) — sans lui, rien ne dirait laquelle on
#  lit pendant les `keep` versions où les deux coexistent. Le suffixe vient APRÈS les
#  secondes : le tri alphabétique reste le tri chronologique (rotation, export), et les
#  lecteurs par JOUR (`jours_manquants`) lisent la date de Paris, celle du résident.
SUFFIXE_FUSEAU = "_paris"
#  🔴 Le nom dit À QUI est l'archive (#2667) : une archive sortie de son dossier
#  (téléchargée, copiée hors site) ne disait plus de quelle copropriété elle venait.
#  Entre le préfixe et l'horodatage : `<qui>_`, en `[a-z0-9-]` — jamais `_`, ce qui
#  laisse au parseur une coupure sans ambiguïté. Il n'est pas un critère de tri ni de
#  rotation : seuls le dossier et l'horodatage le sont, et une résidence renommée voit
#  ses anciennes archives tourner sous leur ancien nom.
_QUI = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
LONGUEUR_QUI = 40


def qui_nomme_l_archive(session: Session) -> str:
    """Le nom de la résidence servie, réduit (`site_nom`, Copropriété › Identité) —
    sinon l'identifiant de sa copropriété (`principale` sur une installation propre).

    Lu en base et dans le contexte, jamais écrit en dur : la garde de #2653 (aucun
    nom de résidence dans le code) reste vraie.
    """
    from app.utils.config_site import config_site
    from app.utils.slug import en_slug

    #  Pas de repli de NOM ici (`nom_site` le porte) : absent, il n'y a rien à réduire.
    saisi = config_site(session).get("site_nom")
    nom = en_slug(saisi)[:LONGUEUR_QUI].strip("-") if saisi else ""
    return nom if _QUI.fullmatch(nom) else contexte.courante().identifiant


def nom_archive(instant: datetime, prefixe: str = PREFIXE_ARCHIVE, qui: str = "") -> str:
    """Le nom d'une archive prise à `instant` (UTC naïf) — à l'heure de Paris.

    `prefixe` : celui de la base `plateforme` (`registre/sauvegarde`, #1892) a
    son propre nom, la convention d'horodatage reste celle-ci. `qui` : la résidence
    (`qui_nomme_l_archive`) ; le registre n'en porte pas.
    """
    if qui and not _QUI.fullmatch(qui):
        raise ValueError(f"nom d'archive : {qui!r} n'est pas en [a-z0-9-]")
    heure = horloge.a_paris(instant).strftime(_FORMAT_HORODATAGE)
    milieu = f"{qui}_" if qui else ""
    return f"{prefixe}{milieu}{heure}{SUFFIXE_FUSEAU}{_SUFFIXE_ARCHIVE}"


def horodatage_archive(
    nom_fichier: str, prefixe: str | tuple[str, ...] = PREFIXE_ARCHIVE
) -> datetime | None:
    """Date de création (UTC naïf) lue dans le nom d'une archive, ou None si illisible.

    Deux formats coexistent pendant la rétention (#1611) : `…_HHMMSS_paris` (heure de
    Paris, converti ici) et `…_HHMMSS` (l'ancien, déjà en UTC). Un suffixe de fuseau
    inconnu est refusé : lire autre chose en UTC serait deviner. `prefixe` : un seul,
    ou plusieurs — par défaut celui de la résidence (#2653, #2659).
    Le nom de la résidence (`<qui>_`, #2667) est facultatif : lu s'il est conforme,
    ignoré pour la date.

    Rend None plutôt que de lever : un nom non conforme (fichier déposé à la
    main, archive renommée) ne doit pas faire échouer un contrôle de santé —
    il doit le faire répondre « je ne sais pas », ce que l'appelant traite
    comme une anomalie et non comme un OK (standards/04 §1).
    """
    if not nom_fichier:
        return None
    base = os.path.basename(nom_fichier)
    prefixes = (prefixe,) if isinstance(prefixe, str) else prefixe
    lu_par = next((p for p in prefixes if base.startswith(p)), None)
    if lu_par is None or not base.endswith(_SUFFIXE_ARCHIVE):
        return None
    brut = base[len(lu_par) : -len(_SUFFIXE_ARCHIVE)]
    paris = brut.endswith(SUFFIXE_FUSEAU)
    if paris:
        brut = brut[: -len(SUFFIXE_FUSEAU)]
    qui, _, reste = brut.partition("_")
    if reste.count("_") == 1:  # `<qui>_AAAAMMJJ_HHMMSS` : le qui se lit, puis s'écarte
        if not _QUI.fullmatch(qui):
            return None
        brut = reste
    try:
        lu = datetime.strptime(brut, _FORMAT_HORODATAGE)
    except ValueError:
        return None
    return horloge.de_paris(lu) if paris else lu


#: Le nom, DANS l'archive, de l'export vérifié d'une base serveur (DI-7b).
#: `scripts/lib/lib-export-hors-site.sh` le reconnaît : même valeur, tenue par
#: `tests/test_sauvegarde_base_serveur.py`.
NOM_EXPORT_BASE = "base-export.tar.gz"


def verdict_integrite() -> str:
    """Le verdict du moteur, « ok » si sain — une erreur de lecture n'est pas « ok »."""
    try:
        with contexte.moteur().connect() as connexion:
            return verifier_integrite(connexion)
    except Exception as exc:  # noqa: BLE001 — un contrôle qui échoue le dit dans son verdict
        return f"contrôle d'intégrité en échec : {exc}"


def _annuler(session: Session, entry: HistoriqueSauvegarde, verdict: str) -> None:
    """Ne jamais écraser les sauvegardes saines (rotation) par celle d'une base abîmée."""
    entry.statut = StatutSauvegarde.echouee
    entry.message_erreur = (
        f"Sauvegarde annulée — base corrompue ({verdict}). "
        f"Backups sains préservés (pas de rotation)."
    )
    entry.terminee_le = horloge.maintenant()
    session.add(entry)
    session.commit()


def _exporter_et_verifier(export: Path) -> None:
    """Exporte la base, puis la RÉIMPORTE dans une base jetable : un écart lève.

    `ImportRefuse` (compte ou empreinte d'une table) fait échouer la sauvegarde —
    une archive qui ne se restaure pas n'est pas une sauvegarde.
    """
    from app.utils.export_copropriete import exporter
    from app.utils.import_copropriete import verifier_archive

    moteur = contexte.moteur()
    exporter(moteur, export)
    verifier_archive(export, moteur.url)


def _reussie(session: Session, entry: HistoriqueSauvegarde, nom: str, chemin: str) -> None:
    entry.statut = StatutSauvegarde.reussie
    entry.fichier_nom = nom
    entry.fichier_chemin = chemin
    entry.taille_octets = os.path.getsize(chemin)
    entry.terminee_le = horloge.maintenant()
    _rotate_backups(session)
    session.add(entry)
    session.commit()


@tours.tour(tours.ARCHIVE)
def run_backup(history_id: int | None = None):
    """
    Lance une sauvegarde : la base + le répertoire uploads → .tar.gz.
    La base y entre par son export vérifié (`base-export.tar.gz`) — format
    neutre, réimporté dans une base jetable AVANT d'être déclaré bon —, après le
    contrôle des sommes de pages : une base abîmée n'écrase jamais, par la
    rotation, les sauvegardes saines.
    Met à jour l'entrée HistoriqueSauvegarde correspondante.
    """
    with contexte.nouvelle_session() as session:
        entry: HistoriqueSauvegarde | None = None
        if history_id:
            entry = session.get(HistoriqueSauvegarde, history_id)
        if not entry:
            entry = HistoriqueSauvegarde(declenchee_par=AUTOMATIQUE, noeud=noeud_courant())
            session.add(entry)
            session.commit()
            session.refresh(entry)

        try:
            dossier_archives = contexte.dossier_des_sauvegardes()
            os.makedirs(dossier_archives, exist_ok=True)
            filename = nom_archive(horloge.maintenant(), qui=qui_nomme_l_archive(session))
            dest = os.path.join(dossier_archives, filename)

            verdict = verdict_integrite()
            if verdict != "ok":
                _annuler(session, entry, verdict)
                return
            with tempfile.TemporaryDirectory() as dossier:
                export = Path(dossier) / NOM_EXPORT_BASE
                _exporter_et_verifier(export)
                with tarfile.open(dest, "w:gz") as tar:
                    tar.add(export, arcname=NOM_EXPORT_BASE)
                    if (uploads := stockage().racine).exists():
                        tar.add(uploads, arcname="uploads")
            _reussie(session, entry, filename, dest)
            return

        except Exception as exc:  # noqa: BLE001 — l'échec s'inscrit dans son historique
            entry.statut = StatutSauvegarde.echouee
            entry.message_erreur = str(exc)
            entry.terminee_le = horloge.maintenant()

        session.add(entry)
        session.commit()


def archives(
    dossier: str | os.PathLike, prefixes: tuple[str, ...] = (PREFIXE_ARCHIVE,)
) -> list[str]:
    """Les archives de `dossier` portant l'un des `prefixes`, de la plus ancienne à la
    plus récente — l'ordre que lisent la rotation et le contrôle de santé.

    🔴 Triées par l'horodatage LU, jamais par le nom (#2653) : un nom avec ou sans le
    nom de la résidence (`<qui>_`, #2667) ne se range pas dans l'ordre du temps par
    ses lettres — la rotation aurait effacé la plus récente, et la santé aurait jugé
    une ancienne. Un nom illisible va en FIN, comme le rangeait le
    tri alphabétique : la santé le dit non conforme (INCONNU, jamais OK) au lieu de
    juger une archive datée qui le précède.
    """
    motifs = [f"{glob.escape(prefixe)}*{_SUFFIXE_ARCHIVE}" for prefixe in prefixes]
    chemins = [chemin for motif in motifs for chemin in glob.glob(os.path.join(dossier, motif))]

    def cle(chemin: str) -> tuple:
        quand = horodatage_archive(chemin, prefixes)
        return (1, datetime.min, os.path.basename(chemin)) if quand is None else (0, quand, "")

    return sorted(chemins, key=cle)


def garder_les_dernieres(archives_triees: list[str], garder: int) -> list[str]:
    """Supprime les archives au-delà des `garder` plus récentes ; rend les retirées.

    `archives_triees` vient d'`archives()` : de la plus ancienne à la plus récente.
    """
    retirees = archives_triees[: max(0, len(archives_triees) - garder)]
    for chemin in retirees:
        try:
            os.remove(chemin)
        except OSError:
            pass
    return retirees


def _rotate_backups(session: Session):
    """Supprime les sauvegardes au-delà du nombre de versions à conserver."""
    cfg = reglage_de_sauvegarde(session)
    to_delete = garder_les_dernieres(
        archives(contexte.dossier_des_sauvegardes()), cfg.nb_versions_conservees
    )

    # Marquer comme supprimées dans l'historique
    all_entries = session.exec(
        select(HistoriqueSauvegarde).where(HistoriqueSauvegarde.statut == StatutSauvegarde.reussie)
    ).all()
    deleted_names = {os.path.basename(f) for f in to_delete}
    for e in all_entries:
        if e.fichier_nom in deleted_names:
            session.delete(e)
    session.commit()


def derniere_sauvegarde_reussie(session):
    """L'horodatage de la dernière sauvegarde qui a ABOUTI, ou `None`.

    Le fait qu'interroge le rattrapage (`utils/rattrapage.py`, #876). On lit
    `terminee_le` et non `cree_le` : une sauvegarde qui commence ne prouve rien,
    c'est celle qui finit qui compte — et une ligne restée `en_cours` est
    justement ce que le nettoyage des orphelines requalifie en échec au
    démarrage suivant.
    """
    ligne = session.exec(
        select(HistoriqueSauvegarde)
        .where(HistoriqueSauvegarde.statut == StatutSauvegarde.reussie)
        .order_by(HistoriqueSauvegarde.terminee_le.desc())
        .limit(1)
    ).first()
    return ligne.terminee_le if ligne else None


#: La sauvegarde est quotidienne : plus vieille, elle a manqué une nuit.
SAUVEGARDE_MAX_HEURES = 24


#: Ce qu'une commande répond quand elle l'exige et ne l'a pas.
REFUS_SANS_SAUVEGARDE = (
    f"REFUS : aucune sauvegarde réussie depuis {SAUVEGARDE_MAX_HEURES} h. "
    "En lancer une, puis relancer."
)


class SauvegardeRequise(Exception):
    """Un geste qui efface ou réécrit, demandé sans sauvegarde récente : refusé."""


def sauvegarde_recente(session: Session) -> bool:
    """Une commande qui efface ou réécrit des fichiers l'exige avant de rien lire."""
    faite = derniere_sauvegarde_reussie(session)
    return faite is not None and horloge.maintenant() - faite < timedelta(
        hours=SAUVEGARDE_MAX_HEURES
    )


def reglage_de_sauvegarde(session: Session) -> ConfigSauvegarde:
    """Le réglage de sauvegarde de la copropriété — la BASE seule (#2058).

    `BACKUP_HOUR` et `BACKUP_KEEP_VERSIONS` le remplaçaient quand la ligne manquait :
    deux sources pour un réglage, et `.env.example` disait 3 versions là où le code en
    gardait 7. La ligne est posée par le seed ; absente, ce sont les défauts du
    modèle, jamais l'environnement. `BACKUP_KEEP_VERSIONS` reste le réglage de la
    seule base `plateforme`, qui n'a pas d'écran (`registre/sauvegarde`).
    """
    return session.exec(select(ConfigSauvegarde)).first() or ConfigSauvegarde()


def sauvegarder_si_c_est_l_heure() -> None:
    """La tâche horaire : sauvegarde la copropriété servie si c'est SON heure (#2058).

    La tâche lisait l'heure une fois, au démarrage : changer l'heure dans
    Maintenance n'avait d'effet qu'au redémarrage suivant. Elle passe désormais
    chaque heure et relit le réglage de chaque copropriété — un changement vaut dès
    l'heure suivante, et deux copropriétés peuvent choisir deux heures.
    """
    with contexte.nouvelle_session() as session:
        cfg = reglage_de_sauvegarde(session)
    #  🔴 La sauvegarde ne se coupe PAS (#2060, 17/10/2026). `config_sauvegarde.active`
    #  la coupait sans qu'aucun écran ne montre l'interrupteur : une ligne posée à la
    #  main, une restauration, et plus rien n'était sauvegardé sans que rien ne le
    #  dise. Le champ a quitté le modèle (#2182).
    if horloge.a_paris(horloge.maintenant()).hour == cfg.heure_execution:
        run_backup()


def setup_scheduler():
    """Le planificateur, et la sauvegarde horaire qui suit le réglage de chaque copropriété."""
    from apscheduler.schedulers.background import BackgroundScheduler

    #  Les tâches `cron` (heure=2, minute=0…) s'entendent à l'heure de Paris.
    scheduler = BackgroundScheduler(timezone=horloge.TZ_PARIS)

    #  QUOTIDIENNE, et rien d'autre. `frequence` proposait aussi « hebdomadaire »
    #  et « mensuelle », qui ne s'ajoutent pas au quotidien mais le REMPLACENT :
    #  sur une base de quelques mégaoctets, les espacer ne fait que perdre des
    #  jours de données. Le choix est retiré de l'interface, et la migration 0139
    #  ramène les installations existantes au quotidien (13/08/2026).
    #
    #  Une valeur ancienne qui ressurgirait — base non migrée, restauration —
    #  donne donc une sauvegarde quotidienne : le repli va dans le sens de la
    #  sécurité, jamais dans celui de la rareté.
    scheduler.add_job(
        contexte.pour_chaque_copropriete(sauvegarder_si_c_est_l_heure, "backup"),
        "cron",
        minute=0,
        id="backup",
    )

    scheduler.start()
    return scheduler
