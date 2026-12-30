"""« Remplacer » réimporte l'export des lots sans perdre ni créer un lot (#4086).

La case efface les lignes non résolues, puis relit le fichier. Pour une cave que l'acte
situe ailleurs que chez son propriétaire, ou une place dont le numéro existe deux fois, le
lien vers le lot n'est PAS dans le fichier : effacé avec la ligne, il ne se retrouvait plus,
et la résolution créait un second lot.

Jugé à l'état FINAL, après le rapprochement et la résolution que l'import enchaîne. Tout est
fictif.
"""

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.models.copropriete import Lot, TypeLot
from app.models.core import LotImport, RoleUtilisateur, StatutLotImport, UserLot
from app.routers.lots_imports import resoudre_import
from app.utils import export_imports as X
from app.utils import import_lots
from app.utils.resolution_lots import rapprocher_imports, resoudre_imports
from tests.aides_badges import _compte, _lier, lot_seme
from tests.aides_http import base_http, client_http
from tests.aides_xlsx import classeur
from tests.conftest import poser_quatre_batiments

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
EN_TETE = list(X.EN_TETES_LOTS)
#: Les deux statuts que « Remplacer » efface alors qu'un lot est connu.
LIES = (StatutLotImport.lot_lie, StatutLotImport.utilisateur_lie)


def _au_fichier(session, lot, nom, no, type_raw, batiment_id, statut=StatutLotImport.lot_lie):
    session.add(
        LotImport(
            batiment_id=batiment_id,
            numero=lot.numero,
            type_raw=type_raw,
            no_coproprietaire=no,
            nom_coproprietaire=nom,
            lot_id=lot.id,
            statut=statut,
        )
    )
    session.commit()


def _importer(session, contenu, remplacer=True) -> dict:
    """L'import, puis les deux étapes que la route enchaîne — les erreurs réunies."""
    stats = import_lots.importer_depuis_bytes(contenu, session, remplacer=remplacer)
    rapprocher_imports(session)
    session.flush()
    stats["erreurs"] = stats["erreurs"] + resoudre_imports(session)["erreurs"]
    session.commit()
    return stats


def _lots(session):
    return sorted((lot.id, lot.batiment_id or 0, lot.numero) for lot in session.exec(select(Lot)))


def _liens(session):
    return sorted(
        (li.user_id, li.lot_id, li.type_lien.value) for li in session.exec(select(UserLot))
    )


def _lignes(session):
    return sorted(
        (li.numero, li.batiment_id or 0, li.lot_id or 0, li.nom_coproprietaire or "")
        for li in session.exec(select(LotImport))
    )


@pytest.fixture()
def residence(session):
    """Un logement au bâtiment 1, sa cave que l'acte situe au 2, sa place située au 2."""
    b1, b2, *_ = poser_quatre_batiments(session)
    logement = lot_seme(session, "12", TypeLot.appartement, b1, etage=1)
    cave = lot_seme(session, "40", TypeLot.cave, b2)
    place = lot_seme(session, "90", TypeLot.parking, b2)
    return b1, b2, logement, cave, place


def _poser_les_lignes(session, residence, statut=StatutLotImport.lot_lie):
    b1, _b2, logement, cave, place = residence
    _au_fichier(session, logement, "DUPONT Jean", "C1", "AP", b1, statut)
    _au_fichier(session, cave, "DUPONT Jean", "C1", "CA", b1, statut)
    _au_fichier(session, place, "DUPONT Jean", "C1", "PS", None, statut)


