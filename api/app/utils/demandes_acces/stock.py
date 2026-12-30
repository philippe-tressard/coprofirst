"""Le stock du conseil : ce qui reste, l'entrée en stock, et l'alerte (#4370).

Un badge en stock est un badge du registre que personne ne tient (`DETENTEURS`) : ce module les
COMPTE, il n'en tient pas une seconde liste. Une correction se fait donc dans « Tous les badges de
la copropriété », comme pour n'importe quel badge.

- Les télécommandes ont un stock unique. Les Vigik en ont un par bâtiment, ou un seul (réglage) :
  le bâtiment d'un Vigik en réserve est celui qu'il ouvre.
- 🔴 Un stock que personne n'a compté n'est pas à zéro : il est « à initialiser », et ne déclenche
  aucune alerte.
- Le conseil est prévenu quand un stock descend au seuil, une fois, jusqu'à ce qu'il remonte.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

from sqlmodel import Session, col, select

from app.models.copropriete import Batiment, Lot
from app.models.core import StatutAcces, StatutImport
from app.models.demandes_acces import EtapeDemandeAcces, StockAcces
from app.models.validations import CommandeAcces, StatutCommande
from app.schemas_communs import liste_depuis_json
from app.utils import horloge, messages_api
from app.utils.acces_gestes import _acces_json
from app.utils.acces_perimetre import code_batiment
from app.utils.batiment_du_lot import ids_situants
from app.utils.batiments import libelle_batiment
from app.utils.cloche import sonner_systeme
from app.utils.demandes_acces import etapes
from app.utils.demandes_acces.badges import libelle_statut_acces
from app.utils.demandes_acces.reglages import PAR_BATIMENT, Reglages, lire
from app.utils.destinataires import membres_cs_ou_admin
from app.utils.langue import LANGUE_PAR_DEFAUT, LANGUES, langue_des_envois
from app.utils.noms import nom_du_fichier_affiche
from app.utils.perimetres import batiments_cibles, parse_json_perimetres
from app.utils.porteurs_acces import colonne_porteurs
from app.utils.recuperer import precharger
from app.utils.resolution_acces import en_stock as ligne_en_stock
from app.utils.resolution_acces import synchroniser_import
from app.utils.types_acces import TELECOMMANDE, TYPES_ACCES, VIGIK

#: Une ligne de stock se nomme par son type et son bâtiment ; `None` : toute la copropriété.
Cle = tuple[str, Optional[int]]


#: Qui peut tenir un badge. Aucun d'eux : il est en réserve.
DETENTEURS = ("lot_id", "user_id", "prestataire_id", "personne_exterieure_id")


@dataclass
class LigneStock:
    type_acces: str
    batiment_id: Optional[int]
    libelle: str
    nombre: int
    #: Quelqu'un l'a compté. Sinon le nombre ne dit rien.
    compte: bool
    #: Des Vigik en réserve dont on ne sait pas quel bâtiment ils ouvrent : à corriger dans la
    #: liste, jamais à commander. Et les demandes d'un lot dont le bâtiment n'est pas connu.
    sans_batiment: bool = False
    #: Ceux que personne n'a choisis pour une demande en cours.
    libres: int = 0
    #: Les demandes ouvertes qui attendent un badge de cette ligne.
    en_attente: int = 0
    bas: bool = False


def reserve(session: Session, type_cle: str) -> list:
    """Les badges en stock de ce type, les plus anciens d'abord."""
    modele = TYPES_ACCES[type_cle].modele
    return list(
        session.exec(
            select(modele)
            .where(
                *(col(getattr(modele, champ)).is_(None) for champ in DETENTEURS),
                modele.statut == StatutAcces.actif,
            )
            .order_by(modele.cree_le, modele.id)
        ).all()
    )


def est_en_stock(objet) -> bool:
    """PURE. La même question pour UN badge déjà lu."""
    detenu = any(getattr(objet, champ) for champ in DETENTEURS)
    return not detenu and objet.statut == StatutAcces.actif


def sortir_du_stock(objet) -> None:
    """Un badge sans lot dont le porteur s'en va — vente, compte supprimé — circule encore : il
    devient « suspendu », et ne se compte pas en réserve. Récupéré, le conseil le remet « actif »."""
    if est_en_stock(objet):
        objet.statut = StatutAcces.suspendu


def _batiment_ouvert(objet) -> Optional[int]:
    """Le bâtiment qu'ouvre ce Vigik, s'il n'y en a qu'un."""
    cibles = batiments_cibles(parse_json_perimetres(objet.perimetre_cible))
    return next(iter(cibles)) if len(cibles) == 1 else None


