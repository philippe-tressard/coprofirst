"""Ce que le demandeur a déjà : l'entrée d'une demande, et la liste à lui envoyer (#4370).

La demande s'ouvre sur les badges connus de la personne et de son lot, perdus compris. Le conseil
PEUT la lui envoyer pour qu'elle la mette à jour ; rien ne l'attend, aucune étape n'en dépend.
"""

from __future__ import annotations

from collections.abc import Collection

from sqlmodel import Session, col, or_, select

from app.models.copropriete import Lot
from app.models.core import StatutAcces, Utilisateur
from app.models.validations import CommandeAcces
from app.utils import messages_api
from app.utils.email.langue_envoi import SelonLangue, figee
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.libelles_lot import nom_du_lot
from app.utils.perimetres.libelles import perimetre_label_json
from app.utils.porteurs_acces import acces_de
from app.utils.recuperer import precharger
from app.utils.types_acces import TYPES_ACCES, libelle_type_acces
from app.utils.valeurs import valeur

#: Comment le statut d'un badge se dit dans la liste envoyée.
_STATUTS = {
    StatutAcces.actif.value: "actif",
    StatutAcces.suspendu.value: "suspendu",
    StatutAcces.perdu.value: "perdu",
}


def libelle_statut_acces(statut, langue: str = LANGUE_PAR_DEFAUT) -> str:
    cle = str(valeur(statut))
    return messages_api.texte(_STATUTS.get(cle, cle), langue)


def connus(session: Session, commande: CommandeAcces) -> list[tuple[str, object]]:
    """`(type, badge)` de ce que la personne a ou voit, plus ceux du lot demandé."""
    trouves: list[tuple[str, object]] = []
    for type_acces in TYPES_ACCES.values():
        modele = type_acces.modele
        #  Sans compte, une personne n'a en main que ce que son lot a.
        siens = (
            {}
            if commande.user_id is None
            else {o.id: o for o in acces_de(session, type_acces, commande.user_id)}
        )
        du_lot = session.exec(select(modele).where(modele.lot_id == commande.lot_id)).all()
        siens.update({o.id: o for o in du_lot})
        trouves += [(type_acces.cle, o) for _, o in sorted(siens.items())]
    return trouves


def remplacables(session: Session, commande: CommandeAcces) -> list:
    """Les badges de ce type que celui-ci peut remplacer, les perdus d'abord."""
    modele = TYPES_ACCES[commande.type].modele
    a_lui = modele.lot_id == commande.lot_id
    #  🔴 Sans compte, jamais `user_id IS NULL` : ce serait tout le stock, et les badges des autres.
    if commande.user_id is not None:
        a_lui = or_(a_lui, modele.user_id == commande.user_id)
    objets = session.exec(
        select(modele).where(a_lui, col(modele.prestataire_id).is_(None)).order_by(modele.id)
    ).all()
    return sorted(objets, key=lambda o: o.statut != StatutAcces.perdu)


def tableau(
    session: Session, compte: Utilisateur, neufs: Collection[tuple[str, str]] = ()
) -> SelonLangue:
    """Les badges de CETTE personne, pour un courriel : ceux que « Mes lots & accès » lui montre.

    🔒 Jamais ceux de la demande (`connus`), que le conseil lit : un locataire n'apprend pas
    ici les badges que son bailleur garde. `neufs` : les `(type, code)` à surligner.
    Calculé tout de suite : le courriel part après le commit, session close.
    """
    siens = [
        (type_acces.cle, o)
        for type_acces in TYPES_ACCES.values()
        for o in sorted(acces_de(session, type_acces, compte.id), key=lambda o: o.id)
    ]
    lots = {lot.id: lot for lot in precharger(session, Lot, {o.lot_id for _, o in siens})}

    def lignes(langue: str) -> list[dict]:
        return [
            {
                "type": libelle_type_acces(cle, langue),
                "code": o.code,
                "lot": nom_du_lot(lots[o.lot_id], langue) if o.lot_id in lots else "",
                "acces": perimetre_label_json(o.perimetre_cible, langue=langue),
                "statut": libelle_statut_acces(o.statut, langue),
                "chez_locataire": o.chez_locataire,
                "note": o.note_occupant or "",
                "neuf": (cle, o.code) in neufs,
            }
            for cle, o in siens
        ]

    return figee(lignes)


def contexte_liste(session: Session, demandeur: Utilisateur) -> dict:
    """Le courriel « votre liste est-elle à jour ? »."""
    return {
        "destinataire": {"prenom": demandeur.prenom, "nom": demandeur.nom},
        "badges": tableau(session, demandeur),
    }


__all__ = ["connus", "contexte_liste", "libelle_statut_acces", "remplacables", "tableau"]
