"""Le constat des badges : les règles du 18/12/2026 (#3682), chacune éprouvée.

- la porte de son lot s'exige de chaque badge, celles des autres lots du ménage d'un seul ;
- « tous les bâtiments » est un excès, sauf pour un lot du conseil syndical (lu en direct) ;
- un Vigik actif qui ouvre un bâtiment ouvre aussi les portillons ;
- un lot sans copropriétaire, un locataire parti, un lot très doté se signalent ;
- un lot se cite une fois, avec son nombre de badges ; les phrases suivent la langue ;
- la fiche du conseil nomme la porte qui manque, et cite sur une ligne les badges qu'elle vise.

Jamais bloquant. Lots, codes et comptes fictifs.
"""

from __future__ import annotations

import pytest

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.acces import Vigik
from app.models.copropriete import NatureLot
from app.models.core import RoleUtilisateur
from app.utils import acces_constats, acces_portes
from app.utils.constats import AVERTISSEMENT, BLOQUANT, INCONNU, INFORMATION
from app.utils.perimetres import perimetre_label
from tests.aides_badges import _compte, _lier, lot_de_nature

L, P = NatureLot.logement, NatureLot.parking
TOUS = '["bat:1","bat:2","bat:3","bat:4"]'


@pytest.fixture(autouse=True)
def arbre_fictif(monkeypatch):
    """Quatre bâtiments, une racine, aucun portillon : chaque test pose ce qu'il éprouve."""
    monkeypatch.setattr(acces_portes, "code_batiment", lambda b: f"bat:{b}")
    monkeypatch.setattr(
        acces_constats, "codes_batiments", lambda: ["bat:1", "bat:2", "bat:3", "bat:4"]
    )
    monkeypatch.setattr(acces_constats, "code_par_defaut", lambda: "residence")
    monkeypatch.setattr(acces_constats, "codes_fixes", lambda session, type_acces: [])


def _badges(session, lot, *perimetres, **champs):
    for i, perimetre in enumerate(perimetres):
        session.add(
            Vigik(code=f"V{lot.numero}-{i}", lot_id=lot.id, perimetre_cible=perimetre, **champs)
        )
    session.commit()


def _constats(session, langue="fr"):
    return {c.code: c for c in acces_constats.constater_badges(session, langue)}


def _menage(session, nom="Resident", role=None):
    """Un logement au bâtiment 1 et une place desservie par le bâtiment 4."""
    resident = _compte(session, nom)
    if role:
        resident.roles_json = role.value
        session.add(resident)
        session.commit()
    logement = lot_de_nature(session, "911", L, batiment_id=1)
    place = lot_de_nature(session, "912", P, circulation="bat:4")
    _lier(session, resident, logement)
    _lier(session, resident, place)
    return resident, logement


# ── Manque : son lot pour chaque badge, les autres pour le ménage ─────────────


