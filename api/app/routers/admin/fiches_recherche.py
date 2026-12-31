"""La recherche du conseil : des filtres COMBINÉS, une liste de personnes ou de lots (#3780).

Les filtres se cumulent (bâtiment ET étage ET nature ET lien ET bail ET badge ET « à
vérifier ») ; le texte tapé, lui, filtre à l'écran la liste reçue, comme partout ailleurs
(`contientTousLesMots`). Une ligne mène à une fiche.

## Ce que chaque filtre veut dire

| Filtre | Sur un lot | Sur une personne |
|---|---|---|
| bâtiment, étage, nature | ceux qui le situent (`batiment_du_lot`) | elle a un lot qui les réunit TOUS |
| lien | un lien actif de cette nature sur le lot | son lien à ce lot-là |
| bail | un bail en cours sur le lot | bailleur ou locataire d'un bail en cours |
| badge | un badge ou une télécommande actifs sur le lot | elle en porte un |
| à vérifier | `Verifications.du_lot` | `Verifications.de_la_personne` |

« À vérifier » est la question de la fiche, posée par la même fonction
(`fiches_lecture.Verifications`) : une ligne comptée ici se retrouve dans sa fiche.

## Les personnes sans compte

Un locataire que seul un bail en cours décrit, un copropriétaire que seul le fichier des
lots nomme : ils sortent parmi les personnes, UNE ligne par nom, leurs lots réunis comme
ceux d'un compte (#3921) — qui ils sont se lit dans `utils/annuaire_sans_compte`. Ils se classent par
nom de famille, comme les comptes, et leur ligne mène à LEUR fiche. Les filtres se posent
comme à un compte : un de leurs lots les réunit tous ; le bail, les badges et « à vérifier »
se disent de la personne, par les fonctions que lit sa fiche.

🔴 Rien ne se relit par ligne : lots, liens, comptes, baux et désignations sont lus une
fois (🔒 `test_fiches_cs_recherche.py` : même nombre de requêtes pour 5 et 40 lignes).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Optional

from sqlmodel import Session, select

from app.models.acces import StatutAcces
from app.models.bailleur import LocationBail
from app.models.copropriete import Batiment, Lot
from app.models.core import RoleUtilisateur, UserLot, Utilisateur
from app.routers.admin.fiches_lecture import Verifications
from app.routers.admin.fiches_schemas import (
    Choix,
    FiltresRecherche,
    LigneRecherche,
    ResultatRecherche,
)
from app.utils.acces_constats import cle_de_lot
from app.utils.annuaire_sans_compte import BAIL, Annuaire
from app.utils.batiment_du_lot import ids_situants
from app.utils.batiments import libelle_batiment
from app.utils.baux_en_cours import baux_en_cours, ids_en_attente
from app.utils.comptes import condition_hors_comptes_techniques, est_compte_ouvert
from app.utils.designation_lot import nature_du_lot
from app.utils.etages import etage_label, type_de_lot
from app.utils.lecture_lots import designations
from app.utils.libelles_lot import est_box, libelle_type_lot, nom_du_lot
from app.utils.lot_des_imports import nom_du_fichier_par_lot
from app.utils.messages_api import formuler
from app.utils.noms import (
    cle_de_classement,
    nom_affiche,
    nom_du_fichier_affiche,
    personne_du_fichier,
    rangs_de_classement,
)
from app.utils.resolution_lots import TYPES_COPROPRIETAIRES
from app.utils.roles_libelles import libelle_statut
from app.utils.valeurs import valeur

PERSONNES, LOTS = "personnes", "lots"


@dataclass(frozen=True)
class Criteres:
    """Les filtres de la recherche — `None` : le filtre ne s'applique pas."""

    objet: str = PERSONNES
    batiment: Optional[int] = None
    etage: Optional[int] = None
    nature: Optional[str] = None
    lien: Optional[str] = None
    bail: Optional[bool] = None
    badge: Optional[bool] = None
    a_verifier: bool = False

    def du_lot(self, lot: Lot, batiment: Optional[int]) -> bool:
        """Les trois filtres qui ne regardent que le lot. `batiment` : celui qui le SITUE — le
        parking que l'ascenseur du 4 dessert se dit « Bât. 4 » et se trouve sous ce filtre
        (#4022)."""
        return (
            (self.batiment is None or batiment == self.batiment)
            and (self.etage is None or lot.etage == self.etage)
            and (self.nature is None or _nature(lot) == self.nature)
        )

    @property
    def situe_un_lot(self) -> bool:
        """Un des filtres qui se posent à un lot, ou au lien qu'on y a, est-il réglé ?"""
        return not (
            self.batiment is None
            and self.etage is None
            and self.nature is None
            and self.lien is None
        )


