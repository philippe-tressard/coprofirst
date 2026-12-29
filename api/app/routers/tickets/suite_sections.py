"""Ce qu'une Suite pose sur l'AFFAIRE — écrit une fois pour l'ajout et la correction.

## Pourquoi ce module (01/10/2026)

L'ajout d'une Suite (`add_evolution`) appliquait à l'affaire la Mise en avant,
le Quand, l'Intervenant, l'Équipement, les Destinataires et l'Accès ; sa
correction (`update_evolution`) n'en appliquait aucun. Demandé à l'écran :
*« l'édition d'une suite doit permettre de modifier toutes les sections
éditables et surtout le suivi »*. Recopier le bloc dans le `PATCH` aurait fait
deux règles du même geste : il vit ici, et les deux routes l'appellent.

Le Suivi suit la même pente : `appliquer_statut` porte ce qu'un changement
d'état fait à l'affaire — clôture datée, lecture par défaut, prochaine visite —,
que l'état vienne d'une Suite neuve ou d'une Suite corrigée (`suivi_fil.py`).

⚠️ Ce module ne décide d'aucun DROIT qui n'existe déjà : `appliquer_options`,
`appliquer_intervenant` et `_appliquer_quand` gardent les leurs, et le conseil
seul pose Destinataires et planification (`est_moderateur`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Optional

from sqlmodel import Session

from app.auth.deps import est_moderateur
from app.models.core import STATUTS_TICKET_CLOS, Ticket, TicketEvolution, Utilisateur
from app.utils.cloture_a_confirmer import dater_l_etat
from app.utils import horloge
from app.utils.etat_affaire import libelle_etat
from app.utils.evolutions import exiger_saisie_valide, fil_de
from app.utils.intervenant import appliquer_intervenant
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler
from app.utils.nature_affaire import est_actualite
from app.utils import stand_by, suivi_actualite
from app.utils.prochaine_visite import apres_cloture
from app.utils.synthese_affaire.file import inscrire_si_eligible
from app.utils.valeurs import valeur
from app.utils.suivi_fil import (
    doit_propager_statut,
    resultat,
    statuts_avant,
    suivi_corrige,
    suivie_d_une_transition,
)
from app.utils.visibility import destinataires_par_defaut, trace_droits, trace_lecture_par_defaut

from app.utils.alerte_actualite import sonner_l_alerte
from app.utils.alerte_dossier import presse, sonner_si_devenu_urgent

from .actualite import appliquer_acces
from .commun import appliquer_options
from .correction import _appliquer_quand


def _tracer(evol: TicketEvolution, lignes: list[str]) -> None:
    """Ce qui a changé s'écrit dans la Suite même : la trace est au fil."""
    if lignes:
        evol.contenu = (evol.contenu or "") + f"<p><em>{' ; '.join(lignes)}</em></p>"