def test_la_place_d_un_autre_batiment_suffit_ouverte_par_un_seul_badge_du_menage(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1"]', '["bat:1"]', '["bat:1","bat:4"]')
    assert "badge_manque" not in _constats(session)


def test_sans_aucun_badge_qui_l_ouvre_le_lot_se_cite_une_fois_avec_son_nombre(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1"]', '["bat:1"]', '["bat:1"]')
    assert _constats(session)["badge_manque"].lots == ["911 (3 badges)"]


def test_la_porte_de_son_propre_lot_s_exige_de_chaque_badge(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1","bat:4"]', '["bat:4"]')
    assert _constats(session)["badge_manque"].lots == ["911"]


# ── Excès : tous les bâtiments, sauf pour un lot du conseil ───────────────────


@pytest.mark.parametrize("ouvre", ['["residence"]', TOUS, '["bat:1","bat:2","bat:4"]'])
def test_un_resident_qui_ouvre_plus_que_ses_lots_est_en_exces(session, ouvre):
    _, logement = _menage(session)
    _badges(session, logement, ouvre)
    trouves = _constats(session)
    assert trouves["badge_exces"].lots == ["911"]
    assert "badge_manque" not in trouves


def test_tous_les_badges_du_lot_d_un_conseiller_ouvrent_tout_sans_exces(session):
    _, logement = _menage(session, role=RoleUtilisateur.conseil_syndical)
    _badges(session, logement, TOUS, '["residence"]')
    assert "badge_exces" not in _constats(session)


def test_un_ancien_conseiller_qui_ouvre_encore_tout_ressort_en_exces(session):
    resident, logement = _menage(session, role=RoleUtilisateur.conseil_syndical)
    _badges(session, logement, TOUS)
    resident.roles_json = "résident"
    session.add(resident)
    session.commit()
    assert _constats(session)["badge_exces"].lots == ["911"]


# ── Portillons ────────────────────────────────────────────────────────────────


def test_un_badge_actif_qui_ouvre_un_batiment_sans_les_portillons_se_signale(session, monkeypatch):
    monkeypatch.setattr(acces_constats, "codes_fixes", lambda session, type_acces: ["port"])
    _, logement = _menage(session)
    autre = lot_de_nature(session, "913", L, batiment_id=2)
    _lier(session, _compte(session, "Voisin"), autre)
    _badges(session, logement, '["bat:1","bat:4","port"]', '["port"]')
    _badges(session, autre, '["bat:2"]')
    assert _constats(session)["badge_sans_portillon"].lots == ["913"]


# ── Ce que le badge est devenu ────────────────────────────────────────────────


def test_un_badge_sur_un_lot_sans_copropriétaire_actif_est_a_reprendre(session):
    vendu = lot_de_nature(session, "920", L, batiment_id=2)
    _badges(session, vendu, '["bat:2"]', None)
    assert _constats(session)["badge_lot_sans_proprietaire"].lots == ["920 (2 badges)"]


def test_un_lot_dont_seul_le_locataire_est_inscrit_ne_se_dit_pas_vendu(session):
    """Le propriétaire sans compte, son locataire inscrit : le constat ne sait pas si le lot
    a été vendu, et la phrase le dit — « n'a plus de copropriétaire » accusait une vente qui
    n'avait pas eu lieu (fiche du conseil, 21/12/2026)."""
    loue = lot_de_nature(session, "921", L, batiment_id=2)
    locataire = _compte(session, "Locataire")
    _lier(session, locataire, loue, type_lien="locataire")
    _badges(session, loue, '["bat:2"]', chez_locataire=True, user_id=locataire.id)
    constat = _constats(session)["badge_lot_sans_proprietaire"]
    assert constat.lots == ["921"]
    assert "n'a plus" not in constat.message
    assert "lot vendu" in constat.message and "pas encore inscrit" in constat.message
    anglais = _constats(session, "en")["badge_lot_sans_proprietaire"].message
    assert "no longer" not in anglais and "not registered yet" in anglais


def test_un_badge_remis_a_un_locataire_parti_est_a_reprendre(session):
    _, logement = _menage(session)
    parti = _compte(session, "Locataire")
    present = _compte(session, "Damien")
    _lier(session, present, logement, type_lien="locataire")
    _badges(session, logement, '["bat:1","bat:4"]', chez_locataire=True, user_id=parti.id)
    assert _constats(session)["badge_locataire_parti"].lots == ["911"]


def test_un_badge_chez_le_locataire_present_n_est_pas_signale(session):
    _, logement = _menage(session)
    present = _compte(session, "Damien")
    _lier(session, present, logement, type_lien="locataire")
    _badges(session, logement, '["bat:1","bat:4"]', chez_locataire=True, user_id=present.id)
    assert "badge_locataire_parti" not in _constats(session)


def test_un_lot_au_dela_du_seuil_de_badges_se_signale_sans_faute(session):
    _, logement = _menage(session)
    _badges(session, logement, *['["bat:1","bat:4"]'] * (acces_constats.SEUIL_BADGES_PAR_LOT + 1))
    nombreux = _constats(session)["badge_nombreux"]
    assert nombreux.gravite == INFORMATION and nombreux.lots == ["911"]


# ── Ce qui ne se juge pas, l'ordre, la langue, jamais bloquant ────────────────


def test_inconnu_compte_ordre_des_lots_et_jamais_bloquant(session):
    for numero, batiment in (("110", 1), ("15", 2), ("109", 3)):
        lot = lot_de_nature(session, numero, L, batiment_id=batiment)
        _lier(session, _compte(session, f"R{numero}"), lot)
        _badges(session, lot, '["bat:4"]')
    sans_lot = _compte(session, "SansLot").id
    session.add(Vigik(code="V4", user_id=sans_lot, perimetre_cible='["bat:2"]'))
    session.add(Vigik(code="V5", user_id=sans_lot))  # sans accès : compté
    session.commit()
    trouves = _constats(session)
    assert trouves["badge_manque"].lots == ["15", "109", "110"]
    assert trouves["badge_non_juge"].gravite == INCONNU
    assert trouves["badge_non_juge"].lots == []  # sans lot : cité par son code, sans « Lot »
    assert trouves["badge_non_juge"].objets == ["badge V4"]
    assert trouves["badge_sans_acces"].message.startswith("1 badge actif sans accès")
    assert trouves["badge_manque"].gravite == AVERTISSEMENT
    assert all(c.gravite != BLOQUANT for c in trouves.values())


def test_un_badge_en_stock_ne_se_juge_pas(session):
    """#4370 : ni « ne peut pas être jugé », ni compté parmi ceux sans accès enregistré."""
    session.add_all([Vigik(code="S1", perimetre_cible='["bat:2"]'), Vigik(code="S2")])
    session.commit()
    assert _constats(session) == {}


def test_le_constat_se_dit_dans_la_langue_de_la_requete(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1"]', '["bat:1"]')
    sans_lot = _compte(session, "SansLot").id
    session.add(Vigik(code="V4", user_id=sans_lot, perimetre_cible='["bat:2"]'))
    session.add(Vigik(code="V5", user_id=sans_lot))
    session.commit()
    trouves = _constats(session, "en")
    assert trouves["badge_manque"].message.startswith("Access fob that does not open")
    assert trouves["badge_manque"].lots == ["911 (2 access fobs)"]
    assert trouves["badge_non_juge"].objets == ["access fob V4"]
    assert trouves["badge_sans_acces"].message.startswith("1 active access fob")


# ── La fiche du conseil : la porte nommée, les badges sur une ligne (21/12/2026) ──


def _a_verifier(session, lot, langue="fr"):
    from app.routers.admin.fiches_lecture import Verifications

    return [
        c for c in Verifications(session, langue).du_lot(lot.id, []) if c.code == "badge_manque"
    ]


def test_la_fiche_nomme_la_porte_du_menage_et_cite_ses_badges_sur_une_ligne(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1"]', '["bat:1"]', '["bat:1"]')
    porte = perimetre_label(["bat:4"], "fr")
    [ligne] = _a_verifier(session, logement)
    assert ligne.message == f"Aucun badge du ménage n'ouvre {porte}, la porte du lot 912."
    assert ligne.lots == ["911"]
    assert ligne.objets == ["V911-0", "V911-1", "V911-2"]
    assert ligne.gravite == AVERTISSEMENT


def test_la_fiche_dit_la_porte_de_son_propre_lot_pour_le_seul_badge_qui_ne_l_ouvre_pas(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1","bat:4"]', '["bat:4"]')
    porte = perimetre_label(["bat:1"], "fr")
    [ligne] = _a_verifier(session, logement)
    assert ligne.message == f"Badge qui n'ouvre pas la porte de son propre lot : {porte}."
    assert ligne.objets == ["V911-1"]


def test_la_fiche_ne_dit_rien_quand_un_badge_du_menage_ouvre_la_porte(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1"]', '["bat:1","bat:4"]')
    assert _a_verifier(session, logement) == []


def test_la_fiche_dit_le_manque_dans_la_langue(session):
    _, logement = _menage(session)
    _badges(session, logement, '["bat:1"]')
    [ligne] = _a_verifier(session, logement, "en")
    porte = perimetre_label(["bat:4"], "en")
    assert ligne.message == f"No access fob of the household opens {porte}, the door of unit 912."
