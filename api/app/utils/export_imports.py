"""Exporter les lots, les Vigik et les télécommandes AU FORMAT de leur import (#4030).

> « On peut initialiser des lots, télécommandes, Vigik et état descriptif. L'application a
>   enrichi beaucoup de ces documents et je voudrais pouvoir les exporter au même format. »

Le contenu est l'état ACTUEL — les lots, leurs copropriétaires, le parc des badges —, jamais
les lignes importées à l'origine : celles-ci datent du jour de l'import, et leurs noms
s'effacent au bout de deux ans. Elles ne servent qu'à compléter ce que l'application n'a pas
encore rattaché. L'état descriptif, d'une autre forme, vit dans `etat_descriptif_export`.

⚠️ Ce n'est pas l'export du parc (`routers/acces/parc_export`), une liste à LIRE dont les
colonnes (« Bât. 2 », « Logement 321 (lot 312) ») ne se réimportent pas.

## Ce que le format ne sait pas dire

- **un badge perdu n'est pas exporté** : aucune colonne ne porte le statut, et le réimporter
  le rendrait actif ;
- un badge en réserve s'écrit « STOCK », le mot que l'import reconnaît
  (`resolution_acces.en_stock`) ; celui d'un prestataire porte le nom de l'entreprise ;
- une ligne écartée à la main par l'administration ne revient pas ; celle que l'import écarte
  lui-même (la mairie, les parkings publics) reste, il l'écartera de nouveau.

🔒 `tests/test_export_imports.py` réinjecte chaque export dans son importeur.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from sqlmodel import Session, select

from app.models.copropriete import Batiment, Lot
from app.models.core import (
    LocationBail,
    LotImport,
    StatutAcces,
    StatutBail,
    StatutImport,
    StatutLotImport,
    TypeLien,
    TypeLot,
    UserLot,
    Utilisateur,
)
from app.utils import import_telecommandes, import_vigiks
from app.utils.acces_prestataire import noms_des_prestataires
from app.utils.batiment_des_acces import rang_batiment
from app.utils.baux_en_cours import clause_en_place
from app.utils.coproprietaires_exportes import (
    SEPARATEUR_NOMS,
    CoproprietaireExporte,
    coproprietaires_par_lot,
    lignes_situees,
    nom_de_fichier,
    nom_ecrit,
)
from app.utils.export_xlsx import Cellule, Feuille, classeur
from app.utils.import_xlsx import mention_d_etage, mention_de_type, normaliser
from app.utils.noms import cle_de_personne
from app.utils.recuperer import precharger
from app.utils.tri_naturel import cle_naturelle
from app.utils.types_acces import VIGIK, TypeAcces

EN_TETES_LOTS = (
    "ID_BATIMENT",
    "N° LOT",
    "TYPE",
    "ÉTAGE",
    "N° PORTE",
    "N° COPROPRIÉTAIRE",
    "NOM COPROPRIÉTAIRE",
)
EN_TETES_VIGIK = (
    "BATIMENT",
    "APPARTEMENT",
    "NOM DU COPROPRIÉTAIRE",
    "NOM LOCATAIRE",
    "N° CLÉS",
)
EN_TETES_TELECOMMANDES = ("Copropriétaire", "Locataire", "Télécommandes")

#: Ce que la colonne du bâtiment écrit pour une place : l'import n'y lit aucun bâtiment.
SANS_BATIMENT = "P"
#: Le propriétaire d'un badge de réserve — `resolution_acces.en_stock` le reconnaît.
EN_RESERVE = "STOCK"


# ── Les lots ─────────────────────────────────────────────────────────────────


def lignes_des_lots(session: Session) -> list[list[Cellule]]:
    """Chaque lot de l'application, puis les lignes d'import qui n'ont pas encore de lot."""
    fichier = lignes_situees(session)
    copros = coproprietaires_par_lot(session, fichier)
    batiments = {b.id: b for b in session.exec(select(Batiment)).all()}
    lots = sorted(
        session.exec(select(Lot)).all(),
        key=lambda lot: (rang_batiment(batiments.get(lot.batiment_id)), cle_naturelle(lot.numero)),
    )
    lignes: list[list[Cellule]] = []
    for lot in lots:
        origine = fichier.get(lot.id)
        copro = copros.get(lot.id, CoproprietaireExporte())
        lignes.append(
            [
                #  Une place n'a pas de bâtiment à l'import ; celui où l'acte la situe se
                #  lit dans l'état descriptif.
                SANS_BATIMENT if lot.type == TypeLot.parking else lot.batiment_id,
                lot.numero,
                mention_de_type(lot, origine.type_raw if origine else None),
                mention_d_etage(lot.etage),
                lot.numero_usage,
                copro.numero,
                copro.nom,
            ]
        )
    en_attente = session.exec(
        select(LotImport)
        .where(LotImport.lot_id == None, LotImport.statut != StatutLotImport.ignore)  # noqa: E711
        .order_by(LotImport.id)
    ).all()
    for li in en_attente:
        lignes.append(
            [
                li.batiment_id or SANS_BATIMENT,
                li.numero,
                li.type_raw,
                li.etage_raw,
                None,
                li.no_coproprietaire,
                li.nom_coproprietaire,
            ]
        )
    return lignes


