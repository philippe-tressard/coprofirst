"""L'export au format d'import, prouvé en le réinjectant dans son importeur (#4030).

« Au même format » ne se juge pas à la lecture des en-têtes : l'export est relu par
l'importeur que l'administration emploie, et ce qui en sort est comparé à ce que
l'application savait.

Deux réimports, deux risques :

- sur une base NEUVE, chaque donnée doit revenir (type, étage, lot d'un badge, tantièmes) ;
- sur la MÊME base, rien ne doit s'ajouter — ni ligne en attente, ni second lot — et un
  badge remis au locataire doit le rester.

Tout est fictif.
"""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl
import pytest
from sqlmodel import Session, select

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Lot, NatureLot, TypeLot
from app.models.core import (
    LotImport,
    RoleUtilisateur,
    StatutAcces,
    StatutImport,
    StatutLotImport,
    TelecommandeImport,
    UserLot,
    VigikImport,
)
from app.models.prestataires import Prestataire
from app.utils import export_imports as X
from app.utils import import_lots, import_telecommandes, import_vigiks
from app.utils.etat_descriptif import FEUILLE_CLES, lire, lire_descriptions
from app.utils.etat_descriptif_application import appliquer, poser
from app.utils.etat_descriptif_export import xlsx_de_l_etat_descriptif
from app.utils.import_xlsx import (
    etage_de_lot,
    feuille_du_classeur,
    lignes_du_classeur,
    mention_d_etage,
    mention_de_type,
    type_de_lot,
)
from app.utils.lot_des_imports import trouveur_de_lot
from app.utils.resolution_lots import (
    index_des_lots,
    lot_de_import,
    rapprocher_imports,
    resoudre_imports,
)
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_badges import _badge, _bail, _compte, _lier, _ligne
from tests.aides_base import moteur_de_test
from tests.aides_http import base_http, client_http
from tests.conftest import poser_quatre_batiments


@pytest.fixture()
def neuve():
    """Une SECONDE base, avec les mêmes bâtiments : celle où l'on réimporte."""
    with Session(moteur_de_test()) as s:
        poser_quatre_batiments(s)
        s.commit()
        yield s


def _lot(session, numero, type_lot, batiment_id=None, **champs) -> Lot:
    lot = Lot(numero=numero, type=type_lot, batiment_id=batiment_id, **champs)
    session.add(lot)
    session.commit()
    session.refresh(lot)
    return lot


def _au_fichier(session, lot, nom, no="C1", type_raw="AP", batiment_id=None) -> LotImport:
    ligne = LotImport(
        batiment_id=batiment_id,
        numero=lot.numero,
        type_raw=type_raw,
        no_coproprietaire=no,
        nom_coproprietaire=nom,
        lot_id=lot.id,
        statut=StatutLotImport.resolu,
    )
    session.add(ligne)
    session.commit()
    return ligne


def _par_code(session, type_acces) -> dict:
    """`{code: les colonnes qui le précèdent}`."""
    return {li[-1]: li[:-1] for li in X.lignes_des_badges(session, type_acces)}


# ── Les mentions : chacune se relit ──────────────────────────────────────────


@pytest.mark.parametrize("etage", [None, *range(-6, 51)])
def test_chaque_etage_ecrit_se_relit(etage):
    assert etage_de_lot(mention_d_etage(etage)) == etage


@pytest.mark.parametrize(
    "lot, origine, attendue",
    [
        (Lot(numero="1", type=TypeLot.parking), None, "PS"),
        (Lot(numero="1", type=TypeLot.cave), "CA", "CA"),
        (Lot(numero="1", type=TypeLot.appartement, type_appartement="T3"), None, "T3"),
        (Lot(numero="1", type=TypeLot.appartement), None, "AP"),
        #  La mention d'origine dit encore vrai : elle reste.
        (Lot(numero="1", type=TypeLot.appartement), "DIV", "DIV"),
        #  Elle ne dit plus vrai : l'application l'emporte.
        (Lot(numero="1", type=TypeLot.appartement, type_appartement="T4"), "T3", "T4"),
        (Lot(numero="1", type=TypeLot.appartement, nature=NatureLot.commerce), None, "LC"),
    ],
)
def test_chaque_type_ecrit_se_relit(lot, origine, attendue):
    mention = mention_de_type(lot, origine)
    assert mention == attendue
    assert type_de_lot(mention) == (lot.type, lot.type_appartement)