def appliquer_sections_suite(
    session: Session, ticket: Ticket, evol: TicketEvolution, body: Any, user: Utilisateur
) -> set[int]:
    """Mise en avant, Quand, Intervenant, Équipement, Destinataires, Accès. Rend les comptes
    que l'alerte du dossier devenu urgent prévient (#4325)."""
    est_cs = est_moderateur(user)
    pressait = presse(ticket)
    #  Le formulaire montre le DERNIER état, ce qu'on enregistre DEVIENT l'état
    #  (05/09/2026) — la table et le droit vivent dans `appliquer_options`.
    options = appliquer_options(ticket, body, est_cs=est_cs)
    if options:
        ticket.mis_a_jour_le = horloge.maintenant()
        session.add(ticket)
    #  📅🛠️ Le conseil les pose dans une Suite (#1207) : mêmes règles que la
    #  correction de l'affaire, et ce qui a changé s'écrit dans la Suite.
    if est_cs and not est_actualite(ticket):
        planifie = appliquer_intervenant(ticket, body, session, est_cs=True) + _appliquer_quand(
            body, ticket
        )
        if planifie:
            _tracer(evol, planifie)
            ticket.mis_a_jour_le = horloge.maintenant()
            session.add(ticket)
    #  À qui l'on parle — une actualité (#1091) comme une affaire suivie (#1343) :
    #  `ticket_visible` honore ce choix, et l'Accès. Le conseil seul.
    if est_cs and (body.public_cible is not None or body.reserve_perimetre is not None):
        avant = ticket.public_cible
        reserve_avant = bool(ticket.reserve_perimetre)
        if body.public_cible is not None:
            ticket.public_cible = (
                json.dumps(body.public_cible, ensure_ascii=False) if body.public_cible else None
            )
        if body.reserve_perimetre is not None:
            ticket.reserve_perimetre = body.reserve_perimetre
        #  🔒 Les droits valent pour TOUT le fil, et la Suite le dit (29/09/2026).
        _tracer(
            evol,
            trace_droits(
                avant,
                ticket.public_cible,
                reserve_avant,
                bool(ticket.reserve_perimetre),
                vide="Tous" if est_actualite(ticket) else "par défaut de la catégorie",
            ),
        )
        ticket.mis_a_jour_le = horloge.maintenant()
        session.add(ticket)
    #  L'invariant d'accès : une Suite qui referme l'actualité archive ses affiches.
    if est_actualite(ticket):
        appliquer_acces(ticket, session)
    #  ⚡ devenue urgente dans cette Suite, droits posés : l'alerte (#2789). Le texte SAISI,
    #  pas celui de l'entrée : `_tracer` vient d'y écrire ce qui a changé.
    sonner_l_alerte(session, ticket, user, options, suite=body.contenu)
    return sonner_si_devenu_urgent(session, ticket, user, pressait=pressait, suite=body.contenu)


def appliquer_statut(
    session: Session,
    ticket: Ticket,
    evol: TicketEvolution,
    statut: str,
    ferme_le: datetime,
    *,
    date_fin: Optional[date] = None,
    corrige_depuis: Optional[str] = None,
    synthese: bool = True,
) -> None:
    """L'affaire prend `statut`, avec tout ce qu'un changement d'état emporte.

    `synthese=False` : la clôture n'inscrit pas de synthèse — la seule à le
    demander est l'annexe vide d'un point CS / Syndic, qui n'a rien à raconter.

    Une actualité n'a pas de cycle (#1091) : c'est son SUIVI qui change, s'il
    est activé (10/10/2026) — un repère, qui n'emporte rien d'autre.
    """
    if est_actualite(ticket):
        suivi_actualite.appliquer_etat(ticket, statut, ferme_le)
        session.add(ticket)
        return
    #  `corrige_depuis` : la correction d'une Suite (#4298) juge la sortie de « À confirmer »
    #  depuis l'état d'AVANT elle, et d'un état clos à l'autre garde la fin déjà retenue.
    lue_avant = destinataires_par_defaut(ticket)
    statut_avant = ticket.statut
    ticket.statut = statut
    #  🔒 Une Étude & travaux qui passe en AG s'ouvre aux copropriétaires
    #  (standard du 30/09/2026) : tout le fil avec elle, et la Suite le dit.
    _tracer(evol, trace_lecture_par_defaut(ticket, lue_avant))
    #  Une seule liste des états clos — celle du modèle.
    garde = bool(corrige_depuis) and {statut, str(valeur(statut_avant))} <= {*STATUTS_TICKET_CLOS}
    if statut in STATUTS_TICKET_CLOS and not (garde and ticket.ferme_le):
        ticket.ferme_le = ferme_le
    quittait = corrige_depuis or statut_avant
    if not garde and (ligne := dater_l_etat(ticket, quittait, ferme_le, date_fin)):
        _tracer(evol, [ligne])
    ticket.mis_a_jour_le = horloge.maintenant()
    session.add(ticket)
    apres_cloture(ticket, session)  # la prochaine visite d'un contrat (#1092)
    if synthese:
        inscrire_si_eligible(session, ticket, statut_avant=statut_avant)


