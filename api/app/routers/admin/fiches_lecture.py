"""Les lectures que la fiche d'une personne et celle d'un lot PARTAGENT (#3780).

Baux, mandats, badges, affaires, constats : la même donnée se lit par le même geste des
deux côtés — une fiche de personne et une fiche de lot qui citent le même bail le rendent
à l'identique. Chaque fonction part d'objets déjà choisis par l'appelant (les baux DE
cette personne, les badges DE ce lot) et ne fait que les rendre.

🔴 Rien ne se relit par ligne : les comptes et les lots nommés se préchargent une fois
(`recuperer.precharger`), puis se lisent dans la session.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable, Optional

from sqlmodel import Session, select

from app.models.acces import StatutAcces
from app.models.bailleur import LocationBail
from app.models.copropriete import Lot
from app.models.core import Mandat, RoleUtilisateur, Ticket, Utilisateur
from app.routers.acces.vues import acces_admin_out
from app.routers.admin.fiches_schemas import (
    AccesFiche,
    AffaireFiche,
    BailFiche,
    MandatFiche,
    PersonneLiee,
)
from app.utils.acces_constats import ecarts_dits_par_badge
from app.utils.acces_constats_telecommandes import ecart_de_telecommande, ecarts_par_telecommande
from app.utils.alertes_lot import pour_le_conseil
from app.utils.annuaire_sans_compte import BAIL, FICHIER, Mention, reference_du_bail
from app.utils.comptes import est_compte_technique
from app.utils.constats import AVERTISSEMENT, INFORMATION, Constat, constat
from app.utils.entree_bail import entree_servie
from app.utils.etat_affaire import affaire_close, libelle_etat
from app.utils.lecture import lire_objet
from app.utils.liaisons_comptes import Liaisons
from app.utils.libelles_fiche import (
    libelle_lien,
    libelle_lien_du_fichier,
    libelle_statut_acces,
    libelle_statut_bail,
)
from app.utils.libelles_lot import nom_du_lot
from app.utils.locataire_du_bail import champs_du_locataire
from app.utils.messages_api import formuler
from app.utils.noms import cle_de_personne, nom_affiche, nom_auteur
from app.utils.porteurs_acces import comptes_porteurs, porteurs_par_acces
from app.utils.recuperer import precharger
from app.utils.types_acces import TELECOMMANDE, VIGIK, TypeAcces, libelle_type_acces
from app.utils.valeurs import valeur
from app.utils.visibility import ticket_visible

#: Les deux types d'accès, dans l'ordre où la fiche les range.
TYPES = (VIGIK, TELECOMMANDE)


class Nommeur:
    """Nomme les comptes et les lots qu'une fiche cite — chacun lu UNE fois."""

    def __init__(
        self,
        session: Session,
        langue: str,
        lecteur: Utilisateur,
        soi: str = "",
        de_soi: bool = False,
    ):
        self.session = session
        self.lecteur = lecteur
        #: La personne lit SA fiche : d'un lot vendu, le fichier ne lui nomme plus personne —
        #: il peut encore écrire l'ancien copropriétaire (#4129).
        self.de_soi = de_soi
        #: La personne sans compte dont on lit la fiche (`cle_de_personne`) : son nom n'y
        #: renvoie pas à lui-même.
        self.soi = soi
        self.langue = langue
        #: Un compte technique ne s'OUVRE que pour l'administrateur (#1985) : cité par un
        #: bail, un mandat ou une délégation, il garde son nom, sans fiche ni coordonnées.
        self.par_admin = lecteur.has_role(RoleUtilisateur.admin)
        self._gardes: list = []  # la session ne retient ses lignes que faiblement

    def precharger(self, comptes: Iterable[Optional[int]] = (), lots: Iterable[Optional[int]] = ()):
        self._gardes += precharger(self.session, Utilisateur, list(comptes))
        self._gardes += precharger(self.session, Lot, list(lots))

    def compte(self, user_id: Optional[int], lien: Optional[str] = None) -> PersonneLiee:
        u = self.session.get(Utilisateur, user_id) if user_id else None
        if u is None:
            return self.sans_compte(nom_auteur(None), lien)
        if est_compte_technique(u) and not self.par_admin:
            return self.sans_compte(nom_affiche(u.prenom, u.nom), lien)
        return PersonneLiee(
            id=u.id,
            nom=nom_affiche(u.prenom, u.nom),
            lien=lien,
            lien_libelle=libelle_lien(lien, self.langue),
            courriel=u.email,
            telephone=u.telephone,
        )

    def sans_compte(
        self,
        nom: str,
        lien: Optional[str],
        source: Optional[str] = None,
        fiche: Optional[str] = None,
        **coordonnees,
    ):
        """Quelqu'un que la fiche nomme sans compte — `source` dit d'où vient son nom, `fiche`
        la référence de la sienne (`utils/annuaire_sans_compte`)."""
        du_fichier = source == FICHIER
        return PersonneLiee(
            nom=nom,
            lien=lien,
            lien_libelle=(
                libelle_lien_du_fichier(self.langue)
                if du_fichier
                else libelle_lien(lien, self.langue)
            ),
            source=source,
            fiche_sans_compte=None if cle_de_personne(nom) == self.soi else fiche,
            **coordonnees,
        )

    def bailleur(self, bail: LocationBail) -> PersonneLiee:
        """Le bailleur d'un bail — personne, quand le lot n'a pas de copropriétaire inscrit
        (#3778) : le dire, pas « Ancien résident », qui parle d'un compte supprimé."""
        if bail.bailleur_id is None:
            return self.sans_compte(
                formuler("Aucun copropriétaire inscrit", self.langue, "patrimoine"), "bailleur"
            )
        return self.compte(bail.bailleur_id, "bailleur")

    def locataire(self, bail: LocationBail) -> PersonneLiee:
        """Le locataire d'un bail : son compte, sinon ce que le bail en dit."""
        if bail.locataire_id:
            return self.compte(bail.locataire_id, "locataire")
        return self.sans_compte(
            nom_affiche(bail.locataire_prenom, bail.locataire_nom),
            "locataire",
            BAIL,
            reference_du_bail(bail),
            courriel=bail.locataire_email,
            telephone=bail.locataire_telephone,
        )

    def lot(self, lot_id: Optional[int]) -> str:
        lot = self.session.get(Lot, lot_id) if lot_id else None
        return nom_du_lot(lot, self.langue) if lot else ""


