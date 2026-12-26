"""Les CONSÉQUENCES d'un geste sur un accès — déduire, tracer, prévenir.

## Pourquoi ce module (14/09/2026, #953)

Ce ne sont pas des routes : ce sont les trois choses qui arrivent quand on
enregistre ou corrige un badge. Le plafond de modularité a refusé `acces/parc.py`
à 507 lignes pour un fichier neuf, et il désignait cette césure — un routeur dit
QUI a le droit et QUOI répondre ; ce qui suit dit ce que le geste entraîne.

C'est le même raisonnement que `utils/telemetrie_calculs` : ce qui n'est pas du
routage se relit mieux ailleurs, et devient éprouvable sans monter une requête.
"""

from __future__ import annotations

import json
from typing import Optional

from sqlmodel import Session

from app.models.acces import StatutAcces
from app.models.copropriete import Lot
from app.models.core import TicketEvolution, Utilisateur
from app.utils import horloge
from app.utils.acces_choix import acces_par_defaut, completer_acces
from app.utils.acces_perimetre import acces_deduit
from app.utils.designation_lot import est_annexe
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.perimetres import parse_json_perimetres, perimetre_label
from app.utils.types_acces import TypeAcces
from app.utils.cloche import sonner_systeme
from app.utils.journal_securite import journaliser_securite
from app.utils.lots_rattaches import lots_du_compte


#  ── Ce que le badge ouvre, et ce qui en découle ────────────────────────────


def _acces_json(
    session: Session,
    type_acces: TypeAcces,
    donne: Optional[list[str]],
    lot_id: Optional[int],
    porteur_id: Optional[int],
    statut=StatutAcces.actif,
    exception: bool = False,
) -> Optional[str]:
    """Le périmètre à enregistrer : celui qu'on a saisi, sinon celui qu'on déduit.

    🔴 Complété pour un Vigik actif (`acces_choix.completer_acces`, 17/12/2026) : la
    racine développée en bâtiments, les portillons ajoutés. `statut` est celui de
    l'objet écrit — actif par défaut, comme le modèle.

    ⚠️ **Une liste VIDE est une décision**, pas une absence : elle dit « on ne
    sait pas », et on n'essaie alors pas de deviner à la place de qui l'a
    effacée. Seul `None` — le champ non transmis — déclenche la déduction.

    🔴 **La déduction dépend du TYPE** (14/09/2026, signalé à l'écran) : un vigik
    ouvre le bâtiment où l'on habite, une télécommande ouvre des portails —
    toujours les mêmes. C'est le descripteur qui le dit (`acces_suit_le_lot`), et
    `utils/acces_choix` qui sait où sont ces portails.

    La règle de déduction vit dans `utils/acces_perimetre` : le bâtiment du lot,
    sinon le ou les bâtiments des lots du porteur (18/12/2026 ; « on ne sait pas »
    quand ils étaient deux, avant). `exception` : l'objet est une exception décidée
    par le conseil, que `completer_acces` ne complète pas.
    """
    if donne is not None:
        saisi = json.dumps(donne, ensure_ascii=False) if donne else None
        return completer_acces(session, type_acces, saisi, statut, exception)

    if not type_acces.acces_suit_le_lot:
        fixe = acces_par_defaut(session, type_acces)
        return json.dumps(fixe, ensure_ascii=False) if fixe else None

    batiments: list = []
    if lot_id:
        lot = session.get(Lot, lot_id)
        if lot:
            batiments.append(lot.batiment_id)
    if not batiments:
        #  Rangés par lot depuis #3428 : la chaîne stockée peut changer d'ordre,
        #  jamais de sens (`acces_deduit` lit des bâtiments).
        lots = lots_du_compte(session, porteur_id)
        #  Le ou les bâtiments (18/12/2026) : ceux des logements et des locaux, pas
        #  celui où l'acte situe une cave ou une place — une annexe ouvre la circulation
        #  qui la dessert (`acces_portes`), et le constat dirait « excès » d'un bâtiment
        #  qu'elle seule apporterait. Un porteur qui n'a que des annexes garde la règle
        #  d'avant : leurs bâtiments.
        principaux = [lot for lot in lots if not est_annexe(lot)] or lots
        batiments = [lot.batiment_id for lot in principaux]
    deduit = acces_deduit(batiments)
    deduit_json = json.dumps(deduit, ensure_ascii=False) if deduit else None
    return completer_acces(session, type_acces, deduit_json, statut, exception)


def _tracer_sur_ticket(
    session: Session, ticket, auteur: Utilisateur, type_acces: TypeAcces, objet, verbe: str
) -> None:
    """Le geste s'inscrit dans le fil du ticket dont le numéro a été saisi.

    ⚠️ Par une **entrée d'historique**, comme n'importe quel commentaire — pas
    par une écriture directe dans le ticket. Le fil est la mémoire de l'objet, et
    une ligne qui n'y passerait pas serait invisible de l'écran qui le lit.

    ⚠️ Le type est `commentaire` : ce geste ne fait pas avancer le ticket, il
    raconte ce qui a été fait. Choisir `etat` inscrirait une transition qui n'a
    pas eu lieu.
    """
    if ticket is None:
        return
    perimetre = parse_json_perimetres(objet.perimetre_cible)
    #  En français, comme « non précisé » et la phrase qui le porte (#3528).
    portee = perimetre_label(perimetre, LANGUE_PAR_DEFAUT) if perimetre else "non précisé"
    session.add(
        TicketEvolution(
            ticket_id=ticket.id,
            type="commentaire",
            contenu=(f"{type_acces.libelle} {objet.code} {verbe} — accès : {portee}."),
            auteur_id=auteur.id,
        )
    )
    session.commit()