@pytest.mark.parametrize("compte", [False, True], ids=["sans compte", "avec compte"])
@pytest.mark.parametrize("statut", LIES, ids=lambda s: s.value)
@pytest.mark.parametrize("remplacer", [False, True], ids=["ajouter", "remplacer"])
def test_reimporter_l_export_ne_change_rien(session, residence, remplacer, statut, compte):
    _poser_les_lignes(session, residence, statut)
    if compte:
        #  Un compte porte le nom du fichier : la résolution crée, si le lot manque.
        jean = _compte(session, "DUPONT")
        jean.prenom = "Jean"
        session.add(jean)
        for lot in residence[2:]:
            _lier(session, jean, lot)
        session.commit()
    avant = (_lots(session), _liens(session), _lignes(session), X.lignes_des_lots(session))

    stats = _importer(session, X.xlsx_des_lots(session), remplacer)

    assert stats["erreurs"] == []
    assert (
        _lots(session),
        _liens(session),
        _lignes(session),
        X.lignes_des_lots(session),
    ) == avant
    if remplacer:
        attendu = StatutLotImport.resolu if compte else StatutLotImport.lot_lie
        assert {li.statut for li in session.exec(select(LotImport))} == {attendu}


def test_le_compte_cree_apres_ne_cree_pas_de_seconde_cave(session, residence):
    """Le défaut tel qu'il se produisait : muet à l'import, il éclatait à l'inscription."""
    _poser_les_lignes(session, residence)
    lots = _lots(session)
    _importer(session, X.xlsx_des_lots(session))
    jean = _compte(session, "DUPONT")
    jean.prenom = "Jean"
    session.add(jean)
    session.commit()

    rapprocher_imports(session)
    session.flush()
    resoudre_imports(session, pour_user=jean)

    assert _lots(session) == lots


def test_le_fichier_du_syndic_retrouve_aussi_la_cave(session, residence):
    """Lui n'écrit pas le bâtiment de l'acte : la ligne se retrouve à sa place d'avant."""
    b1, _b2, _logement, cave, _place = residence
    _poser_les_lignes(session, residence)
    contenu = classeur(
        [
            EN_TETE,
            [b1, "12", "AP", "1ER", None, "C1", "DUPONT Jean"],
            ["", "40", "CA", "1SS", None, "C1", "DUPONT Jean"],
        ]
    )

    assert _importer(session, contenu)["erreurs"] == []

    ligne = session.exec(select(LotImport).where(LotImport.numero == "40")).one()
    assert (ligne.lot_id, ligne.statut) == (cave.id, StatutLotImport.lot_lie)
    #  Absente du fichier, la place n'a plus de ligne : « Remplacer » remplace toujours.
    assert not session.exec(select(LotImport).where(LotImport.numero == "90")).all()


def test_deux_caves_du_meme_numero_gardent_chacune_la_leur(session, residence):
    """Le bâtiment du propriétaire désigne la cave d'un AUTRE : y lier donnerait son accès."""
    b1, _b2, _logement, cave, _place = residence
    voisine = lot_seme(session, "40", TypeLot.cave, b1)
    voisin = lot_seme(session, "13", TypeLot.appartement, b1)
    _au_fichier(session, voisin, "MOREL Paul", "C2", "AP", b1)
    _au_fichier(session, voisine, "MOREL Paul", "C2", "CA", b1)
    _au_fichier(session, residence[2], "DUPONT Jean", "C1", "AP", b1)
    _au_fichier(session, cave, "DUPONT Jean", "C1", "CA", residence[1])

    assert _importer(session, X.xlsx_des_lots(session))["erreurs"] == []

    caves = session.exec(select(LotImport).where(LotImport.numero == "40")).all()
    assert {li.lot_id: li.nom_coproprietaire for li in caves} == {
        voisine.id: "MOREL Paul",
        cave.id: "DUPONT Jean",
    }


@pytest.mark.parametrize("liee", [0, 1], ids=["la première", "la seconde"])
def test_deux_places_du_meme_numero_n_en_font_pas_une_troisieme(session, residence, liee):
    b1, _b2, _logement, _cave, place = residence
    places = [lot_seme(session, "90", TypeLot.parking, b1), place]
    _au_fichier(session, places[liee], "DUPONT Jean", "C1", "PS", None)
    paul = _compte(session, "MOREL")
    paul.prenom = "Paul"
    session.add(paul)
    _lier(session, paul, places[1 - liee])
    lots, liens = _lots(session), _liens(session)

    _importer(session, X.xlsx_des_lots(session))

    assert (_lots(session), _liens(session)) == (lots, liens)
    ligne = session.exec(select(LotImport).where(LotImport.numero == "90")).one()
    assert (ligne.lot_id, ligne.nom_coproprietaire) == (places[liee].id, "DUPONT Jean")


