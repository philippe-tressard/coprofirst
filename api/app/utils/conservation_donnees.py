"""Les durées de conservation arbitrées le 21/12/2026 (#3803) — et la purge qui les applique.

Trois données personnelles n'avaient ni durée ni purge (`standards/14` §1 : une durée
écrite sans purge est fictive). Philippe a validé ces durées le 21/12/2026 :

| Donnée | Règle |
|---|---|
| réponses du syndic aux relances (expéditeur, texte entier) | la relance et ses réponses partent **3 ans** après l'envoi de la relance |
| nom et adresse du premier auteur d'un versement de courriel | vidés à la **validation** du versement, sinon **90 jours** après lui ; la ligne reste, sans nom |
| délégation terminée (révoquée, expirée, ou dont la date de fin est passée) | le **motif** s'efface à la fin ; la ligne part **1 an** après la fin |

Le geste efface ce qu'il peut au moment où il a lieu : `versement_transfert.valider`
et la révocation d'une délégation. Cette purge, lancée chaque semaine par
`maintenance.purger`, couvre le reste : les durées échues, les délégations arrivées
à leur date de fin sans geste, et les lignes d'avant ce lot.

Les phrases de la politique de confidentialité se composent de ces constantes
(`dates_fr.duree_conservation`), jamais d'une durée recopiée en clair.
🔒 `test_conservation_donnees.py`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import and_, delete, or_, select, update
from sqlmodel import Session

from app.models.courriel import RelanceCourriel, ReponseRelance, VersementCourriel
from app.models.delegations import Delegation, StatutDelegation

#: Les réponses du syndic à une relance — et la relance avec elles.
CONSERVATION_RELANCES_JOURS = 3 * 365
#: Le nom et l'adresse d'un versement que personne n'a validé.
CONSERVATION_VERSEMENTS_JOURS = 90
#: Une délégation, après sa fin.
CONSERVATION_DELEGATIONS_JOURS = 365

#: Une délégation finie par un geste. Celle dont la date de fin est passée l'est aussi,
#: sans que son statut le dise : `fin_de_delegation` la lit.
_TERMINEES = (StatutDelegation.revoquee, StatutDelegation.expiree)


def vider_auteur_du_versement(v: VersementCourriel) -> None:
    """Le nom et l'adresse ne servent qu'à « Détacher » : validé, le versement ne
    s'offre plus au geste."""
    v.premier_nom = None
    v.premier_adresse = None


def _fin_avant(limite_instant: datetime, limite_jour: date):
    """Le prédicat « finie avant la limite » : révoquée avant elle, ou dont la date de
    fin est passée avant elle."""
    return or_(
        and_(Delegation.statut.in_(_TERMINEES), Delegation.revoque_le < limite_instant),  # type: ignore[attr-defined]
        Delegation.date_fin < limite_jour,  # type: ignore[operator]
    )


def purger(session: Session, maintenant: datetime, aujourd_hui: date) -> dict[str, int]:
    """Applique les trois règles. Sans `commit` : l'appelant valide. Rend les comptes."""
    limite_relances = maintenant - timedelta(days=CONSERVATION_RELANCES_JOURS)
    anciennes = select(RelanceCourriel.id).where(RelanceCourriel.cree_le < limite_relances)
    reponses = session.execute(
        delete(ReponseRelance).where(ReponseRelance.relance_id.in_(anciennes))  # type: ignore[attr-defined]
    ).rowcount
    relances = session.execute(
        delete(RelanceCourriel).where(RelanceCourriel.cree_le < limite_relances)  # type: ignore[operator]
    ).rowcount

    limite_versements = maintenant - timedelta(days=CONSERVATION_VERSEMENTS_JOURS)
    versements = session.execute(
        update(VersementCourriel)
        .where(
            or_(
                VersementCourriel.valide_le.is_not(None),  # type: ignore[union-attr]
                VersementCourriel.cree_le < limite_versements,  # type: ignore[operator]
            ),
            or_(
                VersementCourriel.premier_nom.is_not(None),  # type: ignore[union-attr]
                VersementCourriel.premier_adresse.is_not(None),  # type: ignore[union-attr]
            ),
        )
        .values(premier_nom=None, premier_adresse=None)
    ).rowcount

    motifs = session.execute(
        update(Delegation)
        .where(_fin_avant(maintenant, aujourd_hui), Delegation.motif != "")
        .values(motif="")
    ).rowcount
    delegations = session.execute(
        delete(Delegation).where(
            _fin_avant(
                maintenant - timedelta(days=CONSERVATION_DELEGATIONS_JOURS),
                aujourd_hui - timedelta(days=CONSERVATION_DELEGATIONS_JOURS),
            )
        )
    ).rowcount

    return {
        "relances": relances + reponses,
        "versements": versements,
        "delegations": delegations + motifs,
    }