def baux_fiche(nommeur: Nommeur, baux: Iterable[LocationBail]) -> list[BailFiche]:
    """Les baux, le plus récent d'abord — le lot et le bailleur nommés."""
    baux = sorted(baux, key=lambda b: b.date_entree or date.min, reverse=True)
    nommeur.precharger(
        comptes=[i for b in baux for i in (b.bailleur_id, b.locataire_id)],
        lots=[b.lot_id for b in baux],
    )
    locataires = champs_du_locataire(nommeur.session, baux)
    return [
        lire_objet(
            BailFiche,
            b,
            **locataires[b.id],
            **entree_servie(b),
            lot_nom=nommeur.lot(b.lot_id),
            statut_libelle=libelle_statut_bail(b.statut, nommeur.langue),
            bailleur=nommeur.bailleur(b),
            locataire=nommeur.locataire(b),
        )
        for b in baux
    ]


def mandats_fiche(nommeur: Nommeur, mandats: Iterable[Mandat]) -> list[MandatFiche]:
    """Les mandats, les actifs d'abord, puis du plus récent au plus ancien."""
    mandats = sorted(mandats, key=lambda m: (m.actif, m.date_debut), reverse=True)
    nommeur.precharger(
        comptes=[i for m in mandats for i in (m.mandataire_id, m.bailleur_id)],
        lots=[m.lot_id for m in mandats],
    )
    return [
        lire_objet(
            MandatFiche,
            m,
            lot_nom=nommeur.lot(m.lot_id),
            mandataire=nommeur.compte(m.mandataire_id, "mandataire"),
            bailleur=nommeur.compte(m.bailleur_id, "bailleur"),
        )
        for m in mandats
    ]


