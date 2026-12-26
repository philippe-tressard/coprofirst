"""Après une vente, le nom de l'ancien fichier du syndic ne sert plus (#4128).

La règle est `utils/vente_depuis_fichier`. Ces tests la tiennent chez chacun de ses lecteurs,
et refusent un module neuf qui lirait le nom du fichier des lots sans la poser.
"""

from __future__ import annotations

import ast
import json
from datetime import timedelta

import pytest
from sqlmodel import select

from app.models.copropriete import TypeLot
from app.models.core import LotImport, StatutLotImport, StatutUtilisateur, TypeLien, UserLot
from app.routers.acces.imports_vigik import lots_a_choisir
from app.routers.admin.fiches_assemblage import fiche_de_soi
from app.routers.lots_imports import list_imports
from app.utils import horloge
from app.utils.annuaire import rapprochement
from app.utils.auto_match_service import _auto_match_lots, count_lots_for_user
from app.utils.purge_ventes import effacer_les_ventes_echues
from app.utils.lot_des_imports import lots_du_nom, nom_du_fichier_par_lot
from app.utils.resolution_lots import rapprocher_imports, resoudre_imports
from app.utils.vente_depuis_fichier import lecteur_des_perimees
from tests.aides_badges import _compte, _lier, lot_seme
from tests.aides_sources import modules_app
from tests.aides_vente import liens_du_lot, vendre
from tests.conftest import poser_quatre_batiments

HIER = timedelta(days=1)


@pytest.fixture()
def bat(session):
    return poser_quatre_batiments(session)[0]


def _au_fichier(session, bat, numero, nom, *, statut=StatutLotImport.resolu, importe_le=None):
    """Un lot et sa ligne du fichier des lots — importée hier, avant les comptes du test."""
    lot = lot_seme(session, numero, TypeLot.appartement, bat)
    ligne = LotImport(
        batiment_id=bat,
        numero=numero,
        type_raw="T3",
        etage_raw="2",
        no_coproprietaire=f"N{numero}",
        nom_coproprietaire=nom,
        lot_id=lot.id,
        statut=statut,
        importe_le=importe_le or horloge.maintenant() - HIER,
    )
    session.add(ligne)
    session.commit()
    return lot, ligne


def _personne(session, nom, prenom, *, societe=None, statut=None):
    compte = _compte(session, nom)
    compte.prenom, compte.societe = prenom, societe
    if statut:
        compte.statut = statut
    session.add(compte)
    session.commit()
    return compte


def _liens(session, lot) -> set[int]:
    return {ul.user_id for ul in session.exec(select(UserLot).where(UserLot.lot_id == lot.id))}


@pytest.fixture()
def vendu(session, bat):
    """« ANCIEN Luc » au fichier, Zoé Durand au compte."""
    lot, ligne = _au_fichier(session, bat, "12", "ANCIEN Luc")
    acquereur = _personne(session, "Durand", "Zoé")
    _lier(session, acquereur, lot)
    return lot, ligne, acquereur


# ── La règle ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "au_fichier, comptes, perimee",
    [
        ("ANCIEN Luc", [], False),
        ("ANCIEN Luc", [("Durand", "Zoé", None)], True),
        ("ANCIEN Luc", [("Durand", "Zoé", None), ("Martin", "Alix", None)], True),
        #  Un couple dont un seul a un compte, cité ou non avec son conjoint.
        ("DURAND Zoé ; Paul", [("Durand", "Zoé", None)], False),
        ("DURAND Zoé ; MARTIN Alix", [("Martin", "Alix", None)], False),
        #  Le conjoint d'un nommé, que le fichier ne cite pas.
        ("DURAND", [("Durand", "Zoé", None), ("Martin", "Alix", None)], False),
        #  Le nom composé du fichier contient le nom d'usage du compte.
        ("DURAND MARTIN Alix", [("Martin", "Alix", None)], False),
        ("SCI LES PINS", [("Soleil", "Paul", "SCI Les Pins")], False),
        #  Un nom d'usage sans rien de commun : indiscernable d'une vente, et déclaré tel.
        ("DUPONT Alix", [("Martin", "Alix", None)], True),
        (None, [("Durand", "Zoé", None)], False),
    ],
)
def test_une_ligne_est_perimee_quand_elle_ne_nomme_aucun_compte(
    session, bat, au_fichier, comptes, perimee
):
    lot, ligne = _au_fichier(session, bat, "12", au_fichier)
    for nom, prenom, societe in comptes:
        _lier(session, _personne(session, nom, prenom, societe=societe), lot)
    assert lecteur_des_perimees(session)(ligne) is perimee