def appliquer_stand_by(
    session: Session, ticket: Ticket, evol: TicketEvolution, body: Any, user: Utilisateur
) -> None:
    """La coche ⏸ d'une Suite (`utils/stand_by`), écrite au fil."""
    ligne = stand_by.appliquer(ticket, body, user)
    if ligne:
        _tracer(evol, [ligne])
        ticket.mis_a_jour_le = horloge.maintenant()
        session.add(ticket)


@dataclass(frozen=True)
class IssueDuSuivi:
    """Ce que la correction du Suivi a fait de l'AFFAIRE — servi par la route (#2715).

    `affaire_suivie=False` : l'affaire n'a pas pris l'état que la Suite donne
    désormais, et `libelle` dit pourquoi. `etat_propose` est l'état que l'écran
    propose d'appliquer par le geste de changement d'état de l'affaire — `None`
    pour une actualité, dont le suivi ne se règle que par une Suite.
    """

    affaire_suivie: bool
    libelle: str = ""
    etat_propose: Optional[str] = None


def corriger_suivi(
    session: Session,
    ticket: Ticket,
    evol: TicketEvolution,
    body: Any,
    user: Utilisateur,
    langue: str = LANGUE_PAR_DEFAUT,
) -> Optional[IssueDuSuivi]:
    """Corrige l'état que porte la Suite — la règle vit dans `utils/suivi_fil.py`.

    La Suite garde sa date : une clôture qu'elle porte est datée d'elle. Rend
    `None` quand le Suivi ne change pas ; sinon, ce que l'affaire en a fait —
    🔴 jamais un écrasement silencieux, ni un refus silencieux (#2715).
    """
    exiger_saisie_valide(body.type, body.nouveau_statut)
    if body.type == "etat":
        suivi_actualite.refuser_etat(ticket, body.nouveau_statut, est_cs=est_moderateur(user))
    fil = fil_de(session, ticket.id)
    statut_affaire = suivi_actualite.etat_de_la_suite(ticket)
    demande = valeur(body.nouveau_statut) if body.nouveau_statut else None
    avant = statuts_avant(fil, statut_affaire).get(evol.id, statut_affaire)
    resultat_avant = resultat(evol, avant)
    corrige = suivi_corrige(avant, body.type, demande)
    if corrige == (evol.type, evol.ancien_statut, evol.nouveau_statut):
        return None  # rien ne change : renvoyer l'état qu'on avait est muet
    evol.type, evol.ancien_statut, evol.nouveau_statut = corrige
    resultat_apres = resultat(evol, avant)
    if resultat_apres == statut_affaire:
        return IssueDuSuivi(affaire_suivie=True)
    if doit_propager_statut(
        evol.id, resultat_avant, fil, statut_affaire, devient_transition=evol.type == "etat"
    ):
        appliquer_statut(session, ticket, evol, resultat_apres, evol.cree_le, corrige_depuis=avant)
        return IssueDuSuivi(affaire_suivie=True)
    return IssueDuSuivi(
        affaire_suivie=False,
        #  Deux phrases entières, jamais un début et une fin recollés : la traduction ne
        #  découpe pas une phrase (#3392, #3333). L'état se dit dans la langue du lecteur.
        libelle=formuler(
            "Le dossier est resté « {etat} » : une Suite plus récente a changé son état depuis."
            if suivie_d_une_transition(evol.id, fil)
            else "Le dossier est resté « {etat} » : son état a été corrigé depuis, hors de "
            "l'Historique.",
            langue,
            "messages",
            etat=libelle_etat(statut_affaire, langue),
        ),
        etat_propose=None if est_actualite(ticket) else resultat_apres,
    )