def batiments_du_stock(session: Session, reglages: Reglages) -> list[Batiment]:
    if reglages.stock_vigik != PAR_BATIMENT:
        return []
    return list(session.exec(select(Batiment).order_by(Batiment.numero, Batiment.id)).all())


def cle_du_lot(lot: Optional[Lot], type_cle: str, batiments: list[Batiment]) -> Cle:
    """La ligne de stock où se sert une demande faite pour ce lot."""
    if type_cle != VIGIK.cle or not batiments or lot is None:
        return type_cle, None
    return type_cle, ids_situants([lot]).get(lot.id)


def codes_pris(commande: CommandeAcces) -> list[str]:
    """PURE. Les codes choisis pour cette demande."""
    return liste_depuis_json(commande.codes_pris)


def codes_retenus(session: Session, sauf: Optional[int] = None) -> set[tuple[str, str]]:
    """`(type, code)` des badges choisis pour une demande ouverte, pas encore posés sur le lot."""
    posees = select(EtapeDemandeAcces.commande_id).where(
        EtapeDemandeAcces.etape == etapes.AFFECTATION
    )
    lignes = session.exec(
        select(CommandeAcces).where(
            CommandeAcces.statut == StatutCommande.en_attente,
            col(CommandeAcces.codes_pris).is_not(None),
            col(CommandeAcces.id).not_in(posees),
        )
    ).all()
    return {(c.type, code) for c in lignes if c.id != sauf for code in codes_pris(c)}


def disponibles(session: Session, commande: CommandeAcces, reglages: Reglages) -> list[str]:
    """Les codes que cette demande peut prendre, les plus anciens d'abord."""
    lot = session.get(Lot, commande.lot_id)
    _, batiment_id = cle_du_lot(lot, commande.type, batiments_du_stock(session, reglages))
    retenus = codes_retenus(session, sauf=commande.id)
    return [
        o.code
        for o in reserve(session, commande.type)
        if (commande.type, o.code) not in retenus
        and (batiment_id is None or _batiment_ouvert(o) == batiment_id)
    ]


def _en_attente(session: Session, batiments: list[Batiment]) -> dict[Cle, int]:
    """Combien de demandes ouvertes attendent encore leur badge, par ligne de stock."""
    servies = select(EtapeDemandeAcces.commande_id).where(EtapeDemandeAcces.etape == etapes.STOCK)
    demandes = session.exec(
        select(CommandeAcces).where(
            CommandeAcces.statut == StatutCommande.en_attente,
            col(CommandeAcces.id).not_in(servies),
        )
    ).all()
    lots = {lot.id: lot for lot in precharger(session, Lot, {d.lot_id for d in demandes})}
    total: dict[Cle, int] = {}
    for demande in demandes:
        cle = cle_du_lot(lots.get(demande.lot_id), demande.type, batiments)
        total[cle] = total.get(cle, 0) + 1
    return total


def _libelle_vigik(batiment: Batiment, langue: str) -> str:
    """« Vigik, bât. 2 »."""
    nom = libelle_batiment(batiment, langue=langue)
    return f"{messages_api.texte(VIGIK.libelle, langue)}, {nom[:1].lower()}{nom[1:]}"


def lignes(
    session: Session, langue: str = LANGUE_PAR_DEFAUT, reglages: Optional[Reglages] = None
) -> list[LigneStock]:
    """Le stock complet : les télécommandes, puis les Vigik."""
    reglages = reglages or lire(session)
    batiments = batiments_du_stock(session, reglages)
    comptes = {(s.type_acces, s.batiment_id) for s in session.exec(select(StockAcces)).all()}
    attendues = _en_attente(session, batiments)
    retenus = codes_retenus(session)

    def ligne(cle: Cle, libelle: str, objets: list, sans_batiment: bool = False) -> LigneStock:
        compte = cle in comptes and not sans_batiment
        nombre = len(objets)
        return LigneStock(
            type_acces=cle[0],
            batiment_id=cle[1],
            libelle=libelle,
            nombre=nombre,
            compte=compte,
            sans_batiment=sans_batiment,
            libres=sum((cle[0], o.code) not in retenus for o in objets),
            en_attente=attendues.get(cle, 0),
            bas=compte and nombre <= reglages.seuil,
        )

    sortie = [
        ligne(
            (TELECOMMANDE.cle, None),
            messages_api.texte("Télécommandes", langue),
            reserve(session, TELECOMMANDE.cle),
        )
    ]
    vigiks = reserve(session, VIGIK.cle)
    if not batiments:
        nom = messages_api.texte(VIGIK.libelle, langue)
        return [*sortie, ligne((VIGIK.cle, None), nom, vigiks)]
    par_batiment: dict[Optional[int], list] = {}
    for objet in vigiks:
        par_batiment.setdefault(_batiment_ouvert(objet), []).append(objet)
    sortie += [
        ligne((VIGIK.cle, b.id), _libelle_vigik(b, langue), par_batiment.get(b.id, []))
        for b in batiments
    ]
    orphelins = par_batiment.get(None, [])
    if orphelins or (VIGIK.cle, None) in attendues:
        nom = messages_api.texte("Vigik sans bâtiment", langue)
        sortie.append(ligne((VIGIK.cle, None), nom, orphelins, sans_batiment=True))
    return sortie


