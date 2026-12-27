"""Le PDF de « Ma fiche » montre où sont mes lots, voisins muets (#4026).

La scène est celle du plan (`aides_plan_niveaux`), inventée : deux bâtiments, leurs étages, un
sous-sol commun. On juge le document composé — ce qu'il montre, ce qu'il tait, ce qu'il échappe ;
que WeasyPrint sache le rendre se juge en CI, par le dernier test.
"""

from __future__ import annotations

import logging
import re
from io import BytesIO
from xml.etree import ElementTree

import pytest
from pypdf import PdfReader
from sqlmodel import Session

from app.models.core import RoleUtilisateur, TypeLien, UserLot, Utilisateur
from app.routers.admin.fiches_assemblage import fiche_de_soi
from app.routers.admin.fiches_pdf import html_fiche_personne
from app.utils.plan.mes_niveaux import niveaux_de_mes_lots
from tests.aides_hasard import marque_unique
from tests.aides_http import client_http
from tests.aides_pdf import besoin_weasyprint
from tests.aides_photos import photo_localisee
from tests.aides_plan_niveaux import (  # noqa: F401 — les fixtures `scene` et `desservie`
    creer_niveau,
    enregistrer_niveau,
    fixture_scene_desservie,
    fixture_scene_du_plan,
    rect,
    zone_saisie,
)

OR = "#C9983A"


def _etage(admin, ids, *voisins) -> None:
    """`l1` à gauche, `l2` à droite, le couloir et l'escalier au milieu ; un nom hostile."""
    n = creer_niveau(admin, batiment_id=ids["bat1"], etage=1)
    enregistrer_niveau(
        admin,
        n,
        [
            zone_saisie("lot", -10, -5, -1, 5, ids["l1"], *voisins, portes=[[-1, 0]]),
            zone_saisie("lot", 1, -5, 10, 5, ids["l2"], portes=[[1, 0]]),
            zone_saisie("couloir", -1, -5, 1, 1),
            zone_saisie("escalier", -1, 1, 1, 5),
        ],
        orientations={"bas": "Rue <b>des Lilas</b>", "gauche": "Jardin"},
    )


def _sous_sol(admin, ids) -> None:
    n = creer_niveau(admin, batiment_id=None, etage=-1)
    enregistrer_niveau(
        admin,
        n,
        [
            zone_saisie("lot", 10, 0, 13, 5, ids["p1"]),
            zone_saisie("lot", -20, 0, -17, 5, ids["p2"]),
            zone_saisie("couloir", -20, 5, 20, 8),
        ],
        contours=[rect(-20, 0, 20, 8)],
    )


def _moi(base, *lots, role=RoleUtilisateur.résident):
    #  L'adresse porte TOUJOURS les chiffres des lots voisins : une recherche qui les prendrait
    #  pour un numéro de lot échoue à chaque passage, et non un jour au hasard (#4206).
    adresse = f"resident-1902903-{marque_unique()}@exemple.test"
    http, ident = client_http(base, role, email=adresse)
    with Session(base) as s:
        for lot_id in lots:
            s.add(
                UserLot(user_id=ident, lot_id=lot_id, type_lien=TypeLien.propriétaire, actif=True)
            )
        s.commit()
    return http, ident


def _html(base, ident, langue="fr") -> str:
    with Session(base) as s:
        return html_fiche_personne(
            fiche_de_soi(s, s.get(Utilisateur, ident), langue),
            site_nom="Résidence d'essai",
            logo_png=None,
            langue=langue,
            niveaux=niveaux_de_mes_lots(s, ident, langue),
        )


def _nomme(html: str, numero: str) -> bool:
    """Ce numéro s'y lit, où que ce soit — mais entier : pas au milieu d'un nombre plus long."""
    return re.search(rf"(?<!\d){numero}(?!\d)", html) is not None


def _plans(html: str) -> list[str]:
    return re.findall(r'<div class="plan">.*?</div>', html, re.S)


def _dessin(plan: str) -> ElementTree.Element:
    """Le tracé, relu en XML : une balise ouverte par une donnée le rendrait illisible."""
    return ElementTree.fromstring(re.search(r"<svg.*?</svg>", plan, re.S)[0])


def _textes(plan: str) -> list[str]:
    return [t.text for t in _dessin(plan).iter("{http://www.w3.org/2000/svg}text")]


def test_mon_etage_se_montre_et_les_voisins_se_taisent(scene):
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    _, moi = _moi(base, ids["l1"])
    html = _html(base, moi)
    (plan,) = _plans(html)
    assert "<h3>Logement 1 (lot\u00a0901)</h3>" in plan
    assert plan.count(f'fill="{OR}"') == 1
    assert sorted(_textes(plan)) == sorted(
        ["1", "Couloir", "ESC", "Rue <b>des Lilas</b>", "Jardin"]
    )
    assert "Mon lot" in plan and "Autres lots" in plan
    #  Le voisin n'a que sa forme, dans tout le document ; rien ne s'y écrit sans être échappé.
    #  Le mien s'y trouve : la recherche voit donc les numéros que ce document porte.
    assert _nomme(html, "901") and not _nomme(html, "902")
    assert "<b>des Lilas" not in html
    assert "ne vaut ni mesurage, ni titre" in html