# ── Les lots ─────────────────────────────────────────────────────────────────


def test_les_lots_reviennent_sur_une_base_neuve(session, neuve):
    b1, b2, *_ = poser_quatre_batiments(session)
    logement = _lot(session, "12", TypeLot.appartement, b1, type_appartement="T3", etage=7)
    _lot(session, "40", TypeLot.cave, b2, etage=-1)
    #  L'acte situe la place dans un bâtiment : l'import, lui, n'en lit pas.
    _lot(session, "90", TypeLot.parking, b2, etage=-2, numero_usage="5 & 6")
    _au_fichier(session, logement, "DUPONT Jean ; Marie", type_raw="T3", batiment_id=b1)
    #  Une ligne du fichier sans lot dans l'application, et une que l'admin a écartée.
    session.add(LotImport(batiment_id=b2, numero="13", type_raw="ST", nom_coproprietaire="LUNE"))
    session.add(
        LotImport(batiment_id=b2, numero="14", type_raw="ST", statut=StatutLotImport.ignore)
    )
    session.commit()

    stats = import_lots.importer_depuis_bytes(X.xlsx_des_lots(session), neuve)

    assert (stats["importes"], stats["ignores"], stats["erreurs"]) == (4, 0, [])
    lues = {li.numero: li for li in neuve.exec(select(LotImport)).all()}
    assert set(lues) == {"12", "13", "40", "90"}
    assert (lues["12"].batiment_id, lues["12"].type_raw, lues["12"].etage_raw) == (b1, "T3", "7EME")
    assert (lues["12"].no_coproprietaire, lues["12"].nom_coproprietaire) == (
        "C1",
        "DUPONT Jean ; Marie",
    )
    assert (lues["40"].batiment_id, etage_de_lot(lues["40"].etage_raw)) == (b2, -1)
    assert (lues["90"].batiment_id, type_de_lot(lues["90"].type_raw)[0]) == (None, TypeLot.parking)


def test_reimporter_les_lots_n_ajoute_rien_meme_une_cave_situee_ailleurs(session):
    """La cave d'un copropriétaire du bâtiment 1, que l'acte situe au 2 : la règle du syndic
    (« le bâtiment de son propriétaire ») la croirait neuve, et créerait un second lot."""
    b1, b2, *_ = poser_quatre_batiments(session)
    logement = _lot(session, "12", TypeLot.appartement, b1)
    cave = _lot(session, "40", TypeLot.cave, b2)
    place = _lot(session, "90", TypeLot.parking, b2)
    _au_fichier(session, logement, "DUPONT Jean", batiment_id=b1)
    _au_fichier(session, cave, "DUPONT Jean", type_raw="CA", batiment_id=b1)
    _au_fichier(session, place, "DUPONT Jean", type_raw="PS")

    stats = import_lots.importer_depuis_bytes(X.xlsx_des_lots(session), session)

    assert (stats["importes"], stats["doublons"]) == (0, 3)