def _nature(lot: Lot) -> str:
    """La nature du règlement, sinon le type — ce que `LotRead.libelle_nature` nomme, « Box »
    compris."""
    return "box" if est_box(lot) else str(valeur(nature_du_lot(lot)) or type_de_lot(lot))


def _a_un_objet_actif(par_type: dict) -> bool:
    return any(o.statut == StatutAcces.actif for objets in par_type.values() for o in objets)


class _Lecture:
    """Tout ce que la recherche lit, UNE fois."""

    def __init__(self, session: Session, lecteur: Utilisateur, langue: str):
        self.langue = langue
        self.verifications = Verifications(session, langue)
        self.batiments = {b.id: b for b in session.exec(select(Batiment)).all()}
        self.lots = {lot.id: lot for lot in session.exec(select(Lot)).all()}
        self.batiment_du_lot = ids_situants(self.lots.values())
        requete = select(Utilisateur)
        if not lecteur.has_role(RoleUtilisateur.admin):
            requete = requete.where(condition_hors_comptes_techniques())
        self.comptes = {u.id: u for u in session.exec(requete).all()}
        #  Les liens actifs, dans les deux sens — un lot une fois par compte.
        self.liens_du_lot: dict[int, dict[int, str]] = defaultdict(dict)
        self.liens_du_compte: dict[int, dict[int, str]] = defaultdict(dict)
        for lien in session.exec(
            select(UserLot).where(UserLot.actif == True).order_by(UserLot.id)  # noqa: E712
        ).all():
            if lien.user_id in self.comptes and lien.lot_id in self.lots:
                type_lien = str(valeur(lien.type_lien))
                self.liens_du_lot[lien.lot_id].setdefault(lien.user_id, type_lien)
                self.liens_du_compte[lien.user_id].setdefault(lien.lot_id, type_lien)
        self.baux_du_lot: dict[int, list[LocationBail]] = defaultdict(list)
        self.comptes_a_bail: set[int] = set()
        for bail in baux_en_cours(session):
            self.baux_du_lot[bail.lot_id].append(bail)
            self.comptes_a_bail |= {bail.bailleur_id, bail.locataire_id} - {None}
        self.en_attente = ids_en_attente(session)
        self.noms_du_fichier = nom_du_fichier_par_lot(session)
        self.annuaire = Annuaire(
            self.lots.values(),
            self.baux_du_lot,
            self.noms_du_fichier,
            {
                lot_id
                for lot_id, liens in self.liens_du_lot.items()
                if any(t in TYPES_COPROPRIETAIRES for t in liens.values())
            },
        )
        self.alertes = {
            lot_id: designation.alertes
            for lot_id, designation in designations(
                session, self.lots.values(), lambda _lot: True, langue
            ).items()
        }

    def nom(self, compte: Utilisateur) -> str:
        return nom_affiche(compte.prenom, compte.nom)

    def coproprietaire(self, lot: Lot) -> Optional[tuple[tuple, str]]:
        """`((prénom, nom), nom affiché)` du copropriétaire par lequel le lot se classe : le
        premier inscrit (par nom), sinon celui du fichier des lots — que l'annuaire nomme."""
        inscrits = [
            self.comptes[i]
            for i, type_lien in self.liens_du_lot.get(lot.id, {}).items()
            if type_lien in TYPES_COPROPRIETAIRES
        ]
        if inscrits:
            premier = min(inscrits, key=lambda u: cle_de_classement(u.prenom, u.nom))
            return (premier.prenom, premier.nom), self.nom(premier)
        cellule = self.noms_du_fichier.get(lot.id)
        return (personne_du_fichier(cellule), nom_du_fichier_affiche(cellule)) if cellule else None

    def retient(self, criteres: Criteres, lot: Lot) -> bool:
        return criteres.du_lot(lot, self.batiment_du_lot.get(lot.id))

    def situation(self, lot: Lot) -> str:
        """« Bât. 2 · 3ème étage » — ce qui situe le lot sous son nom."""
        batiment = self.batiments.get(self.batiment_du_lot.get(lot.id))
        morceaux = [
            libelle_batiment(batiment, self.langue) if batiment else "",
            etage_label(lot.etage, suffixe=True, langue=self.langue),
        ]
        return " · ".join(m for m in morceaux if m)


