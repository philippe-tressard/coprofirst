"""Joindre un fichier à un objet exige de pouvoir le lire (#4235).

La règle de lecture vit à `visibility/fichiers` (#2154) ; joindre l'appelle. `pieces_admises` ne garde, de ce qu'un client envoie, que ce que son
auteur lit déjà — sa photo à peine envoyée comprise — et ce que l'objet citait avant lui.
"""

from __future__ import annotations

import ast
import json
import uuid

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, Utilisateur
from app.models.fichiers_recus import FichierRecu
from app.models.tickets import MessageTicket, Ticket, TicketEvolution
from app.routers.tickets import apercu
from app.utils.visibility.fichiers import pieces_admises
from tests.aides_base import poser
from tests.aides_courriel import image_png
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_sources import modules_app
from tests.aides_suivi import affaire_ouverte

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)


def _url() -> str:
    return f"/uploads/fichiers/{uuid.uuid4().hex}_photo.jpg"


@pytest.fixture()
def monde(moteur):
    """Un résident, sa pièce à peine envoyée, et une pièce qu'il ne lit pas."""
    http, moi = client_http(moteur, RoleUtilisateur.propriétaire)
    sienne, autre = _url(), _url()
    poser(moteur, FichierRecu(cle=sienne.removeprefix("/uploads/"), auteur_id=moi))
    affaire_ouverte(moteur, "Réservée", confidentiel=True, photos_urls=json.dumps([autre]))
    return http, moi, sienne, autre


def _lit(http, url: str) -> bool:
    r = http.get("/auth/verifier-acces", headers={"X-Forwarded-Uri": url})
    assert r.status_code in (204, 404), r.text
    return r.status_code == 204


def test_un_dossier_ne_joint_que_ce_que_son_auteur_lit(monde):
    http, _, sienne, autre = monde
    assert _lit(http, sienne) and not _lit(http, autre)
    for champ in ("photos_urls", "fichiers_urls"):
        corps = {"titre": "Fuite", "description": "<p>x</p>", "categorie": "panne"}
        r = http.post("/tickets", json={**corps, champ: [sienne, autre]})
        assert r.status_code == 201, r.text
        assert r.json()[champ] == [sienne]
    assert _lit(http, sienne) and not _lit(http, autre)


@pytest.mark.parametrize(
    "fichier",
    [("a.pdf", b"%PDF-1.4\n%%EOF\n", "application/pdf"), ("a.png", image_png(8), "image/png")],
    ids=["document", "photo"],
)
def test_ce_qu_on_vient_d_envoyer_se_joint(moteur, disque_jetable, fichier):
    """Le parcours entier, par la vraie porte des téléversements : dossier, suite, message."""
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire)

    def envoi() -> str:
        return http.post("/uploads/fichier", files={"file": fichier}).json()["url"]

    url = envoi()
    corps = {"titre": "Fuite", "description": "<p>x</p>", "categorie": "panne"}
    cree = http.post("/tickets", json={**corps, "photos_urls": [url], "fichiers_urls": [url]})
    assert (cree.json()["photos_urls"], cree.json()["fichiers_urls"]) == ([url], [url])
    base = f"/tickets/{cree.json()['id']}"
    for chemin, champs in (("evolutions", {"type": "commentaire"}), ("messages", {})):
        neuve = envoi()
        r = http.post(f"{base}/{chemin}", json={"contenu": "x", "fichiers_urls": [neuve], **champs})
        assert r.json()["fichiers_urls"] == [neuve], r.text
    neuve = envoi()
    r = http.patch(base, json={"photos_urls": [url, neuve]})
    assert r.json()["photos_urls"] == [url, neuve]