def test_reimporter_des_lots_enrichis_ne_cree_ni_lot_ni_lien(session):
    """Jugé à l'état FINAL, après le rapprochement et la résolution que l'import enchaîne.

    Des lots que le fichier d'origine ne connaît pas (une place et une cave que l'acte situe
    dans un bâtiment) et un logement vendu : leurs lignes entrent, et retrouvent leur lot.
    """
    b1, b2, *_ = poser_quatre_batiments(session)
    vendu = _lot(session, "12", TypeLot.appartement, b1)
    _au_fichier(session, vendu, "ANCIEN Luc", batiment_id=b1)
    acquereur = _compte(session, "Durand")
    _lier(session, acquereur, vendu, "bailleur")
    for lot in (
        _lot(session, "13", TypeLot.appartement, b2),
        _lot(session, "40", TypeLot.cave, b2),
        _lot(session, "90", TypeLot.parking, b2),
        _lot(session, "91", TypeLot.parking),
    ):
        _lier(session, acquereur, lot)

    def etat():
        return (
            sorted((lot.batiment_id or 0, lot.numero) for lot in session.exec(select(Lot)).all()),
            sorted(
                (li.user_id, li.lot_id, li.type_lien.value, li.actif)
                for li in session.exec(select(UserLot)).all()
            ),
        )

    avant = etat()
    stats = import_lots.importer_depuis_bytes(X.xlsx_des_lots(session), session)
    assert (stats["importes"], stats["doublons"], stats["erreurs"]) == (4, 1, [])
    rapprocher_imports(session)
    session.flush()
    assert resoudre_imports(session)["erreurs"] == []
    session.flush()

    assert etat() == avant
    assert all(li.lot_id for li in session.exec(select(LotImport)).all())


def test_deux_places_du_meme_numero_ne_se_devinent_pas(session):
    """Un lien posé sur la mauvaise place donnerait accès au lot d'un autre."""
    b1, b2, *_ = poser_quatre_batiments(session)
    for b in (b1, b2):
        _lot(session, "90", TypeLot.parking, b)
    assert (None, "90") not in index_des_lots(session)


def test_le_nom_du_coproprietaire_suit_l_application(session):
    b1, *_ = poser_quatre_batiments(session)
    attendus = {}
    martin, durand, soleil = (_compte(session, n) for n in ("Martin", "Durand", "Soleil"))
    for u, prenom in ((martin, "Alix"), (durand, "Zoé"), (soleil, "Paul")):
        u.prenom = prenom
        session.add(u)
    soleil.societe = "SCI Les Pins"

    def cas(numero, au_fichier, comptes, attendu):
        lot = _lot(session, numero, TypeLot.appartement, b1)
        if au_fichier is not None:
            _au_fichier(session, lot, au_fichier, no=f"N{numero}")
        for compte, lien in comptes:
            _lier(session, compte, lot, lien)
        attendus[numero] = attendu

    cas("1", "MARTIN Alix ; Rose", [(martin, "propriétaire")], ("N1", "MARTIN Alix ; Rose"))
    cas(
        "2",
        "MARTIN Alix",
        [(martin, "propriétaire"), (durand, "propriétaire")],
        ("N2", "MARTIN Alix ; DURAND Zoé"),
    )
    #  Une vente : ni le nom ni le numéro de l'ancien copropriétaire.
    cas("3", "ANCIEN Luc", [(durand, "bailleur")], (None, "DURAND Zoé"))
    cas("4", "ANCIEN Luc", [], ("N4", "ANCIEN Luc"))
    cas("5", None, [(martin, "propriétaire")], (None, "MARTIN Alix"))
    cas("6", "SCI LES PINS", [(soleil, "propriétaire")], ("N6", "SCI LES PINS"))
    #  Ni un locataire ni un mandataire n'est copropriétaire.
    cas("7", "ANCIEN Luc", [(durand, "locataire"), (martin, "mandataire")], ("N7", "ANCIEN Luc"))
    cas("8", None, [], (None, None))

    assert {li[1]: (li[5], li[6]) for li in X.lignes_des_lots(session)} == attendus


# ── Les badges ───────────────────────────────────────────────────────────────


def _parc(session):
    """Un logement et une place, trois lots de badges : placés, en réserve, d'une entreprise."""
    b1, *_ = poser_quatre_batiments(session)
    session.commit()
    logement = _lot(session, "12", TypeLot.appartement, b1)
    place = _lot(session, "90", TypeLot.parking)
    _au_fichier(session, logement, "DUPONT Jean", batiment_id=b1)
    _au_fichier(session, place, "DUPONT Jean", type_raw="PS")
    entreprise = Prestataire(nom="Net et Clair", specialite="menage")
    session.add(entreprise)
    session.commit()
    for type_acces, lot in ((VIGIK, logement), (TELECOMMANDE, place)):
        _badge(session, type_acces, code="719869E08", lot=lot)
        _badge(session, type_acces, code="RESERVE")
        _badge(session, type_acces, code="PERDU", lot=lot, statut=StatutAcces.perdu)
        _badge(session, type_acces, code="MENAGE").prestataire_id = entreprise.id
    session.commit()
    return logement, place


