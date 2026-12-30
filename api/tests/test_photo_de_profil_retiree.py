"""Retirer sa photo de profil (#4351) : aussi simple que l'ajouter, et pour soi seul.

La route ne reçoit aucun identifiant : elle n'agit que sur le compte connecté. Le fichier
part après la validation par la porte du remplacement (`fichiers_sans_porteur`), donc noté
pour l'autre nœud, et la ligne qui gardait sa clé avec lui.
"""

from __future__ import annotations

import io

from PIL import Image
from sqlmodel import Session, select

from app import contexte
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.fichiers_recus import FichierEfface, FichierRecu
from app.utils.effacements import empreinte, rejouer_effacements
from app.utils.stockage import cle_de_url, stockage
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`

ROUTE = "/uploads/avatar"


def _portrait(moteur, ident: int, cle: str) -> str:
    """Pose une photo sur le disque et sur le compte ; rend son adresse."""
    stockage().ecrire(cle, b"image")
    with Session(moteur) as s:
        personne = s.get(Utilisateur, ident)
        personne.photo_url = stockage().url(cle)
        s.add(personne)
        s.commit()
        return personne.photo_url


def _photo(moteur, ident: int) -> str | None:
    with Session(moteur) as s:
        return s.get(Utilisateur, ident).photo_url


def test_retirer_sa_photo_l_ote_du_compte_et_efface_le_fichier(moteur, disque_jetable):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    _portrait(moteur, ident, "avatars/la-mienne.webp")

    r = http.delete(ROUTE)

    assert r.status_code == 204, r.text
    assert http.get("/auth/me").json()["photo_url"] is None
    assert not stockage().existe("avatars/la-mienne.webp"), "le fichier est resté"


def test_sans_photo_le_retrait_repond_sans_erreur(moteur, disque_jetable):
    http, ident = client_http(moteur, RoleUtilisateur.résident)

    assert [http.delete(ROUTE).status_code for _ in range(2)] == [204, 204]
    assert _photo(moteur, ident) is None


def test_la_photo_d_un_autre_compte_est_hors_d_atteinte(moteur, disque_jetable):
    """Même un administrateur, même en nommant l'autre compte ou son fichier."""
    _, autre = client_http(moteur, RoleUtilisateur.résident)
    adresse = _portrait(moteur, autre, "avatars/celle-d-un-autre.webp")
    for role in (RoleUtilisateur.résident, RoleUtilisateur.admin):
        http, ident = client_http(moteur, role)
        _portrait(moteur, ident, f"avatars/{role.value}.webp")

        r = http.request(
            "DELETE",
            ROUTE,
            params={"user_id": autre, "utilisateur_id": autre, "url": adresse},
            json={"user_id": autre, "url": adresse},
        )

        assert r.status_code == 204, r.text
        assert _photo(moteur, ident) is None, "le test n'a rien retiré : il ne prouve rien"
        assert _photo(moteur, autre) == adresse
        assert stockage().existe("avatars/celle-d-un-autre.webp")


def test_sans_session_le_retrait_est_refuse(moteur, disque_jetable):
    http, _ = client_http(moteur, None)

    assert http.delete(ROUTE).status_code == 401


def test_l_envoi_note_suit_la_photo_retiree_et_l_autre_noeud_l_efface(
    moteur, disque_jetable, monkeypatch, tmp_path_factory
):
    """De l'envoi au retrait : la ligne de l'envoi part, et le pair rejoue l'effacement."""
    monkeypatch.setattr(contexte, "nouvelle_session", lambda: Session(moteur))
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    image = io.BytesIO()
    Image.new("RGB", (8, 8), "navy").save(image, "PNG")
    recu = http.post(ROUTE, files={"file": ("portrait.png", image.getvalue(), "image/png")})
    assert recu.status_code == 200, recu.text
    cle = cle_de_url(recu.json()["url"])
    pair = tmp_path_factory.mktemp("pair")
    (pair / "avatars").mkdir()
    (pair / cle).write_bytes(stockage().lire(cle))  # la copie de la nuit
    with Session(moteur) as s:
        assert s.exec(select(FichierRecu).where(FichierRecu.cle == cle)).all()

    assert http.delete(ROUTE).status_code == 204

    assert not stockage().existe(cle)
    with Session(moteur) as s:
        assert not s.exec(select(FichierRecu).where(FichierRecu.cle == cle)).all()
        assert s.exec(select(FichierEfface.empreinte)).all() == [empreinte(cle)]
        assert rejouer_effacements(s, racine=pair, appliquer=True)["fichiers_effaces"] == 1
    assert not (pair / cle).exists(), "la photo retirée reviendrait avec l'autre nœud"
