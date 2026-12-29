"""🔒 L'alerte d'un dossier urgent : le téléphone du conseil et de l'administration sonne (#4325).

Décision de Philippe du 29/12/2026 (`utils/alerte_dossier`). Ce fichier tient :

1. **chaque chemin de l'urgence** — création, correction (`urgente` et `priorite`), Suite
   ajoutée ou corrigée, bogue reclassé —, par les vraies routes ;
2. **une notification par personne**, à la création comme au passage, et rien au second geste ;
3. **qui la reçoit** : le conseil et l'administration, jamais un autre résident ni l'auteur du
   geste, et selon le profil de chacun ; le syndic garde sa cloche, qui ne sonne pas ;
4. **ce que lit le téléphone** : la bannière sert ce dossier ;
5. **aucune écriture de la priorité** hors des chemins qui appellent l'alerte.
"""

from __future__ import annotations

import ast

import pytest
from sqlmodel import Session, select

from app.models.core import ConfigSite, Notification, RoleUtilisateur, StatutUtilisateur
from app.utils.alerte_dossier import CORPS_DE_REPLI
from app.utils.push import porte
from app.utils.services import SERVICE_PUSH, cle_actif
from tests.aides_appareils import relier_un_telephone
from tests.aides_base import compte
from tests.aides_http import client_au_jeton, client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_sources import modules_app

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

DESCRIPTION = "<p>De l&#x27;eau <strong>coule</strong> sous la porte.</p>"
TEXTE = "De l'eau coule sous la porte."


class Scene:
    """Un résident qui dépose, deux membres du conseil, un administrateur, un syndic, un voisin."""

    def __init__(self, moteur):
        self.moteur = moteur
        self.resident, self.resident_id = client_http(moteur, RoleUtilisateur.résident)
        self.conseil, self.conseil_id = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            self.autre_cs = compte(s, prefixe="cs2", roles_json="conseil_syndical").id
            self.admin = compte(s, prefixe="adm", roles_json="admin").id
            self.syndic = compte(
                s, prefixe="syn", roles_json="externe", statut=StatutUtilisateur.syndic
            ).id
            self.voisin = compte(s, prefixe="voisin", roles_json="résident,propriétaire").id
            compte(s, prefixe="parti", roles_json="conseil_syndical", actif=False)
        self.traitants = {self.conseil_id, self.autre_cs, self.admin}

    def deposer(self, http=None, **champs) -> int:
        corps = {"titre": "Fuite", "description": DESCRIPTION, "categorie": "panne"}
        r = (http or self.resident).post("/tickets", json=corps | champs)
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def corriger(self, ident: int, http=None, **champs) -> None:
        r = (http or self.conseil).patch(f"/tickets/{ident}", json=champs)
        assert r.status_code == 200, r.text

    def suivre(self, ident: int, http=None, **champs) -> int:
        corps = {"type": "commentaire", "contenu": "<p>Elle grossit.</p>"}
        r = (http or self.conseil).post(f"/tickets/{ident}/evolutions", json=corps | champs)
        assert r.status_code == 201, r.text
        return r.json()["id"]

    def cloches(self, ident: int) -> list[Notification]:
        with Session(self.moteur) as s:
            return list(
                s.exec(select(Notification).where(Notification.lien == f"/tickets/{ident}")).all()
            )

    def alertes(self, ident: int) -> list[Notification]:
        return [n for n in self.cloches(ident) if n.type == porte.TYPE_POUSSE]

    def alertes_de(self, ident: int) -> list[int]:
        return sorted(n.destinataire_id for n in self.alertes(ident))


@pytest.fixture
def scene(moteur):
    return Scene(moteur)


# ── 1 et 2. Chaque chemin, une notification par personne, une fois par passage ─


def test_un_dossier_cree_urgent_pose_une_seule_notification_par_personne(scene):
    ident = scene.deposer(urgente=True)
    assert scene.alertes_de(ident) == sorted(scene.traitants)
    #  Le doublon : la cloche ordinaire d'un nouveau dossier ne s'ajoute pas à l'alerte.
    avertis = [n.destinataire_id for n in scene.cloches(ident)]
    assert sorted(avertis) == sorted(scene.traitants | {scene.syndic})
    for alerte in scene.alertes(ident):
        assert (alerte.titre, alerte.corps) == ("Nouveau ticket : Fuite", TEXTE)
        assert alerte.urgente


def test_un_dossier_ordinaire_ne_sonne_pas(scene):
    ident = scene.deposer()
    assert scene.alertes(ident) == []
    assert {n.destinataire_id for n in scene.cloches(ident)} == scene.traitants