@pytest.mark.parametrize(
    "type_acces, importeur",
    [(VIGIK, import_vigiks), (TELECOMMANDE, import_telecommandes)],
    ids=["vigik", "telecommande"],
)
def test_les_badges_reviennent_et_retrouvent_leur_lot(session, neuve, type_acces, importeur):
    _parc(session)
    #  Ce que le parc n'a pas encore : une ligne à rattacher, une que l'import écarte de
    #  lui-même, une que l'administration a écartée à la main.
    _ligne(session, type_acces, code="ATTEND", nom="LUNE Rose")
    for code, nom in (("MAIRIE", "0. ACCES MAIRIE"), ("ECARTE", "ERREUR DE SAISIE")):
        _ligne(session, type_acces, code=code, nom=nom).statut = StatutImport.ignore
    session.commit()

    import_lots.importer_depuis_bytes(X.xlsx_des_lots(session), neuve)
    for li in neuve.exec(select(LotImport)).all():
        li.lot_id = lot_de_import(neuve, li).id
    neuve.commit()
    contenu = X.xlsx_des_badges(session, type_acces)
    stats = importeur.importer_depuis_bytes(contenu, neuve)

    assert (stats["importes"], stats["ignores"]) == (4, 1), stats
    lignes = {
        getattr(li, type_acces.colonne_code_import): li
        for li in neuve.exec(select(type_acces.modele_import)).all()
    }
    assert set(lignes) == {"719869E08", "RESERVE", "MENAGE", "ATTEND", "MAIRIE"}, (
        "un badge perdu ou une ligne écartée à la main ne s'exporte pas"
    )
    from app.utils.resolution_acces import en_stock

    assert en_stock(lignes["RESERVE"]) and lignes["MENAGE"].nom_proprietaire == "Net et Clair"
    place = lignes["719869E08"]
    trouveur_de_lot(type_acces, neuve)(place)
    lot = neuve.get(Lot, place.lot_id)
    assert (lot.numero, lot.type.value) == {
        VIGIK: ("12", "appartement"),
        TELECOMMANDE: ("90", "parking"),
    }[type_acces]


def test_reimporter_les_badges_n_ajoute_que_la_reserve(session):
    """Le copropriétaire a changé de nom depuis l'import : les lignes d'origine ne se
    reconnaissent plus au nom, et c'est le parc qui doit les arrêter."""
    logement, place = _parc(session)
    acquereur = _compte(session, "Durand")
    for lot in (logement, place):
        _lier(session, acquereur, lot)
    for type_acces, importeur, modele in (
        (VIGIK, import_vigiks, VigikImport),
        (TELECOMMANDE, import_telecommandes, TelecommandeImport),
    ):
        lot = logement if type_acces is VIGIK else place
        _ligne(session, type_acces, code="719869E08", lot=lot, nom="DUPONT Jean")
        contenu = X.xlsx_des_badges(session, type_acces)
        assert _par_code(session, type_acces)["719869E08"][-2].startswith("DURAND")
        stats = importeur.importer_depuis_bytes(contenu, session)
        assert (stats["importes"], stats["doublons"]) == (1, 2), stats
        assert {li.nom_proprietaire for li in session.exec(select(modele)).all()} == {
            "DUPONT Jean",
            "STOCK",
        }


