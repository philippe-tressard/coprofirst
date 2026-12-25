"""🔒 Le téléphone lit la dernière alerte ⚡ par un jeton à lui, et rien d'autre (#4053).

La charge qui passe par Apple ou Google reste vide (`test_push_porte`, `test_push_fcm`) ;
le téléphone lit le détail auprès de l'installation, sans session. Ce fichier tient :

1. **ce que la route rend** — la dernière alerte récente, en texte simple, ses pastilles —,
   et ce qu'elle tait : un dossier que la personne ne lit plus, une alerte ancienne, une
   autre notification ;
2. **le jeton tombe avec l'appareil**, par CHAQUE chemin réel de retrait — la cascade est
   en base, et les retraits groupés ne passent pas par l'ORM ;
3. **un téléphone qui change de compte** ne lit pas le nouveau avec le jeton de l'ancien ;
4. il se stocke par son empreinte, et aucun journal ne le porte.

Que la portée n'ouvre QUE cette route se balaie dans `test_jetons_appareil.py`.
"""

from __future__ import annotations

import logging
import secrets
from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.auth.jetons_appareil import PORTEES, purger_echus
from app.auth.jetons_rafraichissement import fermer_apres_rejeu, revoquer_sessions
from app.models.appareils import Appareil
from app.models.core import Notification, RoleUtilisateur, Ticket, Utilisateur
from app.models.jetons import JetonAvertissement
from app.utils import horloge
from app.utils.alerte_actualite import CORPS_DE_REPLI, EXTRAIT_MAX
from app.utils.pastilles_cloche import RECENTE
from app.utils.push import porte, transport
from app.utils.push.appareils import ABANDON_JOURS, purger_abandonnes
from app.utils.push.transport import Resultat
from app.utils.suppression_compte import supprimer_compte
from tests.aides_appareils import relier_un_telephone
from tests.aides_http import base_http, client_http

ROUTE = "/appareils/avertissement"
DESCRIPTION = "<p>Coupure d&#x27;eau <strong>générale</strong> ce matin.</p>"


@pytest.fixture
def moteur():
    """Sous les clés étrangères, comme en production : le retrait du jeton EST une cascade."""
    with base_http(cles_etrangeres=True) as base:
        yield base


@pytest.fixture
def scene(moteur):
    """Un membre du conseil qui publie, un résident dont le téléphone est relié."""
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    telephone, ident = client_http(moteur, RoleUtilisateur.résident)
    abonnement, brut = relier_un_telephone(telephone)
    return conseil, telephone, ident, abonnement, brut


def _banniere(moteur, brut: str):
    """L'extension du téléphone : SANS cookie, avec le jeton seul."""
    http, _ = client_http(moteur, None)
    http.headers["Authorization"] = f"Bearer {brut}"
    return http


def _publier(conseil, **champs) -> int:
    corps = {
        "titre": "Coupure d'eau",
        "description": DESCRIPTION,
        "categorie": "actualite",
        "urgente": True,
    }
    r = conseil.post("/tickets", json=corps | champs)
    assert r.status_code == 201, r.text
    return r.json()["id"]


# ── 1. Ce que la route rend, et ce qu'elle tait ──────────────────────────────


def test_le_telephone_lit_la_derniere_alerte(moteur, scene):
    conseil, _, _, _, brut = scene
    _publier(conseil, titre="Ascenseur en panne")
    ident = _publier(conseil)
    r = _banniere(moteur, brut).get(ROUTE)
    assert r.status_code == 200, r.text
    lue = r.json()
    assert set(lue) == {"notification_id", "titre", "etiquettes", "extrait", "urgente", "lien"}
    assert lue["titre"] == "⚡ Coupure d'eau"
    #  Du texte simple : ni balise, ni entité.
    assert lue["extrait"] == "Coupure d'eau générale ce matin."
    assert lue["urgente"] is True and lue["lien"] == f"/tickets/{ident}"
    textes = [e["texte"] for e in lue["etiquettes"]]
    assert textes[0] == "🔴 Urgent" and "Actualité" in textes
    assert lue["etiquettes"][0]["teinte"] == "badge-red"


def test_sans_alerte_recente_la_route_rend_404(moteur, scene):
    conseil, _, ident, _, brut = scene
    banniere = _banniere(moteur, brut)
    with Session(moteur) as s:
        s.add(Notification(destinataire_id=ident, titre="Fuite", type="ticket_update"))
        s.commit()
    assert banniere.get(ROUTE).status_code == 404, "une autre notification n'est pas une alerte"
    _publier(conseil)
    assert banniere.get(ROUTE).status_code == 200
    with Session(moteur) as s:
        alerte = s.exec(select(Notification).where(Notification.type == porte.TYPE_POUSSE)).one()
        alerte.cree_le = horloge.maintenant() - RECENTE - timedelta(minutes=1)
        s.add(alerte)
        s.commit()
    assert banniere.get(ROUTE).status_code == 404


