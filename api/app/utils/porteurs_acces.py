"""QUI porte un badge — déduit de son lot, écrit une fois (#1194, 23/09/2026).

## La règle arbitrée

Un badge (Vigik, télécommande) **appartient au lot**. Ses porteurs ne sont pas
enregistrés, ils se **lisent** :

| Le badge | Ses porteurs |
|---|---|
| posé sur un lot | les copropriétaires du lot — le conjoint **exactement comme l'autre** |
| … et remis au locataire | les mêmes, **plus** le locataire du lot — lien `user_lot` ou bail en cours (arbitrage 2 : les copropriétaires le voient toujours) |
| sans lot connu (donnée ancienne) | celui qui le détient, et ceux qui partagent un lot avec lui |

S'y ajoute toujours celui qui le détient en main (`user_id`), quand il est connu.

## 🔴 Ce que la règle remplace

Les tables `user_vigik` / `user_telecommande` ÉCRIVAIENT cette réponse, par sept
chemins — l'import, la résolution, l'activation d'un compte, et un chemin
spécial pour le conjoint inscrit après coup (`_propagate_acces_pour_utilisateur`),
qui ne se déclenchait que dans certains cas. Une réponse écrite se périme : un
conjoint rattaché au lot par l'administration, et non par l'activation de son
compte, ne voyait pas les badges du ménage. Une réponse LUE ne se périme pas.

Et « a un badge » avait **quatre** définitions — dont une qui comptait les badges
perdus. Il n'en reste qu'une : `ids_detenteurs`.

⚠️ Ce module ne connaît ni route ni écran. Il dit qui porte, pas qui peut
regarder le parc : le conseil syndical voit tout, par ses propres routes.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, NamedTuple

from sqlmodel import Session, select

from app.models.core import StatutAcces, UserLot
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.valeurs import valeur


class _Liens:
    """Les liens actifs lot ⇄ personne, lus UNE fois pour tout un calcul.

    Le parc compte une centaine d'objets : les relire lien par lien ferait une
    requête par badge, et le tableau de l'administration en affiche des
    dizaines à la fois.
    """

    def __init__(self, session: Session):
        self.copros_du_lot: dict[int, set[int]] = defaultdict(set)
        self.locataires_du_lot: dict[int, set[int]] = defaultdict(set)
        self.lots_copro_de: dict[int, set[int]] = defaultdict(set)
        for ul in session.exec(select(UserLot).where(UserLot.actif == True)).all():  # noqa: E712
            if valeur(ul.type_lien) in TYPES_COPROPRIETAIRES:
                self.copros_du_lot[ul.lot_id].add(ul.user_id)
                self.lots_copro_de[ul.user_id].add(ul.lot_id)
            elif valeur(ul.type_lien) == "locataire":
                self.locataires_du_lot[ul.lot_id].add(ul.user_id)
        #  Le locataire d'un BAIL en cours l'est aussi (V3 de #1194) : c'est par
        #  le bail que le bailleur remet un badge, et le locataire n'a pas
        #  toujours de lien `user_lot` — « chez le locataire » n'a qu'un sens.
        #  Celui d'un bail en ATTENTE (#4132), pas encore : le précédent est là.
        from app.models.core import LocationBail
        from app.utils.baux_en_cours import clause_en_place

        for bail in session.exec(
            select(LocationBail).where(
                clause_en_place(),
                LocationBail.locataire_id != None,  # noqa: E711
            )
        ).all():
            self.locataires_du_lot[bail.lot_id].add(bail.locataire_id)

    def partages(self, user_id: int) -> set[int]:
        """Ceux qui partagent au moins un lot, comme copropriétaires, avec lui."""
        ensemble: set[int] = set()
        for lot_id in self.lots_copro_de.get(user_id, ()):
            ensemble |= self.copros_du_lot[lot_id]
        return ensemble

    def porteurs(self, objet) -> set[int]:
        ids: set[int] = {objet.user_id} if objet.user_id else set()
        if objet.lot_id:
            ids |= self.copros_du_lot.get(objet.lot_id, set())
            if objet.chez_locataire:
                ids |= self.locataires_du_lot.get(objet.lot_id, set())
        elif objet.user_id:
            ids |= self.partages(objet.user_id)
        return ids

    def foyers(self, noms: dict[int, str]) -> dict[int, int]:
        """`{compte: celui qui représente son foyer}` — le même nom ET un lot en commun, de
        proche en proche : une seule personne inscrite deux fois. Le même nom sans lot commun
        est une homonymie (`utils/homonymes`), et chacun se représente."""
        representant = {i: i for i in noms}

        def racine(i: int) -> int:
            while representant[i] != i:
                i = representant[i]
            return i

        for lot_id in {*self.copros_du_lot, *self.locataires_du_lot}:
            occupants = self.copros_du_lot.get(lot_id, set()) | self.locataires_du_lot.get(
                lot_id, set()
            )
            du_nom: dict[str, int] = {}
            for i in occupants & noms.keys():
                premier, second = sorted((racine(i), racine(du_nom.setdefault(noms[i], i))))
                representant[second] = premier
        return {i: racine(i) for i in noms}


def copros_par_lot(session: Session) -> dict[int, set[int]]:
    """`{lot: ses copropriétaires}` — ceux qui porteront un badge posé sur ce lot."""
    return _Liens(session).copros_du_lot


def locataires_par_lot(session: Session) -> dict[int, set[int]]:
    """`{lot: ses locataires}` — lien `user_lot` actif ou bail en cours : qui peut tenir
    un badge remis « chez le locataire »."""
    return _Liens(session).locataires_du_lot


def porteurs_par_acces(session: Session, objets: Iterable) -> dict[int, set[int]]:
    """`{id de l'objet: identifiants de ses porteurs}` — la règle, en lot."""
    liens = _Liens(session)
    return {o.id: liens.porteurs(o) for o in objets}


def porteurs(session: Session, objet) -> set[int]:
    """Les porteurs d'UN badge."""
    return porteurs_par_acces(session, [objet])[objet.id]