# ── L'entrée en stock ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CodeEcarte:
    """Un code laissé de côté, et pourquoi : `double`, `autre_case`, `en_stock`, `attribue`,
    `hors_service` (perdu ou suspendu, à personne)."""

    code: str
    motif: str
    #: Pour `autre_case`, la ligne de stock ; pour `attribue`, la personne — vide si inconnue ;
    #: pour `hors_service`, le statut.
    precision: str = ""


@dataclass(frozen=True)
class EntreeLue:
    type_acces: str
    batiment_id: Optional[int]
    nouveaux: list[str]
    ecartes: list[CodeEcarte]


def codes_du_texte(texte: str) -> list[str]:
    """PURE. Un code par ligne ; une virgule ou un point-virgule sépare aussi."""
    for separateur in ",;\t":
        texte = texte.replace(separateur, "\n")
    return [code for ligne in texte.splitlines() if (code := " ".join(ligne.split()))]


def _detenteurs(
    session: Session, type_cle: str, codes: set[str], langue: str
) -> dict[str, tuple[str, str]]:
    """`{code: (motif, précision)}` de ceux qui existent déjà, au registre ou dans un import.

    Une ligne du fichier jamais rattachée retient son code : le badge est chez celui qu'elle nomme.
    Celle d'un badge supprimé du registre l'a été (`resolu_le`), et ne retient plus rien."""
    type_acces = TYPES_ACCES[type_cle]
    modele = type_acces.modele
    objets = list(session.exec(select(modele).where(col(modele.code).in_(codes))).all())
    porteurs = colonne_porteurs(session, [o for o in objets if not est_en_stock(o)])

    def situation(objet) -> tuple[str, str]:
        if est_en_stock(objet):
            return "en_stock", ""
        if objet.lot_id or objet.user_id or objet.prestataire_id:
            return "attribue", porteurs[objet.id].nom
        return "hors_service", libelle_statut_acces(objet.statut, langue)

    connus = {o.code: situation(o) for o in objets}
    modele_import = type_acces.modele_import
    jamais_rattachees = session.exec(
        select(modele_import).where(
            col(type_acces.champ_code_import).in_(codes),
            modele_import.statut != StatutImport.ignore,
            col(modele_import.resolu_le).is_(None),
        )
    ).all()
    for ligne in jamais_rattachees:
        code = getattr(ligne, type_acces.colonne_code_import)
        if code not in connus and not ligne_en_stock(ligne):
            connus[code] = ("attribue", nom_du_fichier_affiche(ligne.nom_proprietaire))
    return connus


def analyser(
    session: Session, entrees: list[tuple[str, Optional[int], str]], langue: str = LANGUE_PAR_DEFAUT
) -> list[EntreeLue]:
    """Ce que chaque case ajouterait au stock, et ce qu'elle laisserait de côté. N'écrit rien."""
    lues = [(type_cle, bat, codes_du_texte(texte)) for type_cle, bat, texte in entrees]
    noms = {
        (ligne.type_acces, ligne.batiment_id): ligne.libelle
        for ligne in lignes(session, langue=langue)
    }
    connus = {
        type_cle: _detenteurs(
            session, type_cle, {c for t, _, cs in lues if t == type_cle for c in cs}, langue
        )
        for type_cle in {t for t, _, _ in lues}
    }
    vus: dict[tuple[str, str], Cle] = {}
    sortie = []
    for type_cle, batiment_id, codes in lues:
        nouveaux: list[str] = []
        ecartes: list[CodeEcarte] = []
        for code in codes:
            ailleurs = vus.get((type_cle, code))
            if ailleurs == (type_cle, batiment_id):
                ecartes.append(CodeEcarte(code, "double"))
            elif ailleurs is not None:
                ecartes.append(CodeEcarte(code, "autre_case", noms.get(ailleurs, "")))
            elif code in connus[type_cle]:
                ecartes.append(CodeEcarte(code, *connus[type_cle][code]))
            else:
                nouveaux.append(code)
            vus.setdefault((type_cle, code), (type_cle, batiment_id))
        sortie.append(EntreeLue(type_cle, batiment_id, nouveaux, ecartes))
    return sortie


