"""La note du conseil pour l'OCCUPANT d'un badge ou d'une TC (21/12/2026).

> « pour les vigiks, peux tu afficher aussi le champ commentaire coté utilisateur »

Le commentaire est lu par le conseil seul (`test_acces_exceptions_cs`) : ce qui y est
écrit l'a été pour lui. La demande est servie par un SECOND texte, écrit pour être lu.
Ce que le fichier tient, par de vraies requêtes :

1. la note se pose, se sert au conseil, s'efface, et sa longueur est bornée ;
2. elle est servie au porteur avec la date de la dernière modification — et le
   commentaire, l'exception et l'auteur de la modification ne le sont toujours pas ;
3. elle n'entre pas dans le journal de sécurité, texte libre qu'elle est.

Codes et comptes fictifs.
"""

from __future__ import annotations

import json
import logging

import pytest
from sqlmodel import Session

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.acces import COMMENTAIRE_MAX
from app.models.core import RoleUtilisateur, Utilisateur
from tests.aides_badges import TYPES, _badge
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.avec_base

_LISTE = {"vigik": "vigiks", "telecommande": "telecommandes"}
_MES = {"vigik": "mes-vigiks", "telecommande": "mes-telecommandes"}
NOTE = "Reprogrammé le 12 : il ouvre désormais le local vélos"


@pytest.mark.parametrize("type_acces", TYPES)
def test_la_note_se_pose_se_sert_au_conseil_et_s_efface(type_acces, caplog):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with caplog.at_level(logging.DEBUG):
            cree = http.post(
                f"/acces/admin/{type_acces.cle}",
                json={"code": "NO-1", "porteur_id": ident, "note_occupant": f"  {NOTE}  "},
            ).json()
        assert cree["note_occupant"] == NOTE
        assert cree["commentaire"] is None  # deux textes, jamais l'un pour l'autre
        #  Texte libre : aucune ligne de journal ne le reprend.
        assert "local vélos" not in caplog.text

        liste = http.get(f"/acces/admin/{_LISTE[type_acces.cle]}").json()
        assert next(a for a in liste if a["id"] == cree["id"])["note_occupant"] == NOTE

        corrige = http.patch(
            f"/acces/admin/{type_acces.cle}/{cree['id']}", json={"note_occupant": ""}
        ).json()
        assert corrige["note_occupant"] is None
        assert corrige["modifie_le"] is not None

        trop_long = http.patch(
            f"/acces/admin/{type_acces.cle}/{cree['id']}",
            json={"note_occupant": "x" * (COMMENTAIRE_MAX + 1)},
        )
        assert trop_long.status_code == 422


@pytest.mark.parametrize("type_acces", TYPES)
def test_la_note_et_la_date_sont_servies_au_porteur_le_commentaire_jamais(type_acces):
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            badge = _badge(s, type_acces, code="NO-2", detenteur=s.get(Utilisateur, ident))
            objet = s.get(type_acces.modele, badge.id)
            objet.note_occupant = NOTE
            objet.commentaire = "difficulté avec le porteur"
            objet.exception_cs = True
            s.add(objet)
            s.commit()
        mes = http.get(f"/acces/{_MES[type_acces.cle]}").json()
        assert [a["code"] for a in mes] == ["NO-2"]
        assert mes[0]["note_occupant"] == NOTE
        assert "modifie_le" in mes[0]
        for reserve in ("commentaire", "exception_cs", "modifie_par_nom"):
            assert reserve not in mes[0]
        assert "difficulté" not in json.dumps(mes)