def _prevenir_porteur(session: Session, porteur: Utilisateur, type_acces: TypeAcces, objet) -> None:
    """Le porteur apprend qu'un accès est enregistré à son nom.

    ⚠️ **Une notification dans l'application, pas un courriel** — et c'est une
    limite que je nomme plutôt que de la masquer. Le ticket demande « un mail
    notifie le demandeur s'il a un mail » ; l'envoi passe par un MODÈLE stocké en
    base, et en créer un demande une migration qui le pose (sans quoi il part
    vide : c'est l'incident du modèle BOUCHON, 09/09/2026). Ce lot livre donc la
    notification, et le courriel suit avec son modèle.

    ⚠️ Rien n'est envoyé si le porteur n'a pas d'adresse — la demande le dit
    (« s'il a un mail »), et une notification sans destinataire n'est pas une
    notification.
    """
    perimetre = parse_json_perimetres(objet.perimetre_cible)
    #  En français, comme « non précisé » et la phrase qui le porte (#3528).
    portee = perimetre_label(perimetre, LANGUE_PAR_DEFAUT) if perimetre else "non précisé"
    sonner_systeme(
        session,
        "sa_demande",
        destinataire_id=porteur.id,
        type=type_acces.cle,
        titre=f"{type_acces.libelle} enregistré à votre nom",
        corps=f"{objet.code} — accès : {portee}.",
        lien="/mon-lot",
    )
    session.commit()


def journaliser_acces(
    acteur: Utilisateur,
    type_acces: TypeAcces,
    objet,
    avant: Optional[str],
    exception_avant: bool = False,
) -> None:
    """Le conseil a posé ou changé ce qu'un badge OUVRE : la trace de qui, et sur quoi (#2217).

    Une porte physique ne s'ajoute pas sans laisser de ligne — c'est le pendant de
    « proposer, jamais poser » (`utils/acces_portes`). Rien n'est écrit si l'accès
    n'a pas changé. 🔴 Sans donnée personnelle : des identifiants et des codes de
    périmètre, jamais un nom — ni le commentaire du conseil, texte libre.

    L'exception décidée par le conseil (18/12/2026) s'y inscrit aussi : c'est elle qui
    laisse un badge s'écarter de la règle de la copropriété.
    """
    if objet.perimetre_cible == avant and objet.exception_cs == exception_avant:
        return
    journaliser_securite(
        "acces_perimetre_pose",
        acteur_id=acteur.id,
        cible_id=objet.user_id,
        detail=(
            f"type={type_acces.cle} objet={objet.id} "
            f"avant={','.join(json.loads(avant)) if avant else '-'} "
            f"apres={','.join(json.loads(objet.perimetre_cible)) if objet.perimetre_cible else '-'} "
            f"exception={'oui' if objet.exception_cs else 'non'}"
        ),
    )


#  ── Quand l'objet a été modifié en dernier (17/12/2026) ────────────────────

#: Ce qu'une personne peut changer d'un badge. `cree_le` et `modifie_le` n'en sont pas :
#: ce sont des dates, pas l'objet.
_CHAMPS_MODIFIABLES = (
    "code",
    "lot_id",
    "user_id",
    "personne_exterieure_id",
    "statut",
    "chez_locataire",
    "bail_id",
    "perimetre_cible",
    "exception_cs",
    "commentaire",
    "note_occupant",
)


def etat_avant(objet) -> tuple:
    """Ce que l'objet est avant le geste — à comparer après lui par `noter_si_modifie`."""
    return tuple(getattr(objet, c) for c in _CHAMPS_MODIFIABLES)


def noter_si_modifie(objet, avant: tuple, acteur: Utilisateur) -> None:
    """Le geste d'une personne a changé l'objet : `modifie_le` prend l'heure, et
    `modifie_par_id` la personne (18/12/2026).

    🔴 **Seuls les gestes d'une personne la posent** (décidé le 17/12/2026) : la correction
    du conseil (« Badges & TC »), la perte signalée, la remise au locataire et la
    récupération par le bailleur (« Mes lots & accès »). L'import, la fin ou la suppression
    d'un bail ne la touchent pas : la colonne dit « quelqu'un y a touché à cette date ».

    ⚠️ Un enregistrement qui ne change rien ne la pose pas : la date mentirait sur un
    objet resté tel quel.
    """
    if etat_avant(objet) != avant:
        noter_modifie(objet, acteur)


def noter_modifie(objet, acteur: Optional[Utilisateur]) -> None:
    """Le geste d'une personne a changé l'objet, c'est déjà su : il prend l'heure.

    Pour un geste qui change toujours l'objet — la récupération d'un badge du bail, qui le
    détache du bail (`acces_bail.rendre_au_bailleur`). Sinon : `noter_si_modifie`.
    `acteur` vide : un bail fini à sa date (`utils/fin_de_bail`), personne ne l'a fait.
    """
    objet.modifie_le = horloge.maintenant()
    objet.modifie_par_id = acteur.id if acteur else None