def ajouter(session: Session, entrees: list[EntreeLue]) -> None:
    """Les codes neufs entrent au registre ; chaque case envoyée est comptée, même vide (0)."""
    deja = {(s.type_acces, s.batiment_id) for s in session.exec(select(StockAcces)).all()}
    for entree in entrees:
        type_acces = TYPES_ACCES[entree.type_acces]
        portes = [code_batiment(entree.batiment_id)] if entree.batiment_id else None
        for code in entree.nouveaux:
            objet = type_acces.modele(
                code=code, perimetre_cible=_acces_json(session, type_acces, portes, None, None)
            )
            session.add(objet)
            session.flush()
            synchroniser_import(session, type_acces, objet)
        if (entree.type_acces, entree.batiment_id) not in deja:
            session.add(StockAcces(type_acces=entree.type_acces, batiment_id=entree.batiment_id))
    session.flush()
    apres_mouvement(session)


# ── L'alerte ─────────────────────────────────────────────────────────────────


def apres_mouvement(session: Session) -> None:
    """Un badge vient d'entrer, de sortir ou d'être corrigé : le seuil est-il franchi ?

    La seule porte de l'alerte : tout geste qui change le registre l'appelle. La cloche sonne une
    fois au conseil quand un stock compté descend au seuil ; la remontée réarme.
    """
    session.flush()
    #  Verrouillés et relus : deux gestes au même instant se comptent l'un après l'autre, et la
    #  cloche ne sonne ni deux fois, ni jamais.
    suivis = (
        select(StockAcces)
        .order_by(StockAcces.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    comptes = {(s.type_acces, s.batiment_id): s for s in session.exec(suivis).all()}
    if (TELECOMMANDE.cle, None) not in comptes and reserve(session, TELECOMMANDE.cle):
        #  Les télécommandes en réserve viennent du site de gestion, par l'import : elles y ont
        #  été comptées. Personne n'a à les recompter ici.
        suivi = StockAcces(type_acces=TELECOMMANDE.cle)
        session.add(suivi)
        session.flush()
        comptes[(TELECOMMANDE.cle, None)] = suivi
    if not comptes:
        return
    reglages = lire(session)
    franchis: list[Cle] = []
    for ligne in lignes(session, langue=LANGUE_PAR_DEFAUT, reglages=reglages):
        suivi = comptes.get((ligne.type_acces, ligne.batiment_id))
        if suivi is None or ligne.sans_batiment:
            continue
        if ligne.bas and suivi.alerte_le is None:
            suivi.alerte_le = horloge.maintenant()
            franchis.append((ligne.type_acces, ligne.batiment_id))
        elif not ligne.bas and suivi.alerte_le is not None:
            suivi.alerte_le = None
        session.add(suivi)
    if franchis:
        _prevenir_le_conseil(session, reglages, franchis)


def _prevenir_le_conseil(session: Session, reglages: Reglages, franchis: list[Cle]) -> None:
    phrases = {
        langue: ", ".join(
            f"{ligne.libelle} ({ligne.nombre})"
            for ligne in lignes(session, langue=langue, reglages=reglages)
            if (ligne.type_acces, ligne.batiment_id) in franchis
        )
        for langue in LANGUES
    }
    for membre in membres_cs_ou_admin(session):
        sonner_systeme(
            session,
            "tache_du_conseil",
            destinataire_id=membre.id,
            type="vigik",
            titre="Stock de badges bas : c'est le moment de commander",
            corps=phrases[langue_des_envois(membre)],
            lien="/espace-cs/badges",
        )


def dernier_envoi(session: Session):
    """Quand le stock est parti au syndic pour la dernière fois ; `None` : jamais."""
    dates = [s.envoye_le for s in session.exec(select(StockAcces)).all() if s.envoye_le]
    return max(dates, default=None)


def noter_envoi(session: Session) -> None:
    for suivi in session.exec(select(StockAcces)).all():
        suivi.envoye_le = horloge.maintenant()
        session.add(suivi)


def codes_json(codes: list[str]) -> str:
    return json.dumps(codes, ensure_ascii=False)


__all__ = [
    "CodeEcarte",
    "EntreeLue",
    "LigneStock",
    "ajouter",
    "analyser",
    "apres_mouvement",
    "batiments_du_stock",
    "cle_du_lot",
    "codes_du_texte",
    "codes_json",
    "codes_pris",
    "codes_retenus",
    "dernier_envoi",
    "disponibles",
    "est_en_stock",
    "lignes",
    "noter_envoi",
    "reserve",
    "sortir_du_stock",
]
