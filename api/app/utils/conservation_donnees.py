"""Les durées de conservation arbitrées le 21/12/2026 (#3803) — et la purge qui les applique.

Cinq données personnelles n'avaient ni durée ni purge (`standards/14` §1 : une durée
écrite sans purge est fictive). Philippe a validé ces durées le 21/12/2026 (les deux dernières à 13:00) :

| Donnée | Règle |
|---|---|
| réponses du syndic aux relances (expéditeur, texte entier) | la relance et ses réponses partent **3 ans** après l'envoi de la relance |
| nom et adresse du premier auteur d'un versement de courriel | vidés à la **validation** du versement, sinon **90 jours** après lui ; la ligne reste, sans nom |
| délégation terminée (révoquée, expirée, ou dont la date de fin est passée) | le **motif** s'efface à la fin ; la ligne part **1 an** après la fin |
| noms d'une ligne de classeur importée (lots, Vigik, télécommandes) | effacés **2 ans** après l'import, résolue ou non ; la ligne reste |
| vendeur et acheteur d'une vente de lot | **2 ans** après l'enregistrement (`utils/ventes`) ; la date et les lots restent |
| téléphone et courriel d'un présent à un point du conseil | effacés à la **validation** du compte rendu ; le jeton reste ; un PDF déjà rangé qui les imprime se refait d'abord (`points_conseil_regeneration`) |

Le geste efface ce qu'il peut au moment où il a lieu : `versement_transfert.valider`,
la révocation d'une délégation, `points_conseil_validation.valider_point`. Cette purge, lancée chaque semaine par
`maintenance.purger`, couvre le reste : les durées échues, les délégations arrivées
à leur date de fin sans geste, et les lignes d'avant ce lot.

Les phrases de la politique de confidentialité se composent de ces constantes
(`dates_fr.duree_conservation`), jamais d'une durée recopiée en clair.
🔒 `test_conservation_donnees.py`.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from sqlalchemy import and_, delete, or_, select, update
from sqlmodel import Session

from app.models.acces import TelecommandeImport, VigikImport
from app.models.courriel import RelanceCourriel, ReponseRelance, VersementCourriel
from app.models.delegations import Delegation, StatutDelegation
from app.models.lot_import import LotImport
from app.models.points_conseil import VALIDE, PointConseil, PresentPoint
from app.utils.vente_annulation import oublier_les_notes
from app.utils.ventes import purger_ventes

logger = logging.getLogger(__name__)

#: Les réponses du syndic à une relance — et la relance avec elles.
CONSERVATION_RELANCES_JOURS = 3 * 365
#: Le nom et l'adresse d'un versement que personne n'a validé.
CONSERVATION_VERSEMENTS_JOURS = 90
#: Une délégation, après sa fin.
CONSERVATION_DELEGATIONS_JOURS = 365
#: Les noms d'une ligne de classeur, après son import : ils servent au rapprochement
#: avec les inscriptions tardives (`auto_match_service`) et au repérage des doublons.
CONSERVATION_NOMS_IMPORT_JOURS = 2 * 365

#: Le nom du propriétaire effacé : la colonne est obligatoire, la chaîne vide la remplit.
NOM_EFFACE = ""

#: Une délégation finie par un geste. Celle dont la date de fin est passée l'est aussi,
#: sans que son statut le dise : `fin_de_delegation` la lit.
_TERMINEES = (StatutDelegation.revoquee, StatutDelegation.expiree)


def vider_auteur_du_versement(v: VersementCourriel) -> None:
    """Le nom et l'adresse ne servent qu'à « Détacher » : validé, le versement ne
    s'offre plus au geste."""
    v.premier_nom = None
    v.premier_adresse = None


def meme_proprietaire(colonne, nom: str):
    """Au réimport, une ligne déjà là porte ce nom, ou un nom effacé : le code la
    reconnaît alors seul (décision du 21/12/2026)."""
    return or_(colonne == nom, colonne == NOM_EFFACE)