def test_le_locataire_est_celui_du_bail_en_cours_jamais_celui_du_fichier_d_avant(session):
    logement, _ = _parc(session)
    bailleur, locataire = _compte(session, "Dupont"), _compte(session, "Nouveau")
    li = _ligne(session, VIGIK, code="719869E08", lot=logement, nom="DUPONT Jean")
    li.nom_locataire = "PARTI Luc"
    session.commit()
    assert _par_code(session, VIGIK)["719869E08"][-1] == "PARTI Luc"

    bail = _bail(session, logement, bailleur, locataire)
    locataire.prenom = "Zoé"
    session.commit()
    assert _par_code(session, VIGIK)["719869E08"][-1] == "NOUVEAU Zoé", "l'ordre du fichier"

    #  Un locataire saisi par le conseil, sans compte (#3778).
    bail.locataire_id, bail.locataire_nom, bail.locataire_prenom = None, "Arrivant", "Paul"
    session.commit()
    assert _par_code(session, VIGIK)["719869E08"][-1] == "ARRIVANT Paul"

    from app.models.core import StatutBail

    bail.statut = StatutBail.termine
    session.add(bail)
    session.commit()
    assert _par_code(session, VIGIK)["719869E08"][-1] is None


def test_un_code_reste_du_texte_et_un_nom_n_est_jamais_une_formule(session):
    b1, *_ = poser_quatre_batiments(session)
    lot = _lot(session, "12", TypeLot.appartement, b1)
    _au_fichier(session, lot, '=HYPERLINK("x")')
    _badge(session, VIGIK, code="719869E08", lot=lot)
    for contenu in (X.xlsx_des_badges(session, VIGIK), X.xlsx_des_lots(session)):
        cellules = [
            c
            for ligne in openpyxl.load_workbook(io.BytesIO(contenu)).active.iter_rows()
            for c in ligne
        ]
        assert not [c for c in cellules if c.data_type == "f"]
        assert '=HYPERLINK("x")' in [c.value for c in cellules]
    (code,) = [c for c in openpyxl_colonne(X.xlsx_des_badges(session, VIGIK), 5)]
    assert (code.value, code.data_type, code.number_format) == ("719869E08", "s", "@")


def openpyxl_colonne(contenu, rang):
    feuille = openpyxl.load_workbook(io.BytesIO(contenu)).active
    return [feuille.cell(row=r, column=rang) for r in range(2, feuille.max_row + 1)]


# ── L'état descriptif ────────────────────────────────────────────────────────


def _rejouer(session, contenu):
    poser(
        session,
        lignes_du_classeur(contenu),
        lire_descriptions(feuille_du_classeur(contenu, FEUILLE_CLES)),
    )
    return appliquer(session)


def test_l_etat_descriptif_se_reapplique_sans_rien_changer(session):
    #  Aucune circulation : elle demande l'arbre des périmètres, qu'une base neuve n'a pas ;
    #  `test_etat_descriptif.py` l'éprouve sur la base de l'application.
    b1, b2, *_ = poser_quatre_batiments(session)
    for b, lettre in ((b1, "X"), (b2, "Y")):
        session.get(Batiment, b).lettre_rcp = lettre
    logement = _lot(session, "901", TypeLot.appartement, b1, type_appartement="T2")
    _lot(session, "902", TypeLot.cave, b1)
    _lot(session, "951", TypeLot.appartement, b2)
    poser(
        session,
        [
            ("Lot", "Bâtiment", "Nature", "Numéro usage", "Niveau", "Lot origine", "Source")
            + ("Générales /100", "Escalier A' /10"),
            ("901", "X", "Appartement", "66", "7EME", None, None, 50, 4),
            ("902", "Y", "Cave", "C7", "1SS", None, None, 20, None),
            #  Un lot divisé : hors de l'application, ses tantièmes comptent toujours.
            ("950", "Y", "Appartement", None, "1ER", None, None, 30, 6),
            ("951", "Y", "Appartement", None, "1ER", "950", "acte du 01/01/2020", None, None),
        ],
        {"generales": "Le sol"},
    )
    appliquer(session)
    #  Une porte corrigée à l'écran, après l'import : c'est elle qui s'exporte.
    logement.numero_usage = "86"
    session.add(logement)
    session.flush()

    contenu = xlsx_de_l_etat_descriptif(session)
    lu = lire(lignes_du_classeur(contenu))
    par_lot = {ligne.lot: ligne for ligne in lu.lignes}
    assert not lu.erreurs and list(par_lot) == ["901", "902", "950", "951"]
    assert (par_lot["901"].numero_usage, par_lot["901"].niveau) == ("86", "7EME")
    #  Le mot de l'acte est rendu tel quel ; une simple nature (« Cave ») ne se garde pas (#3959).
    assert par_lot["901"].nature == "Appartement"
    assert (par_lot["902"].batiment, par_lot["902"].nature) == ("Y", "cave")
    assert (par_lot["951"].lot_origine, par_lot["951"].source) == ("950", "acte du 01/01/2020")
    assert [(c.code, c.denominateur) for c in lu.cles] == [
        ("generales", 100),
        ("escalier-a-prime", 10),
    ]
    assert sum(ligne.quotes.get("generales", 0) for ligne in lu.lignes) == 100

    avant = {(p.lot_id, p.cle_id): p.numerateur for p in session.exec(select(QuotePartLot)).all()}
    bilan = _rejouer(session, contenu)
    assert (bilan["lots"], bilan["cles_creees"], bilan["quotes_modifiees"]) == (3, 0, 0)
    assert avant == {
        (p.lot_id, p.cle_id): p.numerateur for p in session.exec(select(QuotePartLot)).all()
    }
    assert session.get(Lot, logement.id).numero_usage == "86"
    generales = session.exec(select(CleDeCharges).where(CleDeCharges.code == "generales")).one()
    assert generales.description == "Le sol"