def xlsx_des_lots(session: Session) -> bytes:
    return classeur(Feuille("Lots", EN_TETES_LOTS, lignes_des_lots(session)))


# ── Les badges ───────────────────────────────────────────────────────────────


def _locataires_par_lot(session: Session) -> tuple[dict[int, str], set[int]]:
    """`({lot: ses locataires, nommés}, les lots qui ont eu un bail)`.

    Un bail en cours, son locataire inscrit ou non, puis les comptes liés au lot comme
    locataires. Un lot qui a eu un bail est suivi ICI : le nom du fichier d'origine y serait
    celui d'un locataire parti.
    """
    baux = session.exec(select(LocationBail)).all()
    en_cours = session.exec(select(LocationBail).where(clause_en_place())).all()
    noms: dict[int, list[str]] = defaultdict(list)
    locataires = {
        u.id: u for u in precharger(session, Utilisateur, {b.locataire_id for b in en_cours})
    }
    comptes = {(b.lot_id, b.locataire_id) for b in en_cours if b.locataire_id}
    for bail in en_cours:
        #  Le compte s'il y en a un, sinon le nom saisi (`locataire_du_bail`).
        compte = locataires.get(bail.locataire_id)
        nom = (
            nom_de_fichier(compte)
            if compte
            else nom_ecrit(bail.locataire_nom, bail.locataire_prenom)
        )
        if nom:
            noms[bail.lot_id].append(nom)
    for lot_id, compte in session.exec(
        select(UserLot.lot_id, Utilisateur)
        .join(Utilisateur, Utilisateur.id == UserLot.user_id)
        .where(UserLot.actif == True, UserLot.type_lien == TypeLien.locataire)  # noqa: E712
    ).all():
        if (lot_id, compte.id) not in comptes:
            noms[lot_id].append(nom_de_fichier(compte))
    return (
        {lot_id: SEPARATEUR_NOMS.join(dict.fromkeys(n)) for lot_id, n in noms.items()},
        {b.lot_id for b in baux},
    )


def _ligne(
    type_acces: TypeAcces,
    batiment: Optional[str],
    appartement: Optional[str],
    proprietaire: Optional[str],
    locataire: Optional[str],
    code: Optional[str],
) -> list[Cellule]:
    """Une ligne dans l'ordre des colonnes que l'import de ce type lit."""
    noms = [proprietaire or None, locataire or None, code]
    return [batiment, appartement, *noms] if type_acces is VIGIK else noms