def acces_de(session: Session, type_acces, user_id: int) -> list:
    """Les badges de ce type dont cette personne est porteuse, perdus compris.

    Un badge perdu reste dans la liste de son porteur : c'est là qu'il l'a
    signalé, et c'est là qu'il le retrouve.
    """
    objets = session.exec(select(type_acces.modele)).all()
    par_objet = porteurs_par_acces(session, objets)
    return [o for o in objets if user_id in par_objet[o.id]]


def comptes_porteurs(session: Session, objets: Iterable) -> dict[int, list]:
    """`{id de l'objet: les COMPTES à nommer}`, classés par nom — vide pour le badge d'un
    prestataire. La colonne du parc et la fiche du conseil nomment par ici.

    Un nom une fois (signalé le 17/12/2026) : deux comptes au même « Prénom NOM » sur un
    lot — un doublon d'inscription — se lisaient « X, X ». Un conjoint, un parent,
    autrement nommé, reste.
    """
    from app.models.core import Utilisateur
    from app.utils.noms import cle_de_classement, nom_affiche

    objets = list(objets)
    par_objet = porteurs_par_acces(session, objets)
    sortie: dict[int, list] = {}
    for o in objets:
        ids = () if o.prestataire_id else par_objet[o.id]
        comptes = [u for u in (session.get(Utilisateur, uid) for uid in ids) if u]
        #  L'identifiant départage : le compte retenu ne dépend pas de l'ordre d'un ensemble.
        comptes.sort(key=lambda u: (cle_de_classement(u.prenom, u.nom), u.id))
        uniques: dict[str, object] = {}
        for u in comptes:
            uniques.setdefault(nom_affiche(u.prenom, u.nom), u)
        sortie[o.id] = list(uniques.values())
    return sortie


def _porteurs_affiches(session: Session, objets: list) -> dict[int, tuple]:
    """`{id: (ce que la colonne affiche, la personne qui la classe, sans compte ?, sa clé)}`.

    La personne est une clé de `colonne_porteurs` : `("compte", id)` ou
    `("fichier", lot)` — son rang se lit parmi toutes, une fois.

    Les comptes porteurs d'abord, classés par nom. Sans compte, le copropriétaire
    tel que le FICHIER des lots le nomme — c'était un tiret, sur la plupart des
    badges importés (signalé le 23/09/2026) —, rendu « Prénom NOM » comme les comptes
    (`nom_du_fichier_affiche`, signalé le 15/12/2026) ; « sans compte » n'est plus
    collé au nom mais servi à part, pour une pastille (arbitré le 16/12/2026). La liste
    des lots à choisir garde l'ordre du fichier, NOM d'abord : on y cherche un nom,
    et elle se trie par lui (`lots_a_choisir`). Le badge d'un prestataire nomme
    l'entreprise, classée par son nom (18/12/2026, `acces_prestataire`). Sans lot ni
    porteur : « En stock ».

    Une écriture pour le nom ET le rang : le rang lisait `user_id` (qui l'a en main)
    quand la colonne montrait les porteurs du lot — trié, tout badge sans détenteur
    retombait dans l'ordre des codes (signalé le 16/12/2026).

    La clé dit quels badges sont au MÊME porteur affiché (#4424). Ce n'est pas la personne du
    rang : « Anne, Paul » et « Anne » se classent ensemble et sont deux porteurs. Des comptes,
    leurs foyers ; du fichier, le nom, qui fait d'une personne sans compte une seule personne
    (`noms.cle_de_personne`) ; une entreprise, son identifiant.
    """
    from app.models.core import Utilisateur
    from app.utils.acces_prestataire import noms_des_prestataires
    from app.utils.lot_des_imports import nom_du_fichier_par_lot
    from app.utils.noms import cle_de_personne, nom_affiche, nom_du_fichier_affiche

    par_objet = comptes_porteurs(session, objets)
    foyers = _Liens(session).foyers(
        {u.id: nom_affiche(u.prenom, u.nom) for u in session.exec(select(Utilisateur)).all()}
    )
    fichier = nom_du_fichier_par_lot(session)
    entreprises = noms_des_prestataires(session, objets)
    lus: dict[int, tuple] = {}
    for o in objets:
        if o.prestataire_id in entreprises:
            nom = entreprises[o.prestataire_id]
            lus[o.id] = (nom, ("prestataire", nom), False, f"prestataire:{o.prestataire_id}")
            continue
        if comptes := par_objet[o.id]:
            affiches = [nom_affiche(u.prenom, u.nom) for u in comptes]
            cle = "compte:" + "+".join(str(i) for i in sorted({foyers[u.id] for u in comptes}))
            lus[o.id] = (", ".join(affiches), ("compte", comptes[0].id), False, cle)
        elif o.lot_id and o.lot_id in fichier:
            nom = nom_du_fichier_affiche(fichier[o.lot_id])
            lus[o.id] = (nom, ("fichier", o.lot_id), True, f"fichier:{cle_de_personne(nom)}")
        else:
            #  Perdu ou suspendu, il n'est pas en réserve (`demandes_acces.stock`, #4370).
            stocke = not o.lot_id and o.statut == StatutAcces.actif
            nom, cle = ("En stock", "stock") if stocke else ("—", "inconnu")
            lus[o.id] = (nom, None, False, cle)
    return lus


