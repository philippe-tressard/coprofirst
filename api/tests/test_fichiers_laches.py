"""Un fichier qu'un geste cesse de citer part après la validation (#3832) — un test par geste.

🔴 Le défaut : remplacer sa photo de profil, retirer une photo d'une petite annonce,
supprimer une annonce laissaient le fichier sur le disque, sans plus aucune ligne qui
le cite. La règle, écrite une fois : `utils/fichiers_sans_porteur`.

Ce que la règle garde aussi :
- un fichier qu'une AUTRE ligne cite encore reste ;
- retirer d'une annonce une adresse qu'elle ne portait pas n'efface rien : sinon
  l'auteur d'une annonce effacerait le fichier de n'importe qui ;
- un `rollback` garde tout (la suppression de compte le tient,
  `test_suppression_compte_restes.py`).
"""

from __future__ import annotations

import json

from sqlmodel import Session

from app.models.communaute import PetiteAnnonce
from app.models.core import RoleUtilisateur, Utilisateur
from app.routers import uploads
from app.utils.stockage import stockage
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`


def _ecrire(cle: str) -> str:
    stockage().ecrire(cle, b"image")
    return stockage().url(cle)


def _annonce(moteur, auteur_id: int, *urls: str) -> int:
    with Session(moteur) as s:
        annonce = PetiteAnnonce(
            titre="Vélo",
            description="Vélo de ville.",
            auteur_id=auteur_id,
            perimetre_cible=None,
            photos_json=json.dumps(list(urls)),
        )
        s.add(annonce)
        s.commit()
        return annonce.id


def test_remplacer_sa_photo_de_profil_efface_l_ancienne(moteur, disque_jetable, monkeypatch):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    ancienne = _ecrire("avatars/ancienne.webp")
    with Session(moteur) as s:
        compte = s.get(Utilisateur, ident)
        compte.photo_url = ancienne
        s.add(compte)
        s.commit()
    #  Le réencodage de l'image n'est pas l'objet du test : la photo reçue s'écrit telle quelle.
    monkeypatch.setattr(uploads, "_save_image", lambda *a, **k: _ecrire("avatars/neuve.webp"))

    r = http.post("/uploads/avatar", files={"file": ("photo.jpg", b"x", "image/jpeg")})

    assert r.status_code == 200, r.text
    assert stockage().existe("avatars/neuve.webp")
    assert not stockage().existe("avatars/ancienne.webp"), "l'ancienne photo est restée"


def test_retirer_une_photo_d_annonce_l_efface(moteur, disque_jetable):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    retiree, gardee = _ecrire("annonces/retiree.webp"), _ecrire("annonces/gardee.webp")
    annonce_id = _annonce(moteur, ident, retiree, gardee)

    r = http.delete(f"/annonces/{annonce_id}/photo", params={"url": retiree})

    assert r.status_code == 200, r.text
    assert not stockage().existe("annonces/retiree.webp"), "la photo retirée est restée"
    assert stockage().existe("annonces/gardee.webp")


def test_retirer_une_adresse_que_l_annonce_ne_porte_pas_n_efface_rien(moteur, disque_jetable):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    annonce_id = _annonce(moteur, ident, _ecrire("annonces/la-mienne.webp"))
    #  Un fichier que rien ne cite — l'envoi en cours d'un autre, par exemple.
    autre = _ecrire("annonces/envoi-en-cours.webp")

    http.delete(f"/annonces/{annonce_id}/photo", params={"url": autre})

    assert stockage().existe("annonces/envoi-en-cours.webp")


def test_supprimer_une_annonce_efface_ses_photos_sauf_celles_citees_ailleurs(
    moteur, disque_jetable
):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    seule, partagee = _ecrire("annonces/seule.webp"), _ecrire("annonces/partagee.webp")
    annonce_id = _annonce(moteur, ident, seule, partagee)
    _annonce(moteur, ident, partagee)

    r = http.delete(f"/annonces/{annonce_id}")

    assert r.status_code == 200, r.text
    assert not stockage().existe("annonces/seule.webp"), (
        "la photo de l'annonce supprimée est restée"
    )
    assert stockage().existe("annonces/partagee.webp"), "une photo citée ailleurs a été effacée"


def test_une_base_illisible_apres_la_validation_ne_fait_pas_echouer_le_geste(
    moteur, disque_jetable, monkeypatch
):
    from app.utils import fichiers_sans_porteur

    def panne(_session):
        raise RuntimeError("base injoignable")

    monkeypatch.setattr(fichiers_sans_porteur, "citations", panne)
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    annonce_id = _annonce(moteur, ident, _ecrire("annonces/gardee-par-prudence.webp"))

    r = http.delete(f"/annonces/{annonce_id}")

    assert r.status_code == 200, r.text
    assert stockage().existe("annonces/gardee-par-prudence.webp")
