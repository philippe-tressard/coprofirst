"""Les photos des sous-sols et de leurs places (#3856) : qui les lit, ce qu'elles taisent.

Ce que le lot promet, et qu'un test rejoué avec le seul compte qui dépose ne verrait pas :
- un AUTRE membre du conseil lit la photo, un copropriétaire non, à la porte de Caddy ;
- le fichier servi ne dit pas où la photo a été prise, sous aucune forme (EXIF, XMP, commentaire) ;
- deux écrans ouverts sur le même sous-sol ne s'effacent pas l'un l'autre ;
- une photo retirée quitte le disque, celle d'un autre objet jamais.

Les images sont fabriquées, les lots inventés (dépôt public).
"""

from __future__ import annotations

import io
import json

import pytest
from PIL import Image
from sqlmodel import Session, select

from app.models.copropriete import Lot
from app.models.core import RoleUtilisateur
from app.models.plan import PlanPhoto
from app.utils.plan import photos as photos_du_plan
from app.utils.stockage import stockage
from tests.aides_http import client_http
from tests.aides_plan_niveaux import fixture_scene_du_plan  # noqa: F401 — la fixture `scene`

LIEU = b"48,51.5000N"


def _photo_localisee(fmt: str = "JPEG") -> bytes:
    """Une image qui dit où elle a été prise : EXIF, et pour un JPEG XMP et commentaire."""
    img = Image.new("RGB", (40, 20), "white")
    exif = img.getexif()
    exif[271] = "AppareilInventé"
    exif.get_ifd(0x8825).update({1: "N", 2: (48.0, 51.0, 30.0), 3: "E", 4: (2.0, 21.0, 0.0)})
    xmp = b'<x:xmpmeta xmlns:x="adobe:ns:meta/" GPSLatitude="' + LIEU + b'"/>'
    sortie = io.BytesIO()
    autres = {"xmp": xmp, "comment": LIEU} if fmt == "JPEG" else {}
    img.save(sortie, format=fmt, exif=exif, **autres)
    return sortie.getvalue()


def _deposer(http, contenu: bytes | None = None, fmt: str = "JPEG") -> str:
    contenu = contenu or _photo_localisee()
    r = http.post(
        "/uploads/fichier", files={"file": (f"parking.{fmt}", contenu, f"image/{fmt}".lower())}
    )
    assert r.status_code == 200, r.text
    return r.json()["url"]


def _retoucher(http, **corps):
    return http.post("/plan/photos", json=corps)


def _ouvre(http, url: str) -> int:
    return http.get("/auth/verifier-acces", headers={"X-Forwarded-Uri": url}).status_code


def _cle(url: str) -> str:
    return url.removeprefix("/uploads/")


def test_le_conseil_les_depose_et_le_schema_les_montre(scene, disque_jetable):
    _, _, conseil, _, ids = scene
    entree, place = _deposer(conseil), _deposer(conseil)
    r = _retoucher(conseil, etage=-1, ajouter=[entree])
    assert r.status_code == 200, r.text
    assert r.json() == {"photos": [entree]}
    assert _retoucher(conseil, lot_id=ids["p1"], ajouter=[place]).status_code == 200

    (sous_sol,) = conseil.get("/lots/schema-coupe").json()["sous_sols"]
    assert sous_sol["photos"] == [entree]
    par_lot = {c["id"]: c["photos"] for g in sous_sol["circulations"] for c in g["lots"]}
    assert par_lot == {ids["p1"]: [place], ids["p2"]: []}


def test_elles_se_lisent_comme_le_schema(scene, disque_jetable):
    """🔴 Le conseil et l'administration ; le propriétaire de la place même, non."""
    base, admin, conseil, proprio, ids = scene
    autre_conseil, _ = client_http(base, RoleUtilisateur.conseil_syndical)
    url = _deposer(conseil)
    assert _ouvre(autre_conseil, url) == 404, "le témoin : sans porteur, l'auteur seul"
    _retoucher(conseil, lot_id=ids["p1"], ajouter=[url])

    assert [_ouvre(c, url) for c in (conseil, autre_conseil, admin)] == [204, 204, 204]
    assert _ouvre(proprio, url) == 404, "une photo où peut se lire une plaque fuit"
    assert proprio.get("/lots/schema-coupe").status_code == 403
    assert _retoucher(proprio, lot_id=ids["p1"], ajouter=[url]).status_code == 403


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_le_fichier_servi_ne_dit_plus_ou_il_a_ete_pris(scene, disque_jetable, fmt):
    _, _, conseil, _, _ = scene
    recu = _photo_localisee(fmt)
    assert Image.open(io.BytesIO(recu)).getexif().get_ifd(0x8825), "le témoin porte un lieu"
    if fmt == "JPEG":
        assert recu.count(LIEU) == 2, "et dans son XMP comme dans son commentaire"

    url = _deposer(conseil, recu, fmt)
    assert url.endswith(".jpg"), "tout format est réencodé, aucun ne se garde tel quel"
    ecrit = stockage().chemin(_cle(url)).read_bytes()
    image = Image.open(io.BytesIO(ecrit))
    assert not dict(image.getexif())
    assert "xmp" not in image.info and "comment" not in image.info
    assert LIEU not in ecrit