def _lignes_des_lots(lu: _Lecture, criteres: Criteres) -> list[LigneRecherche]:
    lignes = []
    coproprietaires: dict[int, tuple[tuple, str]] = {}
    for lot in sorted(lu.lots.values(), key=lambda lot: cle_de_lot(lot.numero)):
        liens = lu.liens_du_lot.get(lot.id, {})
        nb = len(lu.verifications.du_lot(lot.id, lu.alertes.get(lot.id, [])))
        if not (
            lu.retient(criteres, lot)
            and (criteres.lien is None or criteres.lien in liens.values())
            and (criteres.bail is None or bool(lu.baux_du_lot.get(lot.id)) == criteres.bail)
            and (
                criteres.badge is None
                or _a_un_objet_actif(lu.verifications.objets_du_lot(lot.id)) == criteres.badge
            )
            and (not criteres.a_verifier or nb)
        ):
            continue
        comptes = sorted(
            (lu.comptes[i] for i in liens), key=lambda u: cle_de_classement(u.prenom, u.nom)
        )
        if personne := lu.coproprietaire(lot):
            coproprietaires[lot.id] = personne
        lignes.append(
            LigneRecherche(
                type="lot",
                id=lot.id,
                titre=nom_du_lot(lot, lu.langue),
                sous_titre=lu.situation(lot),
                liens=[lu.nom(u) for u in comptes] + [m.nom for m in lu.annuaire.du_lot(lot)],
                nb_a_verifier=nb,
            )
        )
    #  Le rang parmi les lots RETENUS : c'est cette liste que l'écran reclasse.
    rangs = rangs_de_classement({i: personne for i, (personne, _) in coproprietaires.items()})
    for ligne in lignes:
        if ligne.id in coproprietaires:
            ligne.rang_coproprietaire = rangs[ligne.id]
            ligne.coproprietaire = coproprietaires[ligne.id][1]
    return lignes