@pytest.mark.parametrize("geste", [{"urgente": True}, {"priorite": "haute"}])
def test_corriger_un_dossier_en_urgent_sonne_une_fois(scene, geste):
    ident = scene.deposer()
    scene.corriger(ident, **geste)
    attendus = sorted(scene.traitants - {scene.conseil_id})
    assert scene.alertes_de(ident) == attendus
    assert {(a.titre, a.corps) for a in scene.alertes(ident)} == {("⚡ Fuite", TEXTE)}
    #  Déjà urgent : ni la même correction, ni un autre état, ni une Suite ne resonnent.
    scene.corriger(ident, **geste)
    scene.corriger(ident, statut="en_cours", urgente=True)
    scene.suivre(ident, urgente=True)
    assert scene.alertes_de(ident) == attendus


def test_l_auteur_qui_marque_son_dossier_urgent_previent_le_conseil(scene):
    """L'urgence appartient à qui la vit (`options.OPTIONS_RESERVEES_AU_CS`)."""
    ident = scene.deposer()
    scene.corriger(ident, scene.resident, urgente=True)
    assert scene.alertes_de(ident) == sorted(scene.traitants)


def test_une_suite_qui_rend_le_dossier_urgent_sonne_avec_son_texte(scene):
    ident = scene.deposer()
    scene.suivre(ident, urgente=True)
    assert scene.alertes_de(ident) == sorted(scene.traitants - {scene.conseil_id})
    assert {a.corps for a in scene.alertes(ident)} == {"Elle grossit."}


def test_une_suite_corrigee_qui_rend_le_dossier_urgent_sonne(scene):
    ident = scene.deposer()
    evol = scene.suivre(ident)
    assert scene.alertes(ident) == []
    r = scene.conseil.patch(f"/tickets/{ident}/evolutions/{evol}", json={"urgente": True})
    assert r.status_code == 200, r.text
    assert scene.alertes_de(ident) == sorted(scene.traitants - {scene.conseil_id})


@pytest.mark.parametrize("chemin", ["corriger", "suivre"])
def test_l_auteur_membre_du_conseil_ne_recoit_que_l_alerte(moteur, scene, chemin):
    """« Votre dossier est mis à jour » et « ⚡ » pour le même geste : un seul avis."""
    auteur, auteur_id = client_http(moteur, RoleUtilisateur.conseil_syndical)
    ident = scene.deposer(auteur)
    avant = [n.id for n in scene.cloches(ident)]
    getattr(scene, chemin)(ident, urgente=True)
    neuves = [
        n for n in scene.cloches(ident) if n.id not in avant and n.destinataire_id == auteur_id
    ]
    assert [n.type for n in neuves] == [porte.TYPE_POUSSE]


def test_un_auteur_resident_garde_sa_cloche_ordinaire(scene):
    ident = scene.deposer()
    scene.corriger(ident, urgente=True)
    siennes = [n for n in scene.cloches(ident) if n.destinataire_id == scene.resident_id]
    assert [n.type for n in siennes] == ["ticket_update"]


def test_un_bogue_ne_sonne_que_devenu_dossier_du_conseil(scene):
    """Un bogue ne regarde que le gestionnaire du site (#1191) ; reclassé, son urgence est neuve."""
    ident = scene.deposer(categorie="bug", urgente=True)
    scene.corriger(ident, scene.resident, urgente=True)
    assert scene.alertes(ident) == []
    scene.corriger(ident, scene.resident, categorie="panne")
    assert scene.alertes_de(ident) == sorted(scene.traitants)


def test_une_actualite_urgente_devenue_dossier_ne_resonne_pas(scene):
    ident = scene.deposer(scene.conseil, categorie="actualite", urgente=True)
    avant = scene.alertes_de(ident)
    assert scene.voisin in avant  # le témoin : l'actualité, elle, va à ses lecteurs
    scene.corriger(ident, categorie="panne")
    assert scene.alertes_de(ident) == avant


def test_un_dossier_sans_texte_a_son_repli(scene):
    ident = scene.deposer(
        scene.conseil, description="<p>&nbsp;</p>", debut="2027-01-04T09:00:00", urgente=True
    )
    assert {a.corps for a in scene.alertes(ident)} == {CORPS_DE_REPLI}


# ── 3. Qui la reçoit ─────────────────────────────────────────────────────────


def test_l_auteur_du_geste_n_est_pas_prevenu(scene):
    ident = scene.deposer(scene.conseil, urgente=True)
    assert scene.alertes_de(ident) == sorted(scene.traitants - {scene.conseil_id})


def test_le_syndic_garde_sa_cloche_et_son_telephone_ne_sonne_pas(scene):
    """Ce qu'il recevait avant l'alerte, ni plus ni moins — qu'il lise le dossier ou non."""
    for champs in ({}, {"public_cible": ["résidents"]}):
        ident = scene.deposer(scene.conseil, urgente=True, **champs)
        siennes = [n for n in scene.cloches(ident) if n.destinataire_id == scene.syndic]
        assert [(n.type, n.titre, n.corps, n.urgente) for n in siennes] == [
            ("ticket_update", "Nouveau ticket : Fuite", DESCRIPTION, True)
        ]
        #  Le voisin lit le second, ouvert à tous : il n'est pas prévenu pour autant.
        assert scene.voisin not in {n.destinataire_id for n in scene.cloches(ident)}


