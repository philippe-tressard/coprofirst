"""Tâches de maintenance exécutables directement depuis l'API."""

import json
import logging
import threading
import traceback
from collections.abc import Callable, Collection
from datetime import datetime, timedelta
from typing import NamedTuple

from sqlalchemy import delete, or_, text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import select

from app.utils import horloge

from app.auth.appairage_ecran import purger_demandes
from app.auth.identites_externes import purger_tentatives
from app.auth.jetons_appareil import purger_echus as purger_appareils_appaires
from app.auth.jetons_rafraichissement import purger as purger_jetons
from app.auth.passkeys_defis import purger_echus as purger_defis
from app.auth.remise_app import purger_echus as purger_codes_app
from app.utils.noeud import noeud_courant
from app.utils.push.appareils import purger_abandonnes as purger_appareils
from app.utils.purge_notifications import purger_notifications_lues
from app.utils.declenchement import AUTOMATIQUE
from app.utils.conservation_donnees import purger as purger_conservation
from app.utils.llm_journal import limite_conservation
from app.utils.materiel.conservation import purger as purger_detentions
from app.utils.courriel_journal import CONSERVATION_RELEVES_JOURS
from app.utils.demandes_acces.conservation import purger as purger_demandes_acces
from app import contexte
from app.dialecte import compacter, taille_base
from app.models.core import HistoriqueEmail, HistoriqueMaintenance
from app.models.courriel import CourrielAClasser, CourrielReleve
from app.models.ia import AppelIA
from app.models.jetons import EmailVerificationToken, PasswordResetToken

logger = logging.getLogger("hostachy.maintenance")

#: Durée de conservation de l'historique des envois (#1073). La politique de
#: confidentialité l'annonce : `test_politique_confidentialite_couvre_le_code`
#: compare les deux, pour que le texte ne mente plus dans aucun sens.
CONSERVATION_COURRIELS_JOURS = 90

#: Celle du compte rendu des tâches automatiques, annoncée elle aussi (#4112).
CONSERVATION_HISTORIQUE_JOURS = 365


#: Une suppression avance par paquets, chacun validé : une installation restée des mois sans
#: purge ne verrouille pas sa table d'un trait, et un passage interrompu reprend où il
#: s'est arrêté (#4107).
PAQUET = 1000

#: L'attente d'une purge déjà en cours, sous les 120 s que `rapport_purges` laisse à l'API.
ATTENTE_PURGE_S = 60


def _supprimer(modele, *condition) -> int:
    """Supprime par paquets les lignes de `modele` qui remplissent la condition."""
    total = 0
    with contexte.nouvelle_session() as s:
        while True:
            ids = select(modele.id).where(*condition).limit(PAQUET)
            n = s.exec(delete(modele).where(modele.id.in_(ids))).rowcount or 0
            s.commit()
            total += n
            if n < PAQUET:
                return total


def _avant(modele, colonne: str, limite: datetime) -> int:
    return _supprimer(modele, getattr(modele, colonne) < limite)


def _jetons_a_usage_unique(modele, maintenant: datetime) -> int:
    return _supprimer(modele, or_(modele.expires_at < maintenant, modele.used == True))  # noqa: E712


def _tokens(maintenant: datetime) -> int:
    """Les jetons de rafraîchissement ont leur propre règle — un jeton échangé reste
    jusqu'à son expiration — écrite une fois, pour les deux purges. Les jetons d'appareil
    échus (montres, #2771) et les demandes d'appairage d'écran échues (#2770) comptent avec
    eux : les clés du rapport sont celles que `maintenance.sh` lit."""
    with contexte.nouvelle_session() as s:
        n = (
            purger_jetons(s, maintenant)
            + purger_appareils_appaires(s, maintenant)
            + purger_demandes(s, maintenant)
        )
        s.commit()
    return n


def _appareils(_maintenant: datetime) -> int:
    with contexte.nouvelle_session() as s:
        n = purger_appareils(s)
        s.commit()
    return n


def _tentatives(maintenant: datetime) -> int:
    with contexte.nouvelle_session() as s:
        n = purger_tentatives(s, maintenant)
        s.commit()
    return n