@pytest.mark.parametrize("lien", ["locataire", "mandataire"])
def test_ni_un_locataire_ni_un_mandataire_n_a_achete(session, bat, lien):
    lot, ligne = _au_fichier(session, bat, "12", "ANCIEN Luc")
    _lier(session, _personne(session, "Durand", "Zoé"), lot, lien)
    assert not lecteur_des_perimees(session)(ligne)


def test_un_compte_technique_n_a_rien_achete(session, bat):
    lot, ligne = _au_fichier(session, bat, "12", "ANCIEN Luc")
    _lier(session, _personne(session, "Durand", "Z", statut=StatutUtilisateur.admin_technique), lot)
    assert not lecteur_des_perimees(session)(ligne)


def test_un_fichier_plus_recent_que_les_comptes_rattache_toujours_l_acquereur(session, bat):
    """Le cas inverse : le compte du VENDEUR est encore lié, le nouveau fichier nomme l'acquéreur."""
    vendeur = _personne(session, "Ancien", "Luc")
    lot, ligne = _au_fichier(
        session,
        bat,
        "12",
        "DURAND Zoé",
        statut=StatutLotImport.lot_lie,
        importe_le=horloge.maintenant() + HIER,
    )
    _lier(session, vendeur, lot)
    assert not lecteur_des_perimees(session)(ligne)
    acquereur = _personne(session, "Durand", "Zoé")
    assert _auto_match_lots(acquereur, session) == 1
    resoudre_imports(session)
    session.commit()
    assert acquereur.id in _liens(session, lot)


# ── Ses lecteurs ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("statut", [StatutLotImport.resolu, StatutLotImport.lot_lie])
def test_l_inscription_du_vendeur_ne_lui_rend_pas_le_lot(session, vendu, statut):
    lot, ligne, acquereur = vendu
    ligne.statut = statut
    session.add(ligne)
    vendeur = _personne(session, "Ancien", "Luc")
    assert count_lots_for_user("Ancien", "Luc", session) == 0
    assert _auto_match_lots(vendeur, session) == 0
    resoudre_imports(session)
    session.commit()
    assert _liens(session, lot) == {acquereur.id}


def test_le_conjoint_nomme_au_fichier_est_rattache_a_son_inscription(session, bat):
    lot, _ = _au_fichier(session, bat, "12", "DURAND Zoé ; DURAND Paul")
    zoe = _personne(session, "Durand", "Zoé")
    _lier(session, zoe, lot)
    paul = _personne(session, "Durand", "Paul")
    assert _auto_match_lots(paul, session) == 1
    session.commit()
    assert _liens(session, lot) == {zoe.id, paul.id}


def test_l_auto_resolution_ne_retire_ni_ne_pose_un_lien_sur_un_nom_perime(session, vendu):
    """Le nom d'avant la vente retirait à l'acquéreur le lien que le conseil avait posé."""
    lot, ligne, acquereur = vendu
    vendeur = _personne(session, "Ancien", "Luc")
    ligne.statut = StatutLotImport.lot_lie
    ligne.utilisateurs_json = json.dumps(
        [{"user_id": u.id, "type_lien": "propriétaire"} for u in (acquereur, vendeur)]
    )
    session.add(ligne)
    session.commit()
    assert resoudre_imports(session)["resolus"] == 1
    session.commit()
    assert _liens(session, lot) == {acquereur.id}


def test_le_rapprochement_en_masse_ne_propose_pas_le_vendeur(session, vendu):
    _, ligne, _ = vendu
    _personne(session, "Ancien", "Luc")
    ligne.statut = StatutLotImport.en_attente
    session.add(ligne)
    session.commit()
    rapprocher_imports(session)
    assert json.loads(ligne.utilisateurs_json or "[]") == []