class Porteur(NamedTuple):
    """Ce que la colonne « Porteurs » montre d'un badge."""

    nom: str
    #: Par NOM puis prénom, parmi toutes les personnes connues ; sans personne, après.
    rang: int
    #: Nommé par le fichier des lots, faute de compte : il ne voit pas ce badge.
    sans_compte: bool
    #: La même pour tous les badges de ce porteur, et pour eux seuls : le nom ne suffit pas,
    #: deux personnes peuvent le porter (#4424). Comparable d'une liste à l'autre.
    cle: str


def colonne_porteurs(session: Session, objets: Iterable) -> dict[int, Porteur]:
    """`{id de l'objet: son Porteur}` — le nom affiché et son rang, par NOM puis prénom.

    Le rang se lit parmi TOUTES les personnes connues (comptes et fichier des lots),
    pas parmi la liste reçue : l'écran mêle Vigik et télécommandes dans une table,
    et deux rangs calculés chacun sur sa liste ne se comparent pas. Sans personne à
    nommer (« En stock », « — »), le rang suit le dernier.
    """
    from app.models.core import Utilisateur
    from app.utils.lot_des_imports import nom_du_fichier_par_lot
    from app.utils.noms import personne_du_fichier, rangs_de_classement

    lus = _porteurs_affiches(session, list(objets))
    personnes: dict = {}
    for u in session.exec(select(Utilisateur)).all():
        personnes[("compte", u.id)] = (u.prenom, u.nom)
    for lot_id, cellule in nom_du_fichier_par_lot(session).items():
        personnes[("fichier", lot_id)] = personne_du_fichier(cellule)
    for texte, personne, *_ in lus.values():
        if personne and personne[0] == "prestataire":
            personnes[personne] = (None, texte)  # une entreprise se classe par son nom
    rangs = rangs_de_classement(personnes)
    dernier = max(rangs.values(), default=-1) + 1
    return {
        i: Porteur(texte, rangs.get(personne, dernier), sans_compte, cle)
        for i, (texte, personne, sans_compte, cle) in lus.items()
    }


def lot_unique_de_nature(session: Session, type_acces, user_id: int) -> int | None:
    """Le lot de cette personne où va ce badge, s'il n'y en a qu'UN de sa nature.

    Un appartement pour un Vigik, un parking pour une télécommande. Deux
    parkings, et on ne choisit pas à sa place : le lot reste à préciser.
    """
    from app.utils.lots_rattaches import lots_du_compte

    lots = [
        lot.id
        for lot in lots_du_compte(session, user_id)
        if valeur(lot.type) in type_acces.types_lot
    ]
    return lots[0] if len(lots) == 1 else None


def ids_detenteurs(session: Session, type_acces) -> set[int]:
    """« A un badge » — la seule définition : porteur d'au moins un badge NON perdu."""
    objets = session.exec(
        select(type_acces.modele).where(type_acces.modele.statut != StatutAcces.perdu)
    ).all()
    ids: set[int] = set()
    for porteurs_objet in porteurs_par_acces(session, objets).values():
        ids |= porteurs_objet
    return ids


__all__ = [
    "acces_de",
    "colonne_porteurs",
    "copros_par_lot",
    "ids_detenteurs",
    "lot_unique_de_nature",
    "porteurs",
    "porteurs_par_acces",
    "Porteur",
]