def test_ni_une_suite_ni_un_message_ni_une_correction(moteur, monde):
    http, moi, sienne, autre = monde
    affaire = affaire_ouverte(moteur, "La mienne", auteur_id=moi)
    pieces = {"fichiers_urls": [autre, sienne]}
    base = f"/tickets/{affaire}"
    suite = http.post(f"{base}/evolutions", json={"type": "commentaire", "contenu": "x", **pieces})
    message = http.post(f"{base}/messages", json={"contenu": "x", **pieces})
    corrige = http.patch(f"{base}/messages/{message.json()['id']}", json={"contenu": "y", **pieces})
    for r in (suite, message, corrige):
        assert r.status_code in (200, 201), r.text
        assert r.json()["fichiers_urls"] == [sienne]
    r = http.patch(base, json={"photos_urls": [autre, sienne], **pieces})
    assert r.status_code == 200, r.text
    assert (r.json()["photos_urls"], r.json()["fichiers_urls"]) == ([sienne], [sienne])
    assert not _lit(http, autre)
    with Session(moteur) as s:
        assert autre not in s.get(Ticket, affaire).fichiers_urls


def test_corriger_un_texte_garde_les_pieces_d_un_autre(moteur, monde):
    """Le fichier que l'objet citait reste, même si celui qui corrige ne le lit pas par
    ailleurs : une Suite du conseil, un message, une affaire."""
    _, moi, _, autre = monde
    cs, conseil = client_http(moteur, RoleUtilisateur.conseil_syndical)
    ancienne = _url()  # ni reçue par la porte, ni citée ailleurs : d'avant le registre
    affaire = affaire_ouverte(moteur, "x", auteur_id=moi, photos_urls=json.dumps([ancienne]))
    suite, message = poser(
        moteur,
        TicketEvolution(
            ticket_id=affaire,
            type="commentaire",
            contenu="x",
            auteur_id=conseil,
            fichiers_urls=json.dumps([ancienne]),
        ),
        MessageTicket(
            ticket_id=affaire,
            contenu="x",
            auteur_id=conseil,
            fichiers_urls=json.dumps([ancienne]),
        ),
    )
    for chemin in (f"evolutions/{suite}", f"messages/{message}"):
        corps = {"contenu": "y", "fichiers_urls": [ancienne]}
        r = cs.patch(f"/tickets/{affaire}/{chemin}", json=corps)
        assert r.status_code == 200, r.text
        assert r.json()["fichiers_urls"] == [ancienne]


def test_l_apercu_d_une_diffusion_ne_lit_que_ce_qu_il_peut_joindre(monde, monkeypatch):
    http, _, sienne, autre = monde
    jointes: list[str] = []
    compose = apercu.apercu_email

    def note(*args, **champs):
        jointes.extend(champs["pieces_jointes"])
        return compose(*args, **champs)

    monkeypatch.setattr(apercu, "apercu_email", note)
    corps = {"titre": "Fuite", "description": "<p>x</p>", "categorie": "panne"}
    canaux = {"envoyer_auteur": True}
    pieces = {"photos_urls": [autre, sienne], "fichiers_urls": [autre]}
    r = http.post("/tickets/apercu-diffusion", json={**corps, **canaux, **pieces})
    assert r.status_code == 200, r.text
    assert jointes == [sienne]


def test_ce_que_l_objet_cite_deja_se_garde(moteur, monde):
    """Sans condition de lecture : une pièce ne se perd pas parce qu'un autre corrige."""
    _, moi, sienne, autre = monde
    with Session(moteur) as s:
        resident = s.get(Utilisateur, moi)
        assert pieces_admises(s, resident, [autre, sienne]) == [sienne]
        assert pieces_admises(s, resident, [autre, sienne], deja=[autre]) == [autre, sienne]


def test_chaque_route_qui_ecrit_les_pieces_du_corps_les_juge():
    """`photos_json(body.…)` dans un routeur : sa fonction, ou celle qui l'appelle, passe par
    `pieces_admises` — la correction d'une affaire les juge dans `mise_a_jour`."""
    oublis, lues = [], 0
    for m in modules_app("routers/tickets"):
        for f in ast.walk(m.arbre):
            if not isinstance(f, ast.FunctionDef):
                continue
            source = ast.unparse(f)
            if "photos_json(body." in source or "photos_json(pieces_admises" in source:
                lues += 1
                if "pieces_admises(" not in source:
                    oublis.append(f"{m.rel}:{f.name}")
    assert lues >= 5, "le contrôle ne mesure plus rien"
    assert oublis == []