def acces_fiche(nommeur: Nommeur, par_type: dict[TypeAcces, list]) -> list[AccesFiche]:
    """Les badges puis les télécommandes, tels que le conseil les voit dans le parc
    (`AccesAdminOut`, commentaire compris) — chacun avec son type et ses porteurs, nommés
    un par un."""
    session, langue = nommeur.session, nommeur.langue
    sortie: list[AccesFiche] = []
    for type_acces in TYPES:
        objets = par_type.get(type_acces, [])
        porteurs = comptes_porteurs(session, objets)
        for vue in acces_admin_out(
            objets, session, type_acces, langue, nommeur.lecteur, de_soi=nommeur.de_soi
        ):
            sortie.append(
                AccesFiche(
                    **vue.model_dump(),
                    type_acces=type_acces.cle,
                    type_libelle=libelle_type_acces(type_acces.cle, langue),
                    statut_libelle=libelle_statut_acces(vue.statut, langue),
                    porteurs=[nommeur.compte(u.id) for u in porteurs[vue.id]],
                ).dans_la_langue(langue)
            )
    return sortie


def affaires_fiche(
    nommeur: Nommeur, tickets: Iterable[Ticket], lecteur: Utilisateur
) -> list[AffaireFiche]:
    """Les affaires que le LECTEUR peut lire (`ticket_visible`, jamais un `select` nu),
    les ouvertes d'abord, puis de la plus récente à la plus ancienne."""
    lisibles = [t for t in tickets if ticket_visible(t, lecteur)]
    lisibles.sort(key=lambda t: t.cree_le, reverse=True)
    lisibles.sort(key=lambda t: affaire_close(t.statut))
    nommeur.precharger(comptes=[t.auteur_id for t in lisibles], lots=[t.lot_id for t in lisibles])
    auteurs = {t.id: nommeur.compte(t.auteur_id) for t in lisibles}
    return [
        lire_objet(
            AffaireFiche,
            t,
            statut=str(valeur(t.statut)),
            etat_libelle=libelle_etat(t.statut, nommeur.langue),
            close=affaire_close(t.statut),
            lot_nom=nommeur.lot(t.lot_id) or None,
            auteur_nom=auteurs[t.id].nom,
            auteur=auteurs[t.id],
        )
        for t in lisibles
    ]


#: Ce qui manque à un compte, par étiquette (`utils/etiquettes_compte`) — la phrase que la
#: fiche écrit quand l'étiquette est ATTENDUE et absente.
_MANQUES: dict[str, str] = {
    "loti": "Compte sans lot rattaché : tout compte résident est censé en avoir un.",
    "tc": "Compte qui a une place de parking, sans télécommande connue.",
    "vigik": "Compte qui a un logement, sans badge connu.",
    "bail": "Compte de bailleur ou de locataire, sans bail enregistré.",
}


