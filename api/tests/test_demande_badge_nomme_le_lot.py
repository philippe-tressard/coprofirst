"""La demande de badge nomme le lot comme partout — « Parking 50 (lot 490) » (#3975).

La cloche et le courriel du conseil disaient « lot 490 » : ni la place à lire au sol, ni la
langue du destinataire. Le courriel part APRÈS le commit, session close : le nom du lot y
arrive déjà composé, jamais lu sur l'objet. Tout est FICTIF.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from app.models.core import CommandeAcces, Lot, Notification, TypeLien, TypeLot, UserLot
from app.models.roles import RoleUtilisateur
from app.routers.acces import resident
from app.utils import email
from app.utils.email.langue_envoi import resoudre
from tests.aides_base import compte
from tests.aides_http import base_http, client_http


def test_la_cloche_et_le_courriel_nomment_la_place_dans_la_langue_de_chacun(monkeypatch):
    envois: list[dict] = []
    monkeypatch.setattr(email, "send_email_group", lambda **champs: envois.append(champs))
    #  Qui le reçoit est une autre règle (`utils/destinataires`) : ici, ce qu'il dit.
    monkeypatch.setattr(resident, "membres_cs_notifiables", lambda _: [(1, "cs@exemple.test")])
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            lot = Lot(numero="490", numero_usage="50", type=TypeLot.parking)
            conseil = {
                langue: compte(
                    s,
                    prefixe=langue,
                    roles_json=RoleUtilisateur.conseil_syndical.value,
                    langue=langue,
                )
                for langue in ("fr", "en")
            }
            s.add_all([lot, *conseil.values()])
            s.commit()
            s.add(UserLot(user_id=ident, lot_id=lot.id, type_lien=TypeLien.locataire, actif=True))
            s.commit()
            lot_id, membres = lot.id, {c.id: langue for langue, c in conseil.items()}
        reponse = http.post(
            "/acces/commandes",
            json={"lot_id": lot_id, "type": "telecommande", "quantite": 1, "motif": "perte"},
        )
        assert reponse.status_code == 201, reponse.text
        with Session(moteur) as s:
            corps = {
                membres[n.destinataire_id]: n.corps
                for n in s.exec(select(Notification)).all()
                if n.destinataire_id in membres
            }
    assert corps["fr"].endswith(" — Parking 50 (lot\u00a0490)")
    assert corps["en"].endswith(" — Parking space 50 (unit\u00a0490)")
    (envoi,) = envois
    for langue, nom in (
        ("fr", "Parking 50 (lot\u00a0490)"),
        ("en", "Parking space 50 (unit\u00a0490)"),
    ):
        assert resoudre(envoi["context"], langue)["lot"] == {"numero": "490", "nom": nom}


@pytest.mark.parametrize(
    ("type_demande", "attendu"),
    #  Les deux clés qu'envoient le site, l'iPhone (1.0 à 1.5) et l'Android ; puis le reste.
    [("vigik", 201), ("telecommande", 201), ("Vigik", 422), ("un texte libre", 422), ("", 422)],
)
def test_le_type_demande_est_un_type_d_acces(monkeypatch, type_demande, attendu):
    """#4235 : un type inconnu est refusé avant toute écriture et tout envoi."""
    envois: list[dict] = []
    monkeypatch.setattr(email, "send_email_group", lambda **champs: envois.append(champs))
    monkeypatch.setattr(resident, "membres_cs_notifiables", lambda _: [(1, "cs@exemple.test")])
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            lot = Lot(numero="490", type=TypeLot.parking)
            s.add(lot)
            s.commit()
            s.add(UserLot(user_id=ident, lot_id=lot.id, type_lien=TypeLien.locataire, actif=True))
            s.commit()
            lot_id = lot.id
        reponse = http.post("/acces/commandes", json={"lot_id": lot_id, "type": type_demande})
        assert reponse.status_code == attendu, reponse.text
        with Session(moteur) as s:
            assert len(s.exec(select(CommandeAcces)).all()) == (attendu == 201)
    assert len(envois) == (attendu == 201)


def test_un_type_deja_enregistre_reste_lisible():
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident)
        with Session(moteur) as s:
            lot = Lot(numero="490", type=TypeLot.parking)
            s.add(lot)
            s.commit()
            s.add(CommandeAcces(user_id=ident, lot_id=lot.id, type="ancien badge"))
            s.commit()
        reponse = http.get("/acces/mes-commandes")
    assert reponse.status_code == 200, reponse.text
    assert [c["type"] for c in reponse.json()] == ["ancien badge"]