def test_une_place_ambigue_se_signale_au_lieu_d_en_creer_une(session, residence):
    lot_seme(session, "90", TypeLot.parking, residence[0])
    paul = _compte(session, "MOREL")
    paul.prenom = "Paul"
    session.add(paul)
    session.commit()
    lots = _lots(session)

    contenu = classeur([EN_TETE, ["P", "90", "PS", "2SS", None, "C2", "MOREL Paul"]])
    stats = _importer(session, contenu, remplacer=False)

    assert (len(stats["erreurs"]), _lots(session), _liens(session)) == (1, lots, [])


def test_un_autre_proprietaire_ne_recoit_pas_la_cave_il_se_signale(session, residence):
    """Le fichier nomme un autre propriétaire : ni lien deviné, ni seconde cave, ni perte."""
    b1, b2, _logement, cave, _place = residence
    _poser_les_lignes(session, residence)
    anne = _compte(session, "DURAND")
    anne.prenom = "Anne"
    session.add(anne)
    session.commit()
    lots = _lots(session)
    contenu = classeur(
        [
            EN_TETE,
            [b1, "13", "AP", "1ER", None, "C3", "DURAND Anne"],
            [b2, "40", "CA", "1SS", None, "C3", "DURAND Anne"],
        ]
    )

    stats = _importer(session, contenu)

    assert len(stats["erreurs"]) == 1 and "40" in stats["erreurs"][0]
    assert "DURAND" not in stats["erreurs"][0]
    assert [lot for lot in _lots(session) if lot[2] == "40"] == [
        lot for lot in lots if lot[2] == "40"
    ]
    assert not session.exec(select(UserLot).where(UserLot.lot_id == cave.id)).all()
    ligne = session.exec(select(LotImport).where(LotImport.numero == "40")).one()
    assert (ligne.lot_id, ligne.nom_coproprietaire) == (cave.id, "DUPONT Jean")


def test_resoudre_une_place_ambigue_a_la_main_demande_le_lot(session, residence):
    """Le bouton « Résoudre » d'une ligne : un refus qui dit quoi faire, jamais une 500."""
    lot_seme(session, "90", TypeLot.parking, residence[0])
    ligne = LotImport(numero="90", type_raw="PS", nom_coproprietaire="MOREL Paul")
    session.add(ligne)
    session.commit()
    lots = _lots(session)

    with pytest.raises(HTTPException) as refus:
        resoudre_import(ligne.id, session, None)

    assert (refus.value.status_code, _lots(session)) == (409, lots)

    ligne.lot_id = residence[4].id
    session.add(ligne)
    session.commit()
    assert resoudre_import(ligne.id, session, None)["lot_id"] == residence[4].id


@pytest.mark.parametrize("remplacer", [False, True], ids=["ajouter", "remplacer"])
def test_la_cave_liee_a_la_main_ne_passe_pas_a_celle_du_voisin(session, residence, remplacer):
    """Le fichier du syndic ne dit pas le bâtiment de la cave : son emplacement tombe sur
    celle d'un voisin. La ligne garde le lot qu'on lui a choisi, et n'ouvre pas l'autre."""
    b1, _b2, _logement, cave, _place = residence
    voisine = lot_seme(session, "40", TypeLot.cave, b1)
    _poser_les_lignes(session, residence)
    jean = _compte(session, "DUPONT")
    jean.prenom = "Jean"
    session.add(jean)
    session.commit()
    contenu = classeur(
        [
            EN_TETE,
            [b1, "12", "AP", "1ER", None, "C1", "DUPONT Jean"],
            ["", "40", "CA", "1SS", None, "C1", "DUPONT Jean"],
        ]
    )

    _importer(session, contenu, remplacer)

    ouverts = {li.lot_id for li in session.exec(select(UserLot).where(UserLot.user_id == jean.id))}
    assert voisine.id not in ouverts
    ligne = session.exec(select(LotImport).where(LotImport.numero == "40")).one()
    assert ligne.lot_id == cave.id