def test_le_nom_du_vendeur_ne_mene_qu_aux_lots_qu_il_garde(session, bat, vendu):
    lot, ligne, _ = vendu
    garde, sa_ligne = _au_fichier(session, bat, "13", "ANCIEN Luc")
    sa_ligne.no_coproprietaire = ligne.no_coproprietaire
    session.add(sa_ligne)
    session.commit()
    assert lots_du_nom(session)("ANCIEN Luc") == {garde.id}
    assert nom_du_fichier_par_lot(session) == {garde.id: "ANCIEN Luc"}
    trouve = rapprochement(session, "Ancien")
    assert trouve["batiment_id"] == bat  # par le lot 13, qu'il garde


def test_l_annuaire_ne_loge_plus_le_vendeur(session, vendu):
    assert rapprochement(session, "Ancien")["batiment_id"] is None


def test_l_ecran_montre_les_coproprietaires_d_aujourd_hui(session, bat, vendu):
    lot, _, acquereur = vendu
    _au_fichier(session, bat, "13", "BLONDEL Marc")
    lignes = list_imports(statut=None, tri="copro", session=session, _=acquereur)
    assert [
        (li["nom_coproprietaire"], li["no_coproprietaire"], li["fichier_anterieur"])
        for li in lignes
    ] == [("BLONDEL Marc", "N13", False), ("DURAND Zoé", None, True)]
    assert "ANCIEN" not in json.dumps(lignes, default=str)


def test_le_choix_d_un_lot_nomme_l_acquereur(session, bat, vendu):
    """Et lui seul : un lot qui n'est pas vendu garde le nom du fichier, ou aucun."""
    lot, _, acquereur = vendu
    nomme, _ = _au_fichier(session, bat, "13", "BLONDEL Marc")
    hors_fichier = lot_seme(session, "14", TypeLot.appartement, bat)
    _lier(session, acquereur, hors_fichier)
    choix = lots_a_choisir(request=None, session=session, _=acquereur)
    assert {c["id"]: c["coproprietaire"] for c in choix} == {
        lot.id: "DURAND Zoé",
        nomme.id: "BLONDEL Marc",
        hors_fichier.id: None,
    }


# ── Le garde-fou ─────────────────────────────────────────────────────────────

#: Les modules qui lisent le nom sans poser la question, et pourquoi.
SANS_LA_REGLE = {
    "utils/conservation_donnees.py": "efface le nom au bout de deux ans, quel qu'il soit",
    "utils/import_lots.py": "écrit la ligne du fichier qu'on importe",
    "utils/reprise_import_lots.py": "reconnaît une RANGÉE du fichier, jamais une personne",
    "utils/societe_du_compte.py": "ne rattache personne : refuse de vider la société qu'une ligne nomme",
    "utils/export_imports.py": "les lignes sans lot : aucun compte ne peut démentir leur nom",
}


def _lit_le_nom(source: str) -> bool:
    return any(
        isinstance(n, ast.Attribute) and n.attr == "nom_coproprietaire"
        for n in ast.walk(ast.parse(source))
    )


def _pose_la_regle(source: str) -> bool:
    return any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id in {"est_perimee", "lecteur_des_perimees"}
        for n in ast.walk(ast.parse(source))
    )


def test_aucun_module_ne_lit_le_nom_du_fichier_sans_la_regle():
    lecteurs = {m.rel: m.source for m in modules_app() if _lit_le_nom(m.source)}
    assert len(lecteurs) >= 8, "le relevé ne lit plus rien"
    fautifs = {c for c, source in lecteurs.items() if not _pose_la_regle(source)}
    declares = set(SANS_LA_REGLE)
    assert fautifs == declares, (
        "le nom du fichier des lots se lit par `vente_depuis_fichier` : périmé après une vente, "
        f"il rattacherait l'ancien copropriétaire — ou une dispense ne sert plus : {fautifs ^ declares}"
    )


