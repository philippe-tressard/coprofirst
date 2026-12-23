"""Ce qui est LIÉ à chaque compte — un lot, une télécommande, un badge, un bail —, lu une
fois pour tous, et les quatre étiquettes qui s'en déduisent (#3780).

La liste des utilisateurs de l'administration faisait ce calcul dans sa route ; la fiche du
conseil et sa recherche posent la même question (« que manque-t-il à ce compte ? »). La
règle des étiquettes reste PURE dans `utils/etiquettes_compte` ; ici, seulement la lecture
groupée de ses quatre faits — jamais une requête par compte.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.copropriete import Lot
from app.models.core import TypeLien, UserLot, Utilisateur
from app.utils.etiquettes_compte import MANQUE, etiquettes
from app.utils.porteurs_acces import ids_detenteurs
from app.utils.types_acces import TELECOMMANDE, VIGIK
from app.utils.valeurs import valeur


class Liaisons:
    """Les faits de liaison de TOUS les comptes, lus en sept requêtes."""

    def __init__(self, session: Session):
        self.lotis = set(
            session.exec(
                select(UserLot.user_id).where(UserLot.actif == True).distinct()  # noqa: E712
            ).all()
        )
        #  « A un badge » : UNE définition, `utils/porteurs_acces` (#1194) — porteur d'au
        #  moins un objet non perdu, le conjoint compris.
        self.avec_tc = ids_detenteurs(session, TELECOMMANDE)
        self.avec_vigik = ids_detenteurs(session, VIGIK)
        #  Lié par un bail, comme bailleur ou comme locataire — ou locataire d'un lot dont le
        #  bail EN COURS est au nom d'un autre : un bail ne porte qu'un nom, et le conjoint
        #  inscrit y est couvert (23/12/2026). Un bail terminé ne couvre personne de plus.
        self.avec_bail = set(
            session.exec(
                select(LocationBail.bailleur_id)
                .where(LocationBail.bailleur_id != None)  # noqa: E711 — un bail sans bailleur (#3778)
                .distinct()
            ).all()
        ) | set(
            session.exec(
                select(LocationBail.locataire_id)
                .where(LocationBail.locataire_id != None)  # noqa: E711
                .distinct()
            ).all()
        )
        self.avec_bail |= set(
            session.exec(
                select(UserLot.user_id)
                .join(LocationBail, LocationBail.lot_id == UserLot.lot_id)
                .where(
                    UserLot.actif == True,  # noqa: E712
                    UserLot.type_lien == TypeLien.locataire,
                    LocationBail.statut != StatutBail.termine,
                )
                .distinct()
            ).all()
        )
        #  Les TYPES de lot de chaque compte : ce qui rend une étiquette « sans objet »
        #  (`utils/etiquettes_compte`) — pas de parking, pas de télécommande à porter.
        self.types_lots: dict[int, set[str]] = {}
        for user_id, type_lot in session.exec(
            select(UserLot.user_id, Lot.type)
            .join(Lot, Lot.id == UserLot.lot_id)
            .where(UserLot.actif == True)  # noqa: E712
        ).all():
            self.types_lots.setdefault(user_id, set()).add(valeur(type_lot))

    def faits(self, compte: Utilisateur) -> dict[str, bool]:
        """`has_lots`, `has_tc`, `has_vigik`, `has_bail` — les quatre faits bruts."""
        return {
            "has_lots": compte.id in self.lotis,
            "has_tc": compte.id in self.avec_tc,
            "has_vigik": compte.id in self.avec_vigik,
            "has_bail": compte.id in self.avec_bail,
        }

    def etiquettes(self, compte: Utilisateur) -> dict[str, str]:
        """Loti, TC, Vigik, Bail : `ok`, `manque` ou `sans_objet`."""
        faits = self.faits(compte)
        return etiquettes(
            a_lot=faits["has_lots"],
            a_tc=faits["has_tc"],
            a_vigik=faits["has_vigik"],
            a_bail=faits["has_bail"],
            types_lots=self.types_lots.get(compte.id, set()),
            statut=valeur(compte.statut),
            types_tc=TELECOMMANDE.types_lot,
            types_vigik=VIGIK.types_lot,
        )

    def manques(self, compte: Utilisateur) -> list[str]:
        """Les étiquettes ATTENDUES et absentes de ce compte, dans l'ordre de la table."""
        return [nom for nom, etat in self.etiquettes(compte).items() if etat == MANQUE]