def test_un_dossier_devenu_illisible_se_tait(moteur, scene):
    """Les droits se jugent à la LECTURE : réservée au conseil après l'alerte, l'actualité
    ne donne plus ni extrait à la bannière, ni pastille à la cloche."""
    conseil, telephone, _, _, brut = scene
    ident = _publier(conseil)
    assert telephone.get("/notifications").json()[0]["etiquettes"]
    with Session(moteur) as s:
        ticket = s.get(Ticket, ident)
        ticket.public_cible = '["conseil_syndical"]'
        s.add(ticket)
        s.commit()
    assert _banniere(moteur, brut).get(ROUTE).status_code == 404
    assert telephone.get("/notifications").json()[0]["etiquettes"] == []


def test_la_banniere_et_la_cloche_disent_le_meme_texte(moteur, scene):
    """Par les trois chemins du geste ⚡, et sans description : le repli."""
    conseil, telephone, _, _, brut = scene

    def lus() -> tuple[str, str]:
        extrait = _banniere(moteur, brut).get(ROUTE).json()["extrait"]
        return extrait, telephone.get("/notifications").json()[0]["corps"]

    _publier(conseil)
    assert lus() == ("Coupure d'eau générale ce matin.",) * 2
    ident = _publier(conseil, urgente=False)
    assert conseil.patch(f"/tickets/{ident}", json={"urgente": True}).status_code == 200
    assert lus() == ("Coupure d'eau générale ce matin.",) * 2
    #  La Suite qui la rend urgente parle à la place de la description.
    ident = _publier(conseil, urgente=False)
    suite = {"type": "commentaire", "contenu": "<p>Elle dure.</p>", "urgente": True}
    assert conseil.post(f"/tickets/{ident}/evolutions", json=suite).status_code == 201
    assert lus() == ("Elle dure.",) * 2
    _publier(conseil, description="<p>&nbsp;</p>")
    assert lus() == (CORPS_DE_REPLI,) * 2
    _publier(conseil, description=f"<p>{'eau coupée ' * 60}</p>")
    extrait, corps = lus()
    assert extrait == corps and extrait.endswith("…") and len(extrait) <= EXTRAIT_MAX


# ── 2. Le jeton tombe avec l'appareil ────────────────────────────────────────


def _par_la_deconnexion(moteur, telephone, ident, abonnement):
    assert telephone.delete(f"/appareils/{abonnement}").status_code == 204


def _par_les_sessions(moteur, telephone, ident, abonnement):
    with Session(moteur) as s:
        revoquer_sessions(s, ident)
        s.commit()


def _par_un_rejeu(moteur, telephone, ident, abonnement):
    with Session(moteur) as s:
        fermer_apres_rejeu(s, ident)
        s.commit()


def _par_la_purge(moteur, telephone, ident, abonnement):
    with Session(moteur) as s:
        appareil = s.exec(select(Appareil).where(Appareil.abonnement == abonnement)).one()
        appareil.vu_le = horloge.maintenant() - timedelta(days=ABANDON_JOURS + 1)
        s.add(appareil)
        s.commit()
        assert purger_abandonnes(s) == 1
        s.commit()


def _par_un_jeton_perime(moteur, telephone, ident, abonnement):
    with Session(moteur) as s:
        porte.avertir_dans(s, {ident: True})


def _par_la_desactivation(moteur, telephone, ident, abonnement):
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    assert admin.patch(f"/admin/utilisateurs/{ident}", json={"actif": False}).status_code == 200


def _par_la_suppression(moteur, telephone, ident, abonnement):
    with Session(moteur) as s:
        supprimer_compte(s, ident)
        s.commit()


@pytest.mark.parametrize(
    "retirer",
    [
        _par_la_deconnexion,
        _par_les_sessions,
        _par_un_rejeu,
        _par_la_purge,
        _par_un_jeton_perime,
        _par_la_desactivation,
        _par_la_suppression,
    ],
)
def test_le_jeton_tombe_avec_l_appareil(moteur, scene, monkeypatch, retirer):
    class Perime:
        def transmettre(self, envoi):
            return Resultat("jeton_perime")

    monkeypatch.setattr(transport, "TRANSPORT", Perime())
    conseil, telephone, ident, abonnement, brut = scene
    _publier(conseil)
    banniere = _banniere(moteur, brut)
    assert banniere.get(ROUTE).status_code == 200
    retirer(moteur, telephone, ident, abonnement)
    assert banniere.get(ROUTE).status_code == 401
    with Session(moteur) as s:
        assert s.exec(select(JetonAvertissement)).all() == [], "la ligne même est partie"


def test_un_mot_de_passe_change_ou_temporaire_fait_taire_le_jeton(moteur, scene):
    conseil, _, ident, _, brut = scene
    _publier(conseil)
    banniere = _banniere(moteur, brut)
    with Session(moteur) as s:
        user = s.get(Utilisateur, ident)
        user.mot_de_passe_a_changer = True
        s.add(user)
        s.commit()
    assert banniere.get(ROUTE).status_code == 401
    with Session(moteur) as s:
        user = s.get(Utilisateur, ident)
        user.mot_de_passe_a_changer = False
        s.add(user)
        s.commit()
    assert banniere.get(ROUTE).status_code == 200
    with Session(moteur) as s:
        user = s.get(Utilisateur, ident)
        user.hashed_password = "autre"
        s.add(user)
        s.commit()
    assert banniere.get(ROUTE).status_code == 401