def effacer_contact_des_presents(session: Session, points) -> int:
    """Le téléphone et le courriel des présents des points désignés (`points` : un
    identifiant, ou une sous-requête d'identifiants). Ils ne servaient qu'à envoyer le
    lien de validation ; le jeton reste, il dit qui était destinataire."""
    cible = (
        PresentPoint.point_id.in_(points)  # type: ignore[attr-defined]
        if not isinstance(points, int)
        else PresentPoint.point_id == points
    )
    return session.execute(
        update(PresentPoint)
        .where(
            cible,
            or_(PresentPoint.telephone.is_not(None), PresentPoint.email.is_not(None)),  # type: ignore[union-attr]
        )
        .values(telephone=None, email=None)
    ).rowcount


def _effacer_noms_importes(session: Session, limite: datetime) -> int:
    effaces = 0
    for table in (VigikImport, TelecommandeImport):
        effaces += session.execute(
            update(table)
            .where(
                table.importe_le < limite,
                or_(table.nom_proprietaire != NOM_EFFACE, table.nom_locataire.is_not(None)),  # type: ignore[union-attr]
            )
            .values(nom_proprietaire=NOM_EFFACE, nom_locataire=None)
        ).rowcount
    effaces += session.execute(
        update(LotImport)
        .where(LotImport.importe_le < limite, LotImport.nom_coproprietaire.is_not(None))  # type: ignore[operator, union-attr]
        .values(nom_coproprietaire=None)
    ).rowcount
    return effaces


def _refaire_les_comptes_rendus(session: Session) -> tuple[int, set[int]]:
    """Les PDF rangés qui impriment encore un contact se refont AVANT qu'il s'efface
    (décision du 21/12/2026, 14:55) : il dit ce qui reste à refaire. Rend le nombre de
    PDF refaits, et les points gardés tels quels (document changé ailleurs, rendu en
    échec), dont le contact reste."""
    #  Import tardif : la régénération lit l'expédition, qui lit la validation, qui
    #  efface par ce module.
    from app.utils.points_conseil_regeneration import regenerer_sans_contact

    a_refaire = (
        session.execute(
            select(PointConseil).where(
                PointConseil.etat == VALIDE,
                PointConseil.pdf_cle.is_not(None),  # type: ignore[union-attr]
                PointConseil.id.in_(  # type: ignore[union-attr]
                    select(PresentPoint.point_id).where(
                        or_(PresentPoint.telephone.is_not(None), PresentPoint.email.is_not(None))  # type: ignore[union-attr]
                    )
                ),
            )
        )
        .scalars()
        .all()
    )
    refaits, gardes = 0, set()
    for point in a_refaire:
        try:
            refait = regenerer_sans_contact(session, point)
        except Exception:  # un rendu en échec garde son PDF et son contact
            logger.exception("points conseil : compte rendu du point %s non refait", point.id)
            refait = False
        if refait:
            refaits += 1
        else:
            gardes.add(point.id)
    return refaits, gardes


def _fin_avant(limite_instant: datetime, limite_jour: date):
    """Le prédicat « finie avant la limite » : révoquée avant elle, ou dont la date de
    fin est passée avant elle."""
    return or_(
        and_(Delegation.statut.in_(_TERMINEES), Delegation.revoque_le < limite_instant),  # type: ignore[attr-defined]
        Delegation.date_fin < limite_jour,  # type: ignore[operator]
    )


def purger(session: Session, maintenant: datetime, aujourd_hui: date) -> dict[str, int]:
    """Applique les règles du module. Sans `commit` : l'appelant valide. Rend les comptes."""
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

    imports = _effacer_noms_importes(
        session, maintenant - timedelta(days=CONSERVATION_NOMS_IMPORT_JOURS)
    )
    refaits, gardes = _refaire_les_comptes_rendus(session)
    valides = select(PointConseil.id).where(PointConseil.etat == VALIDE)
    if gardes:
        valides = valides.where(PointConseil.id.not_in(gardes))  # type: ignore[union-attr]
    presents = effacer_contact_des_presents(session, valides)

    return {
        "relances": relances + reponses,
        "versements": versements,
        "delegations": delegations + motifs,
        "imports": imports,
        "ventes": purger_ventes(session, maintenant) + oublier_les_notes(session),
        "presents": presents,
        "comptes_rendus": refaits,
    }