def test_un_lot_pas_dessine_est_nomme(scene):
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    _, moi = _moi(base, ids["l1"], ids["l3"])
    html = _html(base, moi)
    assert len(_plans(html)) == 1
    assert "Pas encore dessiné sur le plan : " in html
    #  Sans aucun plan, la mention qui les accompagne n'a rien à dire.
    _, sans = _moi(base, ids["l3"])
    vide = _html(base, sans)
    assert (
        "Pas encore dessiné" in vide
        and "ni mesurage" not in vide
        and "<svg" not in vide.split("<h1>")[1]
    )


def test_une_piece_partagee_le_dit(scene):
    base, admin, _, _, ids = scene
    _etage(admin, ids, ids["l3"])
    _, moi = _moi(base, ids["l1"])
    html = _html(base, moi)
    assert "la pièce dessinée réunit plusieurs lots" in html
    assert _nomme(html, "901") and not _nomme(html, "903")


def test_un_sous_sol_se_montre_par_batiment(desservie):
    """La place d'un voisin, hors de ma portion, n'est pas tracée."""
    base, admin, _, _, ids = desservie
    _sous_sol(admin, ids)
    _, moi = _moi(base, ids["p1"])
    (plan,) = _plans(_html(base, moi))
    assert _textes(plan).count("951") == 1 and "952" not in plan
    _, deux = _moi(base, ids["p1"], ids["p2"])
    plans = _plans(_html(base, deux))
    assert [_textes(p).count("951") for p in plans] in ([1, 0], [0, 1])
    assert len({re.search(r'class="lieu">([^<]+)', p)[1] for p in plans}) == 2


def test_le_plan_se_dit_en_anglais(scene):
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    _, moi = _moi(base, ids["l1"], ids["l3"])
    html = _html(base, moi, "en")
    for attendu in ("Not drawn on the plan yet: ", "Indicative plan", "My unit"):
        assert attendu in html, attendu
    for francais in ("Mon lot", "Pas encore", "Plan indicatif"):
        assert francais not in html


@besoin_weasyprint
def test_le_pdf_rendu_porte_le_plan(scene, caplog):
    """Le fait, pas le HTML : le moteur du PDF trace les noms du plan, sans rien en refuser."""
    base, admin, _, _, ids = scene
    _etage(admin, ids)
    http, _ = _moi(base, ids["l1"])
    with caplog.at_level(logging.WARNING, logger="weasyprint"):
        r = http.get("/ma-fiche/pdf")
    assert r.status_code == 200, r.text
    lu = "".join(p.extract_text() for p in PdfReader(BytesIO(r.content)).pages)
    serre = re.sub(r"\s", "", lu)
    for nom in ("Couloir", "ESC", "Jardin", "Rue<b>desLilas</b>", "Monlot"):
        assert nom in serre, f"{nom} n'est pas dans le PDF rendu : {lu}"
    refus = [m.getMessage() for m in caplog.records if "svg" in m.getMessage().lower()]
    assert not refus, refus


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.conseil_syndical])
def test_les_photos_des_sous_sols_restent_au_conseil(desservie, disque_jetable, role):
    """🔴 Une plaque peut s'y lire (#3856) : ni la photo de ma place ni celle du sous-sol n'entrent
    dans ma fiche, mon plan ou mon PDF — un membre du conseil y lit la même version."""
    base, admin, conseil, _, ids = desservie
    _sous_sol(admin, ids)
    urls = []
    for cible in ({"etage": -1}, {"lot_id": ids["p1"]}):
        envoi = {"file": ("parking.jpg", photo_localisee(), "image/jpeg")}
        urls.append(conseil.post("/uploads/fichier", files=envoi).json()["url"])
        r = conseil.post("/plan/photos", json={**cible, "ajouter": urls[-1:]})
        assert r.json() == {"photos": urls[-1:]}, "le témoin : la photo est bien posée"
    http, moi = _moi(base, ids["p1"], role=role)
    lu = [http.get("/ma-fiche").text, http.get("/plan/mes-niveaux").text, _html(base, moi)]
    assert "951" in lu[1] and len(_plans(lu[2])) == 1, "le témoin : ma place est là"
    for texte in lu:
        assert not [u for u in urls if u.rsplit("/", 1)[1] in texte]
        assert "/uploads/" not in texte and "data:image" not in texte
    #  Un champ neuf qui en porterait se verrait ici ; `photo_url` est le portrait du compte.
    assert {m for t in lu for m in re.findall(r"\w*photo\w*", t.lower())} <= {"photo_url"}