def _defis(maintenant: datetime) -> int:
    with contexte.nouvelle_session() as s:
        n = purger_defis(s, maintenant)
        s.commit()
    return n


def _codes_app(maintenant: datetime) -> int:
    with contexte.nouvelle_session() as s:
        n = purger_codes_app(s, maintenant)
        s.commit()
    return n


def _conservation(maintenant: datetime) -> dict[str, int]:
    with contexte.nouvelle_session() as s:
        comptes = purger_conservation(s, maintenant, horloge.aujourd_hui())
        s.commit()
    return comptes


def _detentions(maintenant: datetime) -> int:
    with contexte.nouvelle_session() as s:
        n = purger_detentions(s, maintenant)
        s.commit()
    return n


def _demandes_acces(maintenant: datetime) -> int:
    with contexte.nouvelle_session() as s:
        n = purger_demandes_acces(s, maintenant)
        s.commit()
    return n


def _whatsapp(_maintenant: datetime) -> int:
    """Le journal des envois au groupe : sa règle vit avec lui."""
    from app.utils.whatsapp_scheduler import _prune_logs

    with contexte.nouvelle_session() as s:
        return _prune_logs(s)


class Famille(NamedTuple):
    """Une famille purgée : ses clés dans le rapport, le nom de son étape, sa règle."""

    cles: tuple[str, ...]
    libelle: str
    #: Rend un nombre, ou un compte par clé quand la famille en a plusieurs.
    regle: Callable[[datetime], int | dict[str, int]]


#: Les familles, dans l'ordre où elles se purgent. 🔒 `test_purges_quotidiennes.py` : chacune
#: est jouée chaque jour (`purges_quotidiennes.FAMILLES_DU_JOUR`) ou dit pourquoi elle ne
#: l'est pas.
FAMILLES: tuple[Famille, ...] = (
    Famille(("tokens",), "purge tokens", _tokens),
    #  Le dernier aller-retour Google ou Apple abandonné, le dernier défi de passkey : échus,
    #  sans usage possible, que leur module n'efface qu'au geste suivant (#4107).
    Famille(("tentatives",), "purge des tentatives externes", _tentatives),
    Famille(("defis",), "purge des défis de passkey", _defis),
    #  Le code qui connecte l'app depuis le navigateur : la durée qu'annonce #4108.
    Famille(("codes_app",), "purge des codes de connexion de l'app", _codes_app),
    #  Les appareils muets depuis 60 jours (#2493) : la règle vit avec eux.
    Famille(("appareils",), "purge appareils", _appareils),
    #  Les notifications lues (#3800) : la règle vit avec elles, à la durée que la politique
    #  annonce (`purge_notifications`, décision du 08/11/2026). Cette étape retirait à 90
    #  jours ce que le texte promettait de garder 365 ; elle ne recopie plus la règle.
    Famille(
        ("notifications",),
        "purge notifications",
        lambda maintenant: purger_notifications_lues(maintenant=maintenant),
    ),
    #  Les durées arbitrées le 21/12/2026 (#3803) : relances, versements, délégations,
    #  noms d'import, contact des présents.
    Famille(
        ("relances", "versements", "delegations", "imports", "presents", "comptes_rendus"),
        "purge conservation",
        _conservation,
    ),
    Famille(
        ("prt",),
        "purge password reset tokens",
        lambda maintenant: _jetons_a_usage_unique(PasswordResetToken, maintenant),
    ),
    #  Les jetons de VÉRIFICATION d'e-mail : la seule famille qu'aucune purge
    #  ne touchait (#1382) — un par inscription, gardé à jamais.
    Famille(
        ("verifications",),
        "purge email verification tokens",
        lambda maintenant: _jetons_a_usage_unique(EmailVerificationToken, maintenant),
    ),
    Famille(
        ("historique",),
        "purge historique",
        lambda maintenant: _avant(
            HistoriqueMaintenance,
            "cree_le",
            maintenant - timedelta(days=CONSERVATION_HISTORIQUE_JOURS),
        ),
    ),
    Famille(
        ("emails",),
        "purge historique emails",
        lambda maintenant: _avant(
            HistoriqueEmail, "cree_le", maintenant - timedelta(days=CONSERVATION_COURRIELS_JOURS)
        ),
    ),
    #  Le journal de l'assistant IA : treize mois de détail (#1383).
    Famille(
        ("ia",),
        "purge journal IA",
        lambda maintenant: _avant(AppelIA, "cree_le", limite_conservation(maintenant)),
    ),
    #  Le journal des messages relevés porte l'adresse de l'expéditeur (#1447).
    Famille(
        ("releves",),
        "purge journal des relèves",
        lambda maintenant: _avant(
            CourrielReleve, "releve_le", maintenant - timedelta(days=CONSERVATION_RELEVES_JOURS)
        ),
    ),
    #  …et un message à classer, qui le porte entier (#2555) — classé ou non.
    Famille(
        ("a_classer",),
        "purge des messages à classer",
        lambda maintenant: _avant(
            CourrielAClasser, "cree_le", maintenant - timedelta(days=CONSERVATION_RELEVES_JOURS)
        ),
    ),
    #  Qui a eu une clé ou un matériel de la copropriété (#4362) : la règle vit avec eux.
    Famille(("detentions",), "purge des anciens détenteurs", _detentions),
    #  Ce que les gens ont écrit dans une demande de badge close (#4370) : même règle.
    Famille(("demandes_acces",), "purge des textes des demandes de badge", _demandes_acces),
    Famille(("whatsapp",), "logs WhatsApp", _whatsapp),
    #  🔴 Plus de purge des « évolutions archivées » (#1381, 27/09/2026) : l'historique des
    #  affaires vit dans `ticket_evolution`, qu'aucune purge ne touche.
)