@pytest.mark.parametrize("remplacer", [False, True], ids=["ajouter", "remplacer"])
def test_une_cave_sans_ligne_d_import_ne_se_double_pas(session, residence, remplacer):
    """L'export écrit aussi les lots que l'état descriptif ou l'administration a créés."""
    b1, _b2, logement, cave, _place = residence
    _au_fichier(session, logement, "DUPONT Jean", "C1", "AP", b1)
    jean = _compte(session, "DUPONT")
    jean.prenom = "Jean"
    session.add(jean)
    for lot in (logement, cave):
        _lier(session, jean, lot)
    lots, liens = _lots(session), _liens(session)

    assert _importer(session, X.xlsx_des_lots(session), remplacer)["erreurs"] == []

    assert (_lots(session), _liens(session)) == (lots, liens)


@pytest.mark.parametrize("remplacer", [False, True], ids=["ajouter", "remplacer"])
def test_un_numero_ecrit_avec_des_zeros_designe_le_meme_lot(session, residence, remplacer):
    """« 012 » est le lot 12, comme pour l'état descriptif : un second lot naissait (#4368)."""
    b1, _b2, logement, cave, place = residence
    _poser_les_lignes(session, residence)
    lots = _lots(session)
    contenu = classeur(
        [
            EN_TETE,
            [b1, "012", "AP", "1ER", None, "C1", "DUPONT Jean"],
            ["", "0040", "CA", "1SS", None, "C1", "DUPONT Jean"],
            ["P", "090", "PS", "", "", "C1", "DUPONT Jean"],
        ]
    )

    assert _importer(session, contenu, remplacer)["erreurs"] == []

    assert _lots(session) == lots
    lignes = [li.lot_id for li in session.exec(select(LotImport))]
    assert sorted(lignes) == sorted([logement.id, cave.id, place.id])


def test_par_la_route_rien_ne_change_et_l_ambigu_se_dit():
    """Le téléversement tel que l'écran l'appelle, et la réponse qu'il affiche."""
    with base_http() as moteur:
        with Session(moteur) as s:
            b1, b2, *_ = poser_quatre_batiments(s)
            logement = lot_seme(s, "12", TypeLot.appartement, b1, etage=1)
            cave = lot_seme(s, "40", TypeLot.cave, b2)
            place = lot_seme(s, "90", TypeLot.parking, b2)
            _poser_les_lignes(s, (b1, b2, logement, cave, place))
            jean = _compte(s, "DUPONT")
            jean.prenom = "Jean"
            s.add(jean)
            for lot in (logement, cave, place):
                _lier(s, jean, lot)
            s.commit()
            avant = (_lots(s), _liens(s))
        admin, _ = client_http(moteur, RoleUtilisateur.admin)

        def televerser(contenu):
            return admin.post(
                "/lots/admin/imports/upload",
                params={"remplacer": True},
                files={"file": ("lots.xlsx", contenu, XLSX)},
            )

        reponse = televerser(admin.get("/lots/admin/imports/export.xlsx").content)
        assert (reponse.status_code, reponse.json()["erreurs"]) == (201, [])
        with Session(moteur) as s:
            assert (_lots(s), _liens(s)) == avant
            for batiment in (b1, b2):
                lot_seme(s, "91", TypeLot.parking, batiment)
            lots = _lots(s)
        reponse = televerser(classeur([EN_TETE, ["P", "91", "PS", "", "", "C1", "DUPONT Jean"]]))
        assert len(reponse.json()["erreurs"]) == 1 and "91" in reponse.json()["erreurs"][0]
        with Session(moteur) as s:
            assert _lots(s) == lots