@pytest.mark.parametrize(
    ("a_un_tiers", "importe_apres"), [(False, False), (False, True), (True, False), (True, True)]
)
def test_le_vendeur_d_une_part_inscrit_apres_la_vente_ne_reprend_pas_le_lot(
    session, bat, a_un_tiers, importe_apres
):
    """La ligne nomme les deux époux, et la vente n'a pas pu nommer le vendeur : il n'était pas
    inscrit. Elle vaut encore pour celle qui reste ; elle ne rattache plus personne d'autre."""
    quand = horloge.maintenant() + (HIER if importe_apres else -HIER)
    lot, ligne = _au_fichier(session, bat, "12", "DUPOND Paul et DUPOND Marie", importe_le=quand)
    marie = _personne(session, "Dupond", "Marie")
    marie.actif = True
    _lier(session, marie, lot)
    session.commit()
    vendre(session, [lot], [], [("Nouveau", "Zoé")] if a_un_tiers else [marie])
    assert not lecteur_des_perimees(session)(ligne), "elle nomme encore celle qui reste"
    paul = _personne(session, "Dupond", "Paul")
    session.commit()
    assert count_lots_for_user("Dupond", "Paul", session) == 0
    _auto_match_lots(paul, session)
    session.commit()
    assert {compte for compte, _, _ in liens_du_lot(session, lot)} == {marie.id}


def test_une_ligne_deja_rapprochee_du_vendeur_attend_le_conseil(session, bat):
    """Paul y était rapproché avant la vente : « Auto-résoudre » la laisse au conseil, qui la
    valide lui-même. Celle qui ne nomme que des copropriétaires du lot se résout."""
    lot, ligne = _au_fichier(
        session, bat, "12", "DUPOND Paul et DUPOND Marie", statut=StatutLotImport.lot_lie
    )
    marie, paul = _personne(session, "Dupond", "Marie"), _personne(session, "Dupond", "Paul")
    _lier(session, marie, lot)

    locataire = _personne(session, "Durand", "Zoé", statut=StatutUtilisateur.locataire)

    def rapprochee_de(*comptes):
        ligne.utilisateurs_json = json.dumps(
            [
                {"user_id": c.id, "type_lien": "locataire" if c is locataire else "propriétaire"}
                for c in comptes
            ]
        )
        session.add(ligne)
        session.commit()

    vendre(session, [lot], [], [("Nouveau", "Zoé")])
    rapprochee_de(marie, paul)
    assert resoudre_imports(session)["hors_perimetre"] == 1
    assert _liens(session, lot) == {marie.id}
    rapprochee_de(marie, locataire)
    assert resoudre_imports(session)["resolus"] == 1
    assert _liens(session, lot) == {marie.id}


def test_deux_ans_apres_un_fichier_plus_recent_est_cru_de_nouveau(session, bat):
    demain = horloge.maintenant() + HIER
    lot, _ = _au_fichier(session, bat, "12", "DURAND Luc", importe_le=demain)
    vendre(session, [lot], [], [("Nouveau", "Zoé")])
    suivante = _personne(session, "Durand", "Luc")
    _auto_match_lots(suivante, session)
    assert _liens(session, lot) == set(), "la vente dit encore que le lot est à une autre"
    effacer_les_ventes_echues(session, horloge.maintenant() + timedelta(days=2 * 365))
    _auto_match_lots(suivante, session)
    session.commit()
    assert _liens(session, lot) == {suivante.id}


@pytest.mark.parametrize("cellule", ["ANCIEN Luc", "ANCIEN Luc et NOUVEAU Zoé"])
@pytest.mark.parametrize("importe_apres", [False, True])
def test_le_locataire_ne_lit_pas_le_nom_de_l_ancien_proprietaire(
    session, bat, importe_apres, cellule
):
    """Ni le vendeur ni l'acheteuse n'ont de compte : la fiche du locataire nommerait celui du
    fichier. Importé en retard, après la vente, il ne vaut pas mieux qu'avant — ni quand la même
    ligne nomme aussi l'acheteuse : ce nom-là, le conseil seul le lit encore."""
    quand = horloge.maintenant() + (HIER if importe_apres else -HIER)
    lot, _ = _au_fichier(session, bat, "12", cellule, importe_le=quand)
    locataire = _personne(session, "Durand", "Zoé", statut=StatutUtilisateur.locataire)
    session.add(UserLot(user_id=locataire.id, lot_id=lot.id, type_lien=TypeLien.locataire))
    session.commit()

    def nommes():
        (sien,) = fiche_de_soi(session, locataire, "fr").lots
        return [p.nom for p in sien.coproprietaires]

    assert "ANCIEN" in nommes()[0]
    vendre(session, [lot], [], [("Nouveau", "Zoé")])
    assert not any("ANCIEN" in nom for nom in nommes())
