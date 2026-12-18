"""Les règles des badges et TC de la copropriété, et leurs exceptions (18/12/2026).

> « un nouveau badge s'affecte en plus du ou des bâtiments des lots possédés : Extérieurs
>   > Portillons ; une nouvelle TC est affectée à Parking résidence > Portail privé - AFUL
>   > Portail public » — « il peut y avoir des exceptions CS » — « Les deux ».

Ce que le fichier tient, par de VRAIES requêtes quand c'est un geste :

1. le ou les bâtiments : deux logements dans deux bâtiments donnent les deux, une cave
   située ailleurs n'en ajoute pas ;
2. l'exception et le commentaire se posent, se servent au conseil, s'effacent ;
3. le commentaire n'est jamais servi au porteur, et sa longueur est bornée ;
4. le constat des badges range l'exception sans la juger, et juge encore la détention.

Lots, codes et comptes fictifs.
"""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.acces import COMMENTAIRE_MAX, Vigik
from app.models.copropriete import NatureLot
from app.models.core import RoleUtilisateur, Utilisateur
from app.utils import acces_constats, acces_perimetre, acces_portes
from app.utils.acces_gestes import _acces_json
from app.utils.types_acces import VIGIK
from tests.aides_badges import TYPES, _badge, _compte, _lier, lot_de_nature
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.avec_base  # lit le dépôt (la borne du front) ET exige la base (#3172)

L, C = NatureLot.logement, NatureLot.cave

#: La route de la liste du conseil, par type ; celle du porteur.
_LISTE = {"vigik": "vigiks", "telecommande": "telecommandes"}
_MES = {"vigik": "mes-vigiks", "telecommande": "mes-telecommandes"}


@pytest.fixture
def codes_par_convention(monkeypatch):
    """Les règles parlent de `bat:N`, sans dépendre de l'arbre du processus."""
    monkeypatch.setattr(acces_perimetre, "code_batiment", lambda b: f"bat:{b}")
    monkeypatch.setattr(acces_portes, "code_batiment", lambda b: f"bat:{b}")


# ── 1. Le ou les bâtiments ────────────────────────────────────────────────────


def test_deux_logements_dans_deux_batiments_donnent_les_deux(session, codes_par_convention):
    proprietaire = _compte(session, "Proprietaire")
    for numero, batiment in (("801", 1), ("802", 2)):
        _lier(session, proprietaire, lot_de_nature(session, numero, L, batiment_id=batiment))
    #  Une cave que l'acte situe au bâtiment 3 : elle ouvre sa circulation, pas le bâtiment.
    _lier(session, proprietaire, lot_de_nature(session, "803", C, batiment_id=3))
    deduit = json.loads(_acces_json(session, VIGIK, None, None, proprietaire.id))
    assert {"bat:1", "bat:2"} <= set(deduit)
    assert "bat:3" not in deduit


def test_un_porteur_qui_n_a_qu_une_cave_garde_son_batiment(session, codes_par_convention):
    proprietaire = _compte(session, "Caviste")
    _lier(session, proprietaire, lot_de_nature(session, "804", C, batiment_id=3))
    assert "bat:3" in json.loads(_acces_json(session, VIGIK, None, None, proprietaire.id))


# ── 2 et 3. L'exception et le commentaire, par de vraies requêtes ─────────────


@pytest.mark.parametrize("type_acces", TYPES)
def test_exception_et_commentaire_se_posent_se_servent_et_s_effacent(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        cree = http.post(
            f"/acces/admin/{type_acces.cle}",
            json={
                "code": "EX-1",
                "porteur_id": ident,
                "exception_cs": True,
                "commentaire": "  remis en main propre, portillon refusé  ",
            },
        ).json()
        assert cree["exception_cs"] is True
        assert cree["commentaire"] == "remis en main propre, portillon refusé"

        liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
        servi = next(a for a in liste if a["id"] == cree["id"])
        assert (servi["exception_cs"], servi["commentaire"]) == (True, cree["commentaire"])

        #  Un commentaire vide l'efface ; l'exception levée se dit.
        corrige = http.patch(
            f"/acces/admin/{type_acces.cle}/{cree['id']}",
            json={"commentaire": "", "exception_cs": False},
        ).json()
        assert (corrige["exception_cs"], corrige["commentaire"]) == (False, None)
        assert corrige["modifie_le"] is not None

        trop_long = http.patch(
            f"/acces/admin/{type_acces.cle}/{cree['id']}",
            json={"commentaire": "x" * (COMMENTAIRE_MAX + 1)},
        )
        assert trop_long.status_code == 422


@pytest.mark.parametrize("type_acces", TYPES)
def test_le_commentaire_n_est_jamais_servi_au_porteur(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            badge = _badge(s, type_acces, code="EX-2", detenteur=s.get(Utilisateur, ident))
            objet = s.get(type_acces.modele, badge.id)
            objet.commentaire = "difficulté avec le porteur"
            objet.exception_cs = True
            s.add(objet)
            s.commit()
        mes = http.get(f"/acces/{_MES[type_acces.cle]}").json()
        assert [a["code"] for a in mes] == ["EX-2"]
        assert "commentaire" not in mes[0] and "exception_cs" not in mes[0]
        assert "difficulté" not in json.dumps(mes)


# ── 4. Le constat range l'exception, et juge encore la détention ──────────────


def test_le_constat_range_l_exception_sans_la_juger(session, monkeypatch, codes_par_convention):
    monkeypatch.setattr(acces_constats, "codes_batiments", lambda: ["bat:1", "bat:2"])
    monkeypatch.setattr(acces_constats, "code_par_defaut", lambda: "residence")
    monkeypatch.setattr(acces_constats, "codes_fixes", lambda session, type_acces: ["port"])
    resident = _compte(session, "Exceptionnel")
    logement = lot_de_nature(session, "811", L, batiment_id=1)
    _lier(session, resident, logement)
    vendu = lot_de_nature(session, "812", L, batiment_id=2)
    #  Sans portillon, et un bâtiment de trop : jugé, ce serait deux écarts.
    session.add(
        Vigik(
            code="EX-3", lot_id=logement.id, perimetre_cible='["bat:1","bat:2"]', exception_cs=True
        )
    )
    #  Sur un lot vendu : l'exception ne couvre pas la détention.
    session.add(Vigik(code="EX-4", lot_id=vendu.id, perimetre_cible='["bat:2"]', exception_cs=True))
    session.commit()

    constats = {c.code: c for c in acces_constats.constater_badges(session, "fr")}
    assert constats["badge_exception"].lots == ["811", "812"]
    assert constats["badge_lot_sans_proprietaire"].lots == ["812"]
    for ecart in ("badge_exces", "badge_sans_portillon", "badge_manque"):
        assert ecart not in constats, ecart
    anglais = {c.code: c for c in acces_constats.constater_badges(session, "en")}
    assert anglais["badge_exception"].message.startswith("Access fob under an exception")


def test_la_longueur_du_commentaire_est_celle_du_serveur_au_front():
    """Le front tient UNE copie nommée de la borne (#335 : aucun fichier partagé) ; la voici
    comparée au serveur — le motif de `test_longueur_mot_de_passe_front.py`."""
    import re
    from pathlib import Path

    source = Path(__file__).resolve().parents[2] / "front/src/lib/types-acces.ts"
    trouve = re.search(r"export const COMMENTAIRE_ACCES_MAX = (\d+);", source.read_text("utf-8"))
    assert trouve, "COMMENTAIRE_ACCES_MAX absente de front/src/lib/types-acces.ts"
    assert int(trouve.group(1)) == COMMENTAIRE_MAX