def test_le_jeton_expire_puis_se_purge(moteur, scene):
    conseil, _, _, _, brut = scene
    _publier(conseil)
    with Session(moteur) as s:
        ligne = s.exec(select(JetonAvertissement)).one()
        ligne.expire_le = horloge.maintenant() - timedelta(seconds=1)
        s.add(ligne)
        s.commit()
    assert _banniere(moteur, brut).get(ROUTE).status_code == 401
    with Session(moteur) as s:
        assert purger_echus(s, horloge.maintenant()) == 1
        s.commit()
        assert s.exec(select(JetonAvertissement)).all() == []
        assert len(s.exec(select(Appareil)).all()) == 1, "l'appareil, lui, sonne toujours"


# ── 3. Un appareil, un compte, un jeton ──────────────────────────────────────


@pytest.mark.parametrize("neuf", [False, True], ids=["même abonnement", "abonnement neuf"])
def test_un_telephone_qui_change_de_compte_perd_son_jeton(moteur, scene, neuf):
    """La ligne d'appareil change de main, elle ne disparaît pas : la cascade n'y fait rien."""
    conseil, _, ident, abonnement, brut = scene
    with Session(moteur) as s:
        jeton_push = s.exec(select(Appareil.jeton)).one()
        avant = s.get(Utilisateur, ident)
        empreintes = (avant.hashed_password, avant.generation_sessions)
    second, ident_2 = client_http(moteur, RoleUtilisateur.résident)
    with Session(moteur) as s:
        #  Le pire cas : deux comptes à la même empreinte. Le retrait seul protège.
        user = s.get(Utilisateur, ident_2)
        assert (user.hashed_password, user.generation_sessions) == empreintes
    _publier(conseil)
    corps = {
        "jeton": jeton_push,
        "abonnement": secrets.token_urlsafe(24) if neuf else abonnement,
    }
    assert second.post("/appareils", json=corps).status_code == 204
    assert _banniere(moteur, brut).get(ROUTE).status_code == 401
    with Session(moteur) as s:
        assert s.exec(select(JetonAvertissement)).all() == []


def test_reenregistrer_le_meme_telephone_garde_son_jeton(moteur, scene):
    """L'app ré-enregistre son appareil à chaque ouverture : la bannière ne s'éteint pas."""
    conseil, telephone, _, abonnement, brut = scene
    _publier(conseil)
    with Session(moteur) as s:
        jeton_push = s.exec(select(Appareil.jeton)).one()
    corps = {"jeton": jeton_push, "abonnement": abonnement}
    assert telephone.post("/appareils", json=corps).status_code == 204
    assert _banniere(moteur, brut).get(ROUTE).status_code == 200


def test_en_demander_un_autre_remplace_le_precedent(moteur, scene):
    conseil, telephone, _, abonnement, brut = scene
    _publier(conseil)
    r = telephone.post(f"/appareils/{abonnement}/jeton-lecture")
    assert r.status_code == 201 and set(r.json()) == {"jeton", "expire_le"}
    assert _banniere(moteur, brut).get(ROUTE).status_code == 401
    assert _banniere(moteur, r.json()["jeton"]).get(ROUTE).status_code == 200
    with Session(moteur) as s:
        ligne = s.exec(select(JetonAvertissement)).one()
        restant = ligne.expire_le - horloge.maintenant()
        duree = PORTEES["avertissement"].duree
        assert duree - timedelta(minutes=5) < restant <= duree


def test_l_appareil_d_un_autre_compte_rend_404(moteur, scene):
    _, _, _, abonnement, _ = scene
    voisin, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    assert voisin.post(f"/appareils/{abonnement}/jeton-lecture").status_code == 404
    anonyme, _ = client_http(moteur, None)
    assert anonyme.post(f"/appareils/{abonnement}/jeton-lecture").status_code == 401
    assert anonyme.get(ROUTE).status_code == 401


# ── 4. Empreinte seule, et rien au journal ───────────────────────────────────


def test_le_jeton_ne_se_garde_que_par_son_empreinte_et_ne_se_journalise_pas(moteur, caplog):
    with caplog.at_level(logging.DEBUG):
        telephone, _ = client_http(moteur, RoleUtilisateur.résident)
        _, brut = relier_un_telephone(telephone)
        _banniere(moteur, brut).get(ROUTE)
    with Session(moteur) as s:
        ligne = s.exec(select(JetonAvertissement)).one()
        assert len(ligne.empreinte) == 64 and brut not in ligne.model_dump_json()
    for enregistrement in caplog.records:
        for debut in range(0, len(brut) - 12):
            assert brut[debut : debut + 12] not in enregistrement.getMessage()