def _lignes_des_comptes(lu: _Lecture, criteres: Criteres) -> list[tuple[tuple, LigneRecherche]]:
    classees = []
    for compte in lu.comptes.values():
        liens = lu.liens_du_compte.get(compte.id, {})
        nb = len(
            lu.verifications.de_la_personne(
                compte, {lot_id: lu.alertes.get(lot_id, []) for lot_id in liens}
            )
        )
        if not (
            (
                not criteres.situe_un_lot
                or any(
                    lu.retient(criteres, lu.lots[lot_id])
                    and (criteres.lien is None or type_lien == criteres.lien)
                    for lot_id, type_lien in liens.items()
                )
            )
            and (criteres.bail is None or (compte.id in lu.comptes_a_bail) == criteres.bail)
            and (
                criteres.badge is None
                or _a_un_objet_actif(lu.verifications.objets_de(compte.id)) == criteres.badge
            )
            and (not criteres.a_verifier or nb)
        ):
            continue
        lots = sorted((lu.lots[i] for i in liens), key=lambda lot: cle_de_lot(lot.numero))
        classees.append(
            (
                cle_de_classement(compte.prenom, compte.nom),
                LigneRecherche(
                    type="personne",
                    id=compte.id,
                    titre=lu.nom(compte),
                    sous_titre=libelle_statut(compte.statut, lu.langue),
                    liens=[nom_du_lot(lot, lu.langue) for lot in lots],
                    compte_ouvert=est_compte_ouvert(compte),
                    nb_a_verifier=nb,
                ),
            )
        )
    return classees


def _lignes_sans_compte(lu: _Lecture, criteres: Criteres) -> list[tuple[tuple, LigneRecherche]]:
    """Ceux qu'un lot nomme sans compte, une ligne par personne — elle mène à SA fiche."""
    sous_titre = formuler("Sans compte", lu.langue, "patrimoine")
    classees = []
    for mentions in lu.annuaire.par_cle.values():
        retenues = [
            m for m in mentions if lu.retient(criteres, m.lot) and criteres.lien in (None, m.lien)
        ]
        a_bail = any(m.source == BAIL for m in mentions)
        nb = len(lu.verifications.du_sans_compte(mentions, lu.alertes))
        if not (
            retenues
            and (criteres.bail is None or a_bail == criteres.bail)
            and (
                criteres.badge is None
                or _a_un_objet_actif(lu.verifications.objets_du_sans_compte(mentions))
                == criteres.badge
            )
            and (not criteres.a_verifier or nb)
        ):
            continue
        lots = {m.lot.id: m.lot for m in mentions}
        classees.append(
            (
                cle_de_classement(*mentions[0].personne),
                LigneRecherche(
                    type="lot",
                    id=retenues[0].lot.id,
                    titre=mentions[0].nom,
                    sous_titre=sous_titre,
                    liens=[nom_du_lot(lot, lu.langue) for lot in lots.values()],
                    sans_compte=True,
                    fiche_sans_compte=retenues[0].reference,
                    attend_son_entree=all(m.bail and m.bail.id in lu.en_attente for m in mentions),
                    nb_a_verifier=nb,
                ),
            )
        )
    return classees


def _filtres(lu: _Lecture) -> FiltresRecherche:
    """Les valeurs que la copropriété CONTIENT — un filtre n'offre pas un étage vide."""
    lots = lu.lots.values()
    etages = sorted({lot.etage for lot in lots if lot.etage is not None})
    natures = sorted({_nature(lot) for lot in lots} - {""})
    return FiltresRecherche(
        batiments=[
            Choix(valeur=str(b.id), libelle=libelle_batiment(b, lu.langue) or str(b.id))
            for b in sorted(lu.batiments.values(), key=lambda b: b.id)
        ],
        etages=[
            Choix(valeur=str(e), libelle=etage_label(e, suffixe=True, langue=lu.langue))
            for e in etages
        ],
        natures=[Choix(valeur=n, libelle=libelle_type_lot(n, lu.langue)) for n in natures],
    )


def rechercher(
    session: Session, lecteur: Utilisateur, criteres: Criteres, langue: str
) -> ResultatRecherche:
    """Les lignes que les filtres retiennent, et les valeurs que les filtres proposent."""
    lu = _Lecture(session, lecteur, langue)
    if criteres.objet == LOTS:
        lignes = _lignes_des_lots(lu, criteres)
    else:
        classees = _lignes_des_comptes(lu, criteres) + _lignes_sans_compte(lu, criteres)
        lignes = [ligne for _, ligne in sorted(classees, key=lambda c: c[0])]
    return ResultatRecherche(lignes=lignes, filtres=_filtres(lu))
