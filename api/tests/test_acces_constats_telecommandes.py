"""Le constat des télécommandes : la règle de la copropriété et ses exceptions (18/12/2026).

- une TC active ouvre les accès fixes des télécommandes, réglés dans Périmètres ;
- celle qui en manque un, ou qui ouvre autre chose, se signale — sauf, pour l'excès, un
  lot du conseil syndical ;
- l'exception décidée par le conseil est rangée, pas jugée ;
- sans accès fixe réglé, le constat dit INCONNU, jamais « rien à signaler ».

Jamais bloquant. Lots, codes et comptes fictifs.
"""

from __future__ import annotations

import pytest

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.acces import StatutAcces, Telecommande
from app.models.copropriete import NatureLot
from app.models.core import RoleUtilisateur
from app.utils import acces_constats_telecommandes as module
from app.utils.constats import AVERTISSEMENT, INCONNU, INFORMATION
from tests.aides_badges import _compte, _lier, lot_de_nature

PORTAILS = '["portail","aful"]'


@pytest.fixture
def fixes(monkeypatch):
    monkeypatch.setattr(module, "codes_fixes", lambda session, type_acces: ["portail", "aful"])


def _tc(session, code, lot, perimetre, **champs):
    session.add(Telecommande(code=code, lot_id=lot.id, perimetre_cible=perimetre, **champs))
    session.commit()


def _constats(session, langue="fr"):
    return {c.code: c for c in module.constater_telecommandes(session, langue)}


def _lot(session, numero, role=None):
    resident = _compte(session, f"Tc{numero}")
    if role:
        resident.roles_json = role.value
        session.add(resident)
        session.commit()
    lot = lot_de_nature(session, numero, NatureLot.parking)
    _lier(session, resident, lot)
    return lot


def test_une_tc_conforme_ne_dit_rien(session, fixes):
    _tc(session, "T1", _lot(session, "701"), PORTAILS)
    assert _constats(session) == {}


def test_manque_et_exces_se_signalent(session, fixes):
    _tc(session, "T2", _lot(session, "702"), '["portail"]')
    _tc(session, "T3", _lot(session, "703"), '["portail","aful","bat:1"]')
    constats = _constats(session)
    assert constats["tc_sans_acces_fixe"].lots == ["702"]
    assert constats["tc_exces"].lots == ["703"]
    assert {c.gravite for c in constats.values()} == {AVERTISSEMENT}


def test_une_tc_sans_lot_est_citee_par_son_code_jamais_comme_un_lot(session, fixes):
    """#3702 : « Lot télécommande TC-0003 » — les clients préfixent `lots` de « Lot ». Un
    constat qui cite à la fois des lots et une TC sans lot les range chacun à sa place, et le
    compte d'un lot dit des télécommandes, pas des badges."""
    lot = _lot(session, "705")
    _tc(session, "T5", lot, '["portail"]')
    _tc(session, "T6", lot, '["portail"]')
    session.add(
        Telecommande(
            code="TC-0003", user_id=_compte(session, "SansLot").id, perimetre_cible='["portail"]'
        )
    )
    session.commit()
    manque = _constats(session)["tc_sans_acces_fixe"]
    assert manque.lots == ["705 (2 télécommandes)"]
    assert manque.objets == ["télécommande TC-0003"]
    en = _constats(session, "en")["tc_sans_acces_fixe"]
    assert (en.lots, en.objets) == (["705 (2 remote controls)"], ["remote control TC-0003"])


def test_une_telecommande_en_stock_ne_se_juge_pas(session, fixes):
    """#4370 : elle n'est à personne ; ses accès viendront du lot qui la recevra."""
    session.add_all(
        [Telecommande(code="TC-0010"), Telecommande(code="TC-0011", perimetre_cible='["portail"]')]
    )
    session.commit()
    assert _constats(session) == {}


def test_un_lot_du_conseil_n_est_pas_en_exces(session, fixes):
    _tc(
        session,
        "T4",
        _lot(session, "704", RoleUtilisateur.conseil_syndical),
        '["portail","aful","bat:1"]',
    )
    assert "tc_exces" not in _constats(session)


def test_l_exception_du_conseil_est_rangee_pas_jugee(session, fixes):
    _tc(session, "T5", _lot(session, "705"), '["portail"]', exception_cs=True)
    constats = _constats(session)
    assert constats["tc_exception"].lots == ["705"]
    assert constats["tc_exception"].gravite == INFORMATION
    assert "tc_sans_acces_fixe" not in constats


def test_sans_acces_enregistre_compte_et_perdue_ignoree(session, fixes):
    lot = _lot(session, "706")
    _tc(session, "T6", lot, None)
    _tc(session, "T7", lot, '["portail"]', statut=StatutAcces.perdu)
    constats = _constats(session, "en")
    assert constats["tc_sans_acces"].message.startswith("1 active remote control")
    assert "tc_sans_acces_fixe" not in constats


def test_sans_acces_fixe_regle_le_constat_dit_inconnu(session, monkeypatch):
    monkeypatch.setattr(module, "codes_fixes", lambda session, type_acces: [])
    _tc(session, "T8", _lot(session, "707"), PORTAILS)
    (seul,) = module.constater_telecommandes(session, "fr")
    assert (seul.code, seul.gravite) == ("tc_non_juge", INCONNU)


def test_sans_telecommande_rien_a_juger(session, monkeypatch):
    monkeypatch.setattr(module, "codes_fixes", lambda session, type_acces: [])
    assert module.constater_telecommandes(session, "fr") == []


def test_la_route_est_reservee_au_conseil():
    from tests.aides_http import base_http, client_http

    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident)
        assert http.get("/acces/admin/constats-telecommandes").status_code == 403
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        assert http.get("/acces/admin/constats-telecommandes").status_code == 200