class Verifications:
    """« À vérifier », pour un lot ou pour une personne — lu UNE fois pour tout un calcul.

    La fiche et la recherche posent la question par ICI : le filtre « à vérifier » et la
    section de la fiche ne peuvent pas diverger. Rien n'est jugé dans ce module :

    - un badge ou une télécommande : les règles du constat du parc, rendues par objet
      (`acces_constats.ecarts_dits_par_badge`, `…telecommandes.ecarts_par_telecommande`) ;
      les badges d'un même lot qu'un même écart vise se citent sur UNE ligne — un manque
      du ménage ne se répète plus une fois par badge (21/12/2026) ; une
      exception décidée par le conseil est une information, lue sur la ligne du badge ;
    - un lot : ses alertes (`Designation.alertes`, `utils/alertes_lot`) ;
    - un compte : ses étiquettes attendues et absentes (`utils/liaisons_comptes`).
    """

    def __init__(self, session: Session, langue: str):
        self.langue = langue
        self.liaisons = Liaisons(session)
        self._ecarts: dict[str, dict[int, list[Constat]]] = {
            VIGIK.cle: ecarts_dits_par_badge(session, langue),
            TELECOMMANDE.cle: {
                i: [constat(code, *ecart_de_telecommande(code, langue)) for code in codes]
                for i, codes in ecarts_par_telecommande(session).items()
            },
        }
        self.numeros = dict(session.exec(select(Lot.id, Lot.numero)).all())
        self._du_lot: dict[int, list[tuple[TypeAcces, object]]] = defaultdict(list)
        self._du_porteur: dict[int, list[tuple[TypeAcces, object]]] = defaultdict(list)
        for type_acces in TYPES:
            objets = list(session.exec(select(type_acces.modele)).all())
            porteurs = porteurs_par_acces(session, objets)
            for objet in objets:
                if objet.lot_id:
                    self._du_lot[objet.lot_id].append((type_acces, objet))
                for user_id in porteurs[objet.id]:
                    self._du_porteur[user_id].append((type_acces, objet))

    @staticmethod
    def _par_type(paires: list[tuple[TypeAcces, object]]) -> dict[TypeAcces, list]:
        return {t: [o for type_acces, o in paires if type_acces is t] for t in TYPES}

    def objets_du_lot(self, lot_id: int) -> dict[TypeAcces, list]:
        """Les badges et télécommandes posés sur ce lot, tous statuts."""
        return self._par_type(self._du_lot.get(lot_id, []))

    def objets_de(self, user_id: int) -> dict[TypeAcces, list]:
        """Ceux dont cette personne est PORTEUSE (`utils/porteurs_acces`), perdus compris."""
        return self._par_type(self._du_porteur.get(user_id, []))

    def _du_sans_compte(self, mentions: Iterable[Mention]) -> list[tuple[TypeAcces, object]]:
        """Ce que porte une personne sans compte, par la règle des comptes
        (`porteurs_acces`) : copropriétaire, tout badge de son lot ; locataire, ceux qui lui
        sont remis."""
        proprietaire: dict[int, bool] = {}
        for m in mentions:
            proprietaire[m.lot.id] = proprietaire.get(m.lot.id, False) or m.source == FICHIER
        return [
            (type_acces, objet)
            for lot_id, sien in proprietaire.items()
            for type_acces, objet in self._du_lot.get(lot_id, [])
            if sien or objet.chez_locataire
        ]

    def objets_du_sans_compte(self, mentions: Iterable[Mention]) -> dict[TypeAcces, list]:
        return self._par_type(self._du_sans_compte(mentions))

    def du_sans_compte(
        self, mentions: list[Mention], alertes_par_lot: dict[int, list[Constat]]
    ) -> list[Constat]:
        """Ce qui reste à vérifier pour elle : ses badges, puis ses lots."""
        trouves = self._des_objets(self._du_sans_compte(mentions))
        for lot_id in dict.fromkeys(m.lot.id for m in mentions):
            trouves += self._du_lot_seul(lot_id, alertes_par_lot.get(lot_id, []))
        return trouves

    def _des_objets(self, paires: list[tuple[TypeAcces, object]]) -> list[Constat]:
        """Un écart par ligne : même code, même phrase, même lot — les codes des objets
        qu'il vise réunis, dans l'ordre où ils arrivent."""
        lignes: dict[tuple[str, str, Optional[str]], Constat] = {}
        for type_acces, objet in paires:
            if objet.statut != StatutAcces.actif:
                continue
            numero = self.numeros.get(objet.lot_id)
            for dit in self._ecarts[type_acces.cle].get(objet.id, []):
                if dit.gravite == INFORMATION:
                    continue
                cle = (dit.code, dit.message, numero)
                if cle in lignes:
                    lignes[cle].objets.append(objet.code)
                else:
                    lignes[cle] = dit.model_copy(
                        update={"lots": [numero] if numero else [], "objets": [objet.code]}
                    )
        return list(lignes.values())

    def _du_lot_seul(self, lot_id: int, alertes: Iterable[Constat]) -> list[Constat]:
        numero = self.numeros.get(lot_id)
        return [
            pour_le_conseil(c, self.langue).model_copy(update={"lots": [numero] if numero else []})
            for c in alertes
            if c.gravite != INFORMATION
        ]

    def du_lot(self, lot_id: int, alertes: Iterable[Constat]) -> list[Constat]:
        """Ce qui reste à vérifier sur ce lot : ses alertes, puis ses badges."""
        return self._du_lot_seul(lot_id, alertes) + self._des_objets(self._du_lot.get(lot_id, []))

    def de_la_personne(
        self, compte: Utilisateur, alertes_par_lot: dict[int, list[Constat]]
    ) -> list[Constat]:
        """Ce qui reste à vérifier pour cette personne : ce qui manque à son compte, ses
        badges, puis ses lots (`alertes_par_lot` : ceux qu'un lien actif lui rattache)."""
        trouves = [
            constat(
                f"compte_sans_{nom}",
                AVERTISSEMENT,
                formuler(_MANQUES[nom], self.langue, "patrimoine"),
            )
            for nom in self.liaisons.manques(compte)
        ]
        trouves += self._des_objets(self._du_porteur.get(compte.id, []))
        for lot_id, alertes in alertes_par_lot.items():
            trouves += self._du_lot_seul(lot_id, alertes)
        return trouves