def _en_echec(etape: str, exc: Exception) -> str:
    """Ce qu'un rapport dit d'une étape en échec : son nom et la CLASSE de l'erreur (#4348).

    Le texte d'une exception porte parfois la donnée qui l'a causée, et ce rapport sort de
    l'API par la clé partagée des scripts. Le détail va au journal : où l'erreur est née, et
    le texte d'une erreur SQL seulement — le seul dont les valeurs sont retirées à la source
    (`app/erreurs_sql`)."""
    texte = f"{exc}\n" if isinstance(exc, SQLAlchemyError) else ""
    ou = "".join(traceback.format_tb(exc.__traceback__))
    logger.warning("Maintenance, %s : %s\n%s%s", etape, type(exc).__name__, texte, ou)
    return f"{etape} : {type(exc).__name__} (détail au journal de l'API)"


def _verrou() -> threading.Lock:
    """Le verrou des purges de la copropriété servie. Un verrou de PROCESSUS suffit : l'API
    n'en a qu'un (`start.sh`), et tous les appelants de `purger` y tournent."""
    return contexte.etat("purge_en_cours").setdefault("verrou", threading.Lock())


def _base_interdite() -> str | None:
    """Pourquoi rien ne se purge ici, ou `None`. Sur une réplique, c'est le primaire qui
    efface ; un rôle illisible n'est pas un feu vert."""
    try:
        with contexte.nouvelle_session() as s:
            replique = s.execute(text("SELECT pg_is_in_recovery()")).scalar()
    except Exception as exc:  # noqa: BLE001 — INCONNU se dit, la purge n'a pas lieu
        return _en_echec("rôle de la base illisible, rien n'a été purgé", exc)
    return "la base est une réplique : rien n'a été purgé" if replique else None