def test_deux_ecrans_ouverts_ne_s_effacent_pas(scene, disque_jetable):
    """Chacun n'envoie que son geste : la liste entière, venue d'un écran ancien, effacerait."""
    _, admin, conseil, _, _ = scene
    une, deux = _deposer(conseil), _deposer(admin)
    _retoucher(conseil, etage=-1, ajouter=[une])
    r = _retoucher(admin, etage=-1, ajouter=[deux, deux])
    assert r.json()["photos"] == [une, deux]


def test_une_photo_retiree_quitte_le_disque_et_elle_seule(scene, disque_jetable):
    _, _, conseil, _, ids = scene
    gardee, retiree, ailleurs = (_deposer(conseil) for _ in range(3))
    _retoucher(conseil, etage=-1, ajouter=[gardee, retiree])
    _retoucher(conseil, lot_id=ids["p1"], ajouter=[ailleurs])

    #  `ailleurs` n'est pas à ce niveau : le nommer ici n'efface rien.
    r = _retoucher(conseil, etage=-1, retirer=[retiree, ailleurs])
    assert r.json()["photos"] == [gardee]
    assert [stockage().existe(_cle(u)) for u in (gardee, retiree, ailleurs)] == [True, False, True]

    assert _retoucher(conseil, etage=-1, retirer=[gardee]).json()["photos"] == []
    (sous_sol,) = conseil.get("/lots/schema-coupe").json()["sous_sols"]
    assert sous_sol["photos"] == []


def test_la_cible_videe_garde_sa_ligne(scene, disque_jetable):
    """Supprimée, elle disparaîtrait sous un dépôt qui attend son verrou : une erreur 500."""
    base, _, conseil, _, _ = scene
    url = _deposer(conseil)
    _retoucher(conseil, etage=-1, ajouter=[url])
    _retoucher(conseil, etage=-1, retirer=[url])
    with Session(base) as s:
        assert s.exec(select(PlanPhoto.photos_urls)).all() == ["[]"]


def test_seul_un_sous_sol_ou_sa_place_se_photographie(scene, disque_jetable):
    _, _, conseil, _, ids = scene
    url = _deposer(conseil)
    refus = [
        ({"ajouter": [url]}, 400),
        ({"etage": -1, "lot_id": ids["p1"], "ajouter": [url]}, 400),
        ({"etage": 1, "ajouter": [url]}, 400),
        ({"etage": -7, "ajouter": [url]}, 400),
        ({"lot_id": ids["l1"], "ajouter": [url]}, 400),
        ({"lot_id": 999999, "ajouter": [url]}, 404),
    ]
    assert [_retoucher(conseil, **c).status_code for c, _ in refus] == [code for _, code in refus]


def test_un_lot_remonte_garde_ses_photos_retirables(scene, disque_jetable):
    """Son étage corrigé, une place n'est plus au sous-sol : sa photo doit pouvoir partir."""
    base, _, conseil, _, ids = scene
    url = _deposer(conseil)
    _retoucher(conseil, lot_id=ids["p1"], ajouter=[url])
    with Session(base) as s:
        lot = s.get(Lot, ids["p1"])
        lot.etage = 0
        s.add(lot)
        s.commit()
    assert _retoucher(conseil, lot_id=ids["p1"], retirer=[url]).json()["photos"] == []


def test_ni_adresse_etrangere_ni_document(scene, disque_jetable):
    _, _, conseil, _, _ = scene
    refusees = ["https://exemple.test/a.jpg", "/uploads/prive/a.jpg", "/uploads/fichiers/a.pdf"]
    assert _retoucher(conseil, etage=-1, ajouter=refusees).json()["photos"] == []


def test_le_plafond_n_efface_rien(scene, disque_jetable):
    base, _, conseil, _, _ = scene
    pleines = [f"/uploads/fichiers/{i}.jpg" for i in range(photos_du_plan.PHOTOS_MAX)]
    assert _retoucher(conseil, etage=-1, ajouter=pleines).status_code == 200
    r = _retoucher(conseil, etage=-1, ajouter=["/uploads/fichiers/x.jpg"])
    assert r.status_code == 400
    with Session(base) as s:
        assert json.loads(s.exec(select(PlanPhoto)).one().photos_urls) == pleines


@pytest.mark.parametrize("cible", [{}, {"etage": -1, "lot": True}])
def test_la_base_refuse_une_ligne_sans_cible_ou_a_deux(scene, cible):
    from sqlalchemy.exc import IntegrityError

    base, *_, ids = scene
    with Session(base) as s, pytest.raises(IntegrityError):
        s.add(PlanPhoto(etage=cible.get("etage"), lot_id=ids["p1"] if "lot" in cible else None))
        s.commit()