def test_sans_etat_descriptif_applique_l_export_est_un_gabarit_deja_rempli(session):
    b1, *_ = poser_quatre_batiments(session)
    _lot(session, "12", TypeLot.appartement, b1, etage=2)
    lu = lire(lignes_du_classeur(xlsx_de_l_etat_descriptif(session)))
    (ligne,) = lu.lignes
    assert (ligne.lot, ligne.batiment, ligne.nature, ligne.niveau) == (
        "12",
        "1",
        "logement",
        "2EME",
    )
    assert lu.cles == [] and not lu.erreurs


@pytest.mark.parametrize(
    "fichier, en_tetes",
    [
        ("lib/components/OngletImportLots.svelte", X.EN_TETES_LOTS),
        ("lib/imports-acces.ts", X.EN_TETES_VIGIK),
        ("lib/imports-acces.ts", X.EN_TETES_TELECOMMANDES),
    ],
    ids=["lots", "vigik", "telecommandes"],
)
def test_l_export_ecrit_les_colonnes_que_l_ecran_annonce(fichier, en_tetes):
    """L'écran dit les colonnes attendues ; l'export doit porter les mêmes, dans l'ordre."""
    source = (Path(__file__).resolve().parents[2] / "front/src" / fichier).read_text("utf-8")
    assert f"'{' | '.join(en_tetes)}'" in source


# ── Les routes ───────────────────────────────────────────────────────────────

ROUTES = {
    "/lots/admin/imports/export.xlsx": (200, X.EN_TETES_LOTS),
    "/lots/admin/etat-descriptif/export.xlsx": (200, None),
    "/acces/admin/imports-export/vigik": (403, X.EN_TETES_VIGIK),
    "/acces/admin/imports-export/telecommande": (403, X.EN_TETES_TELECOMMANDES),
}


@pytest.mark.parametrize("chemin", ROUTES)
def test_chaque_export_se_telecharge_et_se_refuse_comme_son_import(chemin):
    pour_le_conseil, en_tetes = ROUTES[chemin]
    with base_http() as moteur:
        admin, _ = client_http(moteur, RoleUtilisateur.admin)
        reponse = admin.get(chemin)
        assert reponse.status_code == 200, reponse.text
        assert ".xlsx" in reponse.headers["content-disposition"]
        if en_tetes:
            assert lignes_du_classeur(reponse.content)[0] == tuple(en_tetes)
        conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        assert conseil.get(chemin).status_code == pour_le_conseil
        resident, _ = client_http(moteur, RoleUtilisateur.propriétaire)
        assert resident.get(chemin).status_code == 403