def purger(cles: Collection[str] | None = None) -> tuple[dict[str, int], list[str]]:
    """Les purges de la maintenance, DANS le process de l'API (#1232).

    Trois appelants, une écriture : `run_maintenance` (déclenchement manuel), `POST
    /admin/maintenance/purges`, que `maintenance.sh` appelle chaque dimanche, et la tâche
    quotidienne (`purges_quotidiennes`, #4107), qui ne joue que les familles désignées par
    `cles`. Un seul passe à la fois. Une étape en échec n'arrête pas les suivantes : elle
    s'inscrit dans `erreurs` (`_en_echec`), et le compte de ce qui a réussi reste juste.
    """
    comptes = {cle: 0 for famille in FAMILLES for cle in famille.cles}
    erreurs: list[str] = []
    verrou = _verrou()
    if not verrou.acquire(timeout=ATTENTE_PURGE_S):
        return comptes, ["une purge est déjà en cours : rien n'a été purgé"]
    try:
        if motif := _base_interdite():
            return comptes, [motif]
        #  UTC NAÏF, la forme des dates en base — et des `datetime`, jamais leur
        #  `isoformat()` : comparées en chaînes, elles se trompaient d'un jour (#1298).
        maintenant = horloge.maintenant()
        for famille in FAMILLES:
            if cles is not None and not set(famille.cles) & set(cles):
                continue
            try:
                rendu = famille.regle(maintenant)
                comptes.update(rendu if isinstance(rendu, dict) else {famille.cles[0]: rendu})
            except Exception as exc:  # noqa: BLE001 — une étape en échec n'arrête pas les autres
                erreurs.append(_en_echec(famille.libelle, exc))
    finally:
        verrou.release()
    return comptes, erreurs


def run_maintenance(history_id: int | None = None) -> None:
    """La maintenance lancée depuis l'administration : `purger()`, puis VACUUM.

    Met à jour (ou crée) l'entrée HistoriqueMaintenance correspondante. La
    maintenance HEBDOMADAIRE, elle, est celle de `maintenance.sh`, qui demande
    les mêmes purges à l'API (`POST /admin/maintenance/purges`) puis compacte
    la base API arrêtée ; la quotidienne, `purges_quotidiennes`. Aucun planificateur
    n'appelle cette fonction.
    """
    start = horloge.maintenant()

    with contexte.nouvelle_session() as session:
        entry: HistoriqueMaintenance | None = None
        if history_id:
            entry = session.get(HistoriqueMaintenance, history_id)
        if not entry:
            #  🔴 AUTOMATIQUE, et avec le nœud (18/09/2026). Ce repli est le
            #  chemin d'un appel SANS entrée préexistante — prévu pour un
            #  planificateur, qu'aucun `add_job` ne branche au 24/09/2026 (#1232). Il posait « manuelle » et aucun
            #  nœud — une maintenance automatique s'affichait donc comme
            #  déclenchée à la main, sur un nœud inconnu, dans la colonne que
            #  `TachesPlanifiees` montre. C'est le défaut que l'endpoint de
            #  lancement disait avoir corrigé en v2.32.0, resté entier ici.
            entry = HistoriqueMaintenance(declenchee_par=AUTOMATIQUE, noeud=noeud_courant())
            session.add(entry)
            session.commit()
            session.refresh(entry)

        comptes, erreurs = purger()
        tokens_supprimes = comptes["tokens"]

        # Compactage — après les purges, qu'il récupère (`dialecte.compacter`).
        try:
            with (
                contexte.moteur().execution_options(isolation_level="AUTOCOMMIT").connect() as conn
            ):
                compacter(conn)
        except Exception as exc:  # noqa: BLE001 — une étape en échec n'arrête pas la maintenance
            erreurs.append(_en_echec("VACUUM", exc))

        # Taille de la base après compactage — inconnue (None) si la lecture échoue
        taille_db: int | None = None
        try:
            with contexte.moteur().connect() as conn:
                taille_db = taille_base(conn)
        except Exception as exc:  # noqa: BLE001 — taille illisible : inconnue, la maintenance continue
            #  Inconnue, pas une erreur de la maintenance — mais jamais tue (#3254).
            logger.warning("Taille de la base illisible après compactage : %s", exc)

        end = horloge.maintenant()
        entry.statut = "erreur" if erreurs else "succes"
        entry.tokens_supprimes = tokens_supprimes
        #  🔴 Les COMPTES, comme le rapport du script (27/09/2026, signalé à
        #  l'écran) : l'exécution manuelle n'écrivait aucun détail, et
        #  l'historique montrait « — » là où la hebdomadaire dit ce qu'elle a purgé.
        entry.details = json.dumps(comptes, ensure_ascii=False)
        entry.taille_db_octets = taille_db
        entry.duree_secondes = max(1, int((end - start).total_seconds()))
        entry.erreur = " | ".join(erreurs) if erreurs else None
        entry.terminee_le = end
        session.add(entry)
        session.commit()
