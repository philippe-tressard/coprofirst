"""La purge de chaque jour, sur TOUTE installation (#4107).

La politique de confidentialité annonce des durées que `maintenance.purger` applique. Elle
n'était lancée que par `maintenance.sh`, chaque dimanche, sur les deux nœuds de la référence :
une installation cliente servait le même texte et ne purgeait jamais. Cette tâche du
planificateur l'appelle chaque jour, pour chaque copropriété.

- **Aucune règle n'est écrite ici** : durées et exclusions sont celles de `maintenance.FAMILLES`.
- **Rien ne s'efface chaque jour que la politique servie n'annonce** (`FAMILLES_DU_JOUR`), hors
  des lignes échues et sans usage que leur module efface déjà (`ECHUES_SANS_USAGE`) ; les
  autres familles gardent leur passage du dimanche ou du bouton, avec leur raison (`DE_COTE`).
- **Jamais pendant la bascule** (`FENETRE_BASCULE`) : les deux nœuds changent de rôle, et l'API
  qui redémarre alors rattraperait un passage au plus mauvais moment. Le passage de 04:52 suit.
  La fenêtre ne vaut que pour cette tâche : la maintenance du dimanche tourne à 03:00.
- **Un passage manqué se rattrape** au démarrage (`utils/rattrapage`), et **son silence se dit** :
  le contrôle de 06:00 lit le dernier passage réussi (`problemes_purges`).

🔒 `tests/test_purges_quotidiennes.py`.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, time, timedelta

from sqlmodel import Session, select

from app import contexte
from app.models.exploitation import HistoriqueMaintenance, TachePlanifiee
from app.utils import horloge
from app.utils.declenchement import AUTOMATIQUE
from app.utils.maintenance import purger
from app.utils.noeud import noeud_courant

logger = logging.getLogger("hostachy.purges_quotidiennes")

#: L'identifiant de la tâche permanente (`main.py`, `TACHES_PERMANENTES`).
ID_TACHE = TachePlanifiee.purges_quotidiennes.value

#: De la dernière fusion possible à la fin de la bascule, heure de Paris (début inclus, fin
#: exclue) — les bornes de `scripts/lib/lib-mep-nuit.sh`, confrontées par le test.
FENETRE_BASCULE = (time(0, 45), time(4, 30))

#: Au-delà, la purge ne tourne plus : un jour, et la marge d'un redémarrage.
SILENCE = timedelta(hours=30)

#: Des lignes échues, sans usage possible, que leur propre module efface déjà au geste suivant :
#: la purge applique la même règle à la même borne, et n'abrège aucune conservation.
ECHUES_SANS_USAGE = frozenset({"tentatives", "defis"})

#: Les clés de `maintenance.FAMILLES` jouées chaque jour : celles dont la politique servie
#: annonce la durée, et les lignes échues ci-dessus.
FAMILLES_DU_JOUR = frozenset(
    {
        "tokens",
        "appareils",
        "relances",
        "versements",
        "delegations",
        "imports",
        "presents",
        "comptes_rendus",
        "emails",
        "releves",
        "a_classer",
        *ECHUES_SANS_USAGE,
    }
)

_NON_ANNONCEE = "la politique servie n'annonce pas cette durée"

#: Les autres, et pourquoi elles ne partent pas chaque jour.
DE_COTE: dict[str, str] = {
    "notifications": "a sa propre tâche quotidienne (`purge_notifications`)",
    "prt": _NON_ANNONCEE,
    "verifications": _NON_ANNONCEE,
    "historique": _NON_ANNONCEE,
    "ia": _NON_ANNONCEE,
    "whatsapp": _NON_ANNONCEE,
}

#: La table éphémère que son module ne vide qu'au geste SUIVANT, et que la purge n'emporte pas
#: encore : elle entre dans `maintenance.FAMILLES` avec la phrase qui en dit la durée.
TABLES_DE_COTE: dict[str, str] = {
    "code_connexion_app": "sa phrase attend l'accord sur #4108 (`auth/remise_app`)",
}


def pendant_la_bascule(maintenant: datetime) -> bool:
    """`maintenant` : un instant UTC naïf, comme `horloge.maintenant()`."""
    debut, fin = FENETRE_BASCULE
    return debut <= horloge.a_paris(maintenant).time() < fin


def _tracer(comptes: dict[str, int], erreurs: list[str], debut: datetime) -> None:
    fin = horloge.maintenant()
    with contexte.nouvelle_session() as session:
        session.add(
            HistoriqueMaintenance(
                tache=ID_TACHE,
                noeud=noeud_courant(),
                declenchee_par=AUTOMATIQUE,
                statut="erreur" if erreurs else "succes",
                tokens_supprimes=comptes["tokens"],
                details=json.dumps(comptes, ensure_ascii=False),
                erreur=" | ".join(erreurs) or None,
                duree_secondes=int((fin - debut).total_seconds()),
                cree_le=debut,
                terminee_le=fin,
            )
        )
        session.commit()


def purger_chaque_jour() -> dict[str, int] | None:
    """La tâche permanente. Rend les comptes, `None` si rien n'a été tenté. Ne lève jamais."""
    debut = horloge.maintenant()
    if pendant_la_bascule(debut):
        logger.info("Purge quotidienne remise après la fenêtre de bascule.")
        return None
    try:
        tous, erreurs = purger(FAMILLES_DU_JOUR)
        comptes = {cle: n for cle, n in tous.items() if cle in FAMILLES_DU_JOUR}
        logger.info(
            "Purge quotidienne : %s", " · ".join(f"{cle} {n}" for cle, n in comptes.items())
        )
        for erreur in erreurs:
            logger.warning("Purge quotidienne, étape en échec : %s", erreur)
        _tracer(comptes, erreurs, debut)
        return comptes
    except Exception as exc:  # noqa: BLE001 — la tâche planifiée ne meurt pas
        logger.warning("Purge quotidienne non faite : %s", exc)
        return None