@pytest.mark.parametrize("chemin", ["corriger", "suivre"])
def test_le_syndic_n_apprend_pas_un_dossier_devenu_urgent(scene, chemin):
    ident = scene.deposer(scene.conseil, public_cible=["résidents"])
    getattr(scene, chemin)(ident, urgente=True)
    assert scene.alertes(ident) != []
    assert scene.syndic not in {n.destinataire_id for n in scene.cloches(ident)}


@pytest.mark.parametrize("role", ["conseil_syndical", "admin"])
def test_un_syndic_du_conseil_suit_la_regle_du_conseil(moteur, scene, role):
    with Session(moteur) as s:
        double = compte(s, prefixe="dbl", roles_json=role, statut=StatutUtilisateur.syndic).id
    cree, devenu = scene.deposer(urgente=True), scene.deposer()
    avant = {n.id for n in scene.cloches(devenu)}
    scene.corriger(devenu, urgente=True)
    neuves = [n for n in scene.cloches(devenu) if n.id not in avant]
    for avis in (scene.cloches(cree), neuves):
        siens = [n.type for n in avis if n.destinataire_id == double]
        assert siens == [porte.TYPE_POUSSE]


def test_la_cloche_coupee_au_profil_ne_sonne_pas(scene, monkeypatch):
    from app.utils import cloche

    vraie = cloche.cloche_autorisee
    monkeypatch.setattr(
        cloche, "cloche_autorisee", lambda u, b: u.id != scene.admin and vraie(u, b)
    )
    assert scene.alertes_de(scene.deposer(urgente=True)) == sorted(scene.traitants - {scene.admin})


# ── 4. Le téléphone ──────────────────────────────────────────────────────────


def test_le_telephone_du_conseil_sonne_et_lit_le_dossier(moteur, scene, monkeypatch):
    partis: list[dict] = []
    monkeypatch.setattr(porte, "lancer", lambda _copro, en_attente: partis.append(en_attente))
    with Session(moteur) as s:
        s.add(ConfigSite(cle=cle_actif(SERVICE_PUSH), valeur="1"))
        s.commit()
    _, brut = relier_un_telephone(scene.conseil)
    ident = scene.deposer(urgente=True)
    assert partis == [{i: True for i in scene.traitants}]
    lue = client_au_jeton(moteur, brut).get("/appareils/avertissement").json()
    assert (lue["titre"], lue["extrait"]) == ("Nouveau ticket : Fuite", TEXTE)
    assert lue["lien"] == f"/tickets/{ident}"
    assert "urgent" in {e["texte"] for e in lue["etiquettes"]}


# ── 5. Aucune écriture de la priorité ne passe à côté ────────────────────────

#: Les modules qui écrivent `<dossier>.priorite` : la table des options, lue par trois
#: chemins (`test_alerte_actualite.py` les relève), et la correction, qui en est un.
ECRIVENT_LA_PRIORITE = {"routers/tickets/options.py", "routers/tickets/mise_a_jour.py"}

#: Ceux qui CONSTRUISENT un dossier à une autre priorité que « normale » : raison.
NAISSENT_AUTREMENT = {
    "demo/affaires.py": "les données de la démonstration : personne n'y est prévenu",
    "routers/tickets/apercu.py": "un brouillon pour l'aperçu, jamais enregistré",
}


def _affectent(arbre: ast.AST) -> bool:
    return any(
        isinstance(cible, ast.Attribute) and cible.attr == "priorite"
        for n in ast.walk(arbre)
        if isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign))
        for cible in (n.targets if isinstance(n, ast.Assign) else [n.target])
    ) or any(
        isinstance(n, ast.Call)
        and getattr(n.func, "id", None) == "setattr"
        and any(isinstance(a, ast.Constant) and a.value == "priorite" for a in n.args)
        for n in ast.walk(arbre)
    )


def _construisent(arbre: ast.AST) -> bool:
    return any(
        k.arg == "priorite"
        and not (isinstance(k.value, ast.Constant) and k.value.value == "normale")
        for n in ast.walk(arbre)
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "Ticket"
        for k in n.keywords
    )


def test_le_controle_voit_une_ecriture_de_la_priorite():
    assert _affectent(ast.parse("t.priorite = 'haute'"))
    assert _affectent(ast.parse("setattr(t, 'priorite', 'haute')"))
    assert not _affectent(ast.parse("x = t.priorite"))
    assert _construisent(ast.parse("Ticket(priorite='haute')"))
    assert not _construisent(ast.parse("Ticket(priorite='normale')"))


def test_aucune_ecriture_de_la_priorite_ne_passe_a_cote_de_l_alerte():
    modules = list(modules_app())
    assert {m.rel for m in modules if _affectent(m.arbre)} == ECRIVENT_LA_PRIORITE
    assert {m.rel for m in modules if _construisent(m.arbre)} == set(NAISSENT_AUTREMENT)