def _noms_ecartes(type_acces: TypeAcces) -> frozenset[str]:
    """Les noms que l'import de ce type écarte de lui-même."""
    return (import_vigiks if type_acces is VIGIK else import_telecommandes)._NOMS_IGNORES


def lignes_des_badges(session: Session, type_acces: TypeAcces) -> list[list[Cellule]]:
    """Chaque badge du parc qui n'est pas perdu, puis les lignes d'import sans badge."""
    parc = session.exec(select(type_acces.modele)).all()
    imports = session.exec(select(type_acces.modele_import)).all()
    code_de = type_acces.colonne_code_import
    origine = {}
    for li in imports:
        if getattr(li, code_de):
            origine.setdefault(getattr(li, code_de), li)

    copros = coproprietaires_par_lot(session, lignes_situees(session))
    locataires, lots_suivis = _locataires_par_lot(session)
    entreprises = noms_des_prestataires(session, parc)
    detenteurs = {u.id: u for u in precharger(session, Utilisateur, {o.user_id for o in parc})}
    lots = {lot.id: lot for lot in session.exec(select(Lot)).all()}
    batiments = {b.id: b for b in session.exec(select(Batiment)).all()}

    rangees = []
    for objet in parc:
        if objet.statut == StatutAcces.perdu:
            continue
        li = origine.get(objet.code)
        lot = lots.get(objet.lot_id)
        batiment = batiments.get(lot.batiment_id) if lot else None
        locataire = None
        if objet.prestataire_id:
            nom = entreprises.get(objet.prestataire_id)
        else:
            nom = copros[lot.id].nom if lot and lot.id in copros else None
            if not nom and objet.user_id in detenteurs and not objet.chez_locataire:
                nom = nom_de_fichier(detenteurs[objet.user_id])
            nom = nom or (li.nom_proprietaire if li else None)
            #  Sans lot ni personne : la réserve. Un lot au copropriétaire inconnu, lui,
            #  garde une case vide — « STOCK » retirerait le badge de son lot.
            nom = nom or (None if lot else EN_RESERVE)
            if lot:
                locataire = locataires.get(lot.id)
            if not locataire and li and (lot is None or lot.id not in lots_suivis):
                locataire = li.nom_locataire
        if batiment:
            adresse = (batiment.numero, lot.numero)
        else:
            adresse = (li.batiment_raw, li.appartement_raw) if li and type_acces is VIGIK else ()
        numero_bat, appartement = adresse or (None, None)
        rang = (rang_batiment(batiment), cle_de_personne(nom), objet.code)
        rangees.append(
            (rang, _ligne(type_acces, numero_bat, appartement, nom, locataire, objet.code))
        )
    lignes = [ligne for _, ligne in sorted(rangees, key=lambda r: r[0])]

    #  Un code du parc, perdu compris, a déjà dit ce qu'il avait à dire.
    au_parc = {o.code for o in parc}
    en_attente = (StatutImport.en_attente, StatutImport.proprietaire_lie)
    for li in sorted(imports, key=lambda i: i.id):
        ecartee = li.statut == StatutImport.ignore and (
            normaliser(li.nom_proprietaire) in _noms_ecartes(type_acces)
        )
        if getattr(li, code_de) in au_parc or not (li.statut in en_attente or ecartee):
            continue
        lignes.append(
            _ligne(
                type_acces,
                getattr(li, "batiment_raw", None),
                getattr(li, "appartement_raw", None),
                li.nom_proprietaire,
                li.nom_locataire,
                getattr(li, code_de),
            )
        )
    return lignes


def xlsx_des_badges(session: Session, type_acces: TypeAcces) -> bytes:
    vigik = type_acces is VIGIK
    return classeur(
        Feuille(
            "Vigik" if vigik else "Télécommandes",
            EN_TETES_VIGIK if vigik else EN_TETES_TELECOMMANDES,
            lignes_des_badges(session, type_acces),
        )
    )


__all__ = ["lignes_des_badges", "lignes_des_lots", "xlsx_des_badges", "xlsx_des_lots"]