def dernier_passage_reussi(session: Session) -> datetime | None:
    return session.exec(
        select(HistoriqueMaintenance.cree_le)
        .where(HistoriqueMaintenance.tache == ID_TACHE, HistoriqueMaintenance.statut == "succes")
        .order_by(HistoriqueMaintenance.cree_le.desc())  # type: ignore[attr-defined]
    ).first()


def problemes_purges(session: Session) -> list[str]:
    """La ligne du contrôle de 06:00 — rien quand la purge a réussi depuis `SILENCE`."""
    from app.utils.etat_taches import dernier_rapport
    from app.utils.taches import coupee_hors_demo

    if coupee_hors_demo(ID_TACHE):
        return []
    dernier = dernier_passage_reussi(session)
    if dernier is not None and horloge.maintenant() - dernier <= SILENCE:
        return []
    rapport = dernier_rapport(session, ID_TACHE)
    motif = rapport.erreur if rapport is not None and rapport.erreur else "aucune trace récente"
    quand = f"depuis le {horloge.a_paris(dernier):%d/%m/%Y à %H:%M}" if dernier else "jusqu'ici"
    return [
        f"Purge quotidienne : aucun passage réussi {quand}.\n"
        f"Les durées de conservation annoncées par la politique de confidentialité ne sont "
        f"plus tenues.\nDernier compte rendu : {motif}."
    ]


def enregistrer(planificateur) -> None:
    """La tâche permanente, chaque jour à 04:52 — après la bascule, la sauvegarde et les
    autres purges, avant le contrôle de 06:00 qui la juge."""
    planificateur.add_job(
        contexte.pour_chaque_copropriete(purger_chaque_jour, "purges_quotidiennes"),
        "cron",
        hour=4,
        minute=52,
        id="purges_quotidiennes",
    )


__all__ = [
    "DE_COTE",
    "ECHUES_SANS_USAGE",
    "FAMILLES_DU_JOUR",
    "FENETRE_BASCULE",
    "ID_TACHE",
    "SILENCE",
    "TABLES_DE_COTE",
    "dernier_passage_reussi",
    "enregistrer",
    "pendant_la_bascule",
    "problemes_purges",
    "purger_chaque_jour",
]
