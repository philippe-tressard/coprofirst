"""Le rappel d'un retour, la purge des anciens détenteurs, les étiquettes (#4362)."""

from __future__ import annotations

import re
from datetime import date, timedelta
from io import BytesIO

import pytest
from pypdf import PdfReader
from sqlmodel import Session, select

from app.models.core import Notification, RoleUtilisateur
from app.models.materiel import REPERE_MAX, DetentionObjet, ObjetCommun
from app.utils import horloge
from app.utils.materiel import conservation, etiquettes, rappels
from tests.aides_base import compte
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_pdf import besoin_weasyprint

#  Les anciennetés se comptent en jours civils (#2257).
pytestmark = pytest.mark.usefixtures("heure_hostile")

AUJOURD_HUI = date(2026, 12, 30)
HIER = AUJOURD_HUI - timedelta(days=1)


def _objet(s: Session, repere: str = "C-01", **champs) -> ObjetCommun:
    objet = ObjetCommun(
        **{
            "nature": "cle",
            "repere": repere,
            "libelle": "Chaufferie",
            "rangement": "Tiroir de la loge",
            **champs,
        }
    )
    s.add(objet)
    s.commit()
    return objet


def _detention(s: Session, objet: ObjetCommun, **champs) -> DetentionObjet:
    detention = DetentionObjet(objet_id=objet.id, **champs)
    s.add(detention)
    s.commit()
    return detention


def _cloches(s: Session) -> list[Notification]:
    return list(s.exec(select(Notification).order_by(Notification.destinataire_id)).all())


@pytest.fixture(name="s")
def session_fixture(moteur):
    with Session(moteur) as s:
        yield s


def _compte(s: Session, role: RoleUtilisateur, **champs) -> int:
    return compte(s, prefixe=role.value, roles_json=role.value, **champs).id


# ── Le rappel ────────────────────────────────────────────────────────────────


def test_un_seul_rappel_par_date(s):
    membre = _compte(s, RoleUtilisateur.conseil_syndical)
    detention = _detention(s, _objet(s), detenteur_id=membre, retour_prevu=HIER)
    assert rappels.rappeler_les_retours(s, AUJOURD_HUI) == 1
    assert rappels.rappeler_les_retours(s, AUJOURD_HUI + timedelta(days=1)) == 0
    (cloche,) = _cloches(s)
    assert cloche.destinataire_id == membre and cloche.lien.startswith("/espace-cs/materiel#")
    detention.rappele_le = None
    s.add(detention)
    s.commit()
    assert rappels.rappeler_les_retours(s, AUJOURD_HUI) == 1, "une date corrigée relance"


@pytest.mark.parametrize(
    "champs",
    [
        {"retour_prevu": AUJOURD_HUI},
        {"retour_prevu": None},
        {"retour_prevu": HIER, "rendu_le": horloge.maintenant()},
    ],
    ids=["attendu aujourd'hui", "garde permanente", "déjà rendu"],
)
def test_rien_a_rappeler(s, champs):
    membre = _compte(s, RoleUtilisateur.conseil_syndical)
    _detention(s, _objet(s), detenteur_id=membre, **champs)
    assert rappels.rappeler_les_retours(s, AUJOURD_HUI) == 0
    assert _cloches(s) == []


def test_un_resident_n_apprend_que_le_repere(s):
    """🔴 Ni ce que la clé ouvre, ni où elle se range, ni un lien vers un écran fermé."""
    resident = _compte(s, RoleUtilisateur.résident)
    _detention(s, _objet(s), detenteur_id=resident, retour_prevu=HIER)
    rappels.rappeler_les_retours(s, AUJOURD_HUI)
    (cloche,) = _cloches(s)
    assert cloche.lien is None and "C-01" in cloche.titre
    assert "Chaufferie" not in cloche.titre + cloche.corps
    assert "loge" not in cloche.titre + cloche.corps


def test_sans_compte_c_est_qui_l_a_confie_qui_l_apprend(s):
    confiant = _compte(s, RoleUtilisateur.conseil_syndical)
    _compte(s, RoleUtilisateur.conseil_syndical)
    _detention(s, _objet(s), nom="Camille Exemple", saisi_par_id=confiant, retour_prevu=HIER)
    rappels.rappeler_les_retours(s, AUJOURD_HUI)
    (cloche,) = _cloches(s)
    assert cloche.destinataire_id == confiant
    assert "Camille" not in cloche.titre + cloche.corps


def test_si_ce_membre_est_parti_tout_le_conseil_l_apprend(s):
    membres = {_compte(s, RoleUtilisateur.conseil_syndical) for _ in range(2)}
    parti = _compte(s, RoleUtilisateur.conseil_syndical, actif=False)
    _detention(s, _objet(s), nom="Camille Exemple", saisi_par_id=parti, retour_prevu=HIER)
    rappels.rappeler_les_retours(s, AUJOURD_HUI)
    assert {c.destinataire_id for c in _cloches(s)} == membres


# ── La purge ─────────────────────────────────────────────────────────────────


def test_la_derniere_reste_plus_longtemps_que_les_autres(s):
    cle, autre = _objet(s), _objet(s, "C-02")
    ancienne = _detention(s, cle, nom="Camille Exemple", rendu_le=il_y_a_jours(500)).id
    derniere = _detention(s, cle, nom="Camille Exemple", rendu_le=il_y_a_jours(400)).id
    dehors = _detention(s, cle, nom="Camille Exemple", pris_le=il_y_a_jours(4000)).id
    echue = _detention(s, autre, nom="Camille Exemple", rendu_le=il_y_a_jours(3 * 365 + 2)).id
    assert conservation.purger(s, horloge.maintenant()) == 2
    s.commit()
    restent = set(s.exec(select(DetentionObjet.id)).all())
    assert restent == {derniere, dehors}
    assert not restent & {ancienne, echue}


def test_une_detention_recente_reste(s):
    objet = _objet(s)
    for jours in (300, 200, 100):
        _detention(s, objet, nom="Camille Exemple", rendu_le=il_y_a_jours(jours))
    assert conservation.purger(s, horloge.maintenant()) == 0


# ── Les étiquettes ───────────────────────────────────────────────────────────


def _planche(monkeypatch, *objets: ObjetCommun) -> tuple[str, list[str]]:
    vises: list[str] = []
    monkeypatch.setattr(etiquettes, "adresse_du_site", lambda: "https://residence.exemple.test")
    monkeypatch.setattr(etiquettes, "qr_data_uri", lambda url: vises.append(url) or "data:,qr")
    return etiquettes.planche_html(objets), vises


def test_l_etiquette_d_une_cle_perdue_ne_dit_rien(s, monkeypatch):
    """🔴 Attachée à la clé : le repère seul. Le QR code, qui porte l'adresse du site, va au
    rangement."""
    cle = _objet(s)
    html, vises = _planche(monkeypatch, cle)
    corps = html.split("<body", 1)[1]
    blocs = corps.split('<div class="etiquette')[1:]
    assert len(blocs) == 2
    trousseau, rangement = blocs
    assert "C-01" in trousseau and "<img" not in trousseau
    assert "C-01" in rangement and "<img" in rangement
    assert "Chaufferie" not in html and "Tiroir" not in html
    assert "residence.exemple.test" not in html, "l'adresse n'est que dans le QR code"
    assert vises == [f"https://residence.exemple.test/espace-cs/materiel#objet-{cle.id}"]


@pytest.mark.parametrize("nature", ["materiel", "consommable"])
def test_hors_les_cles_une_seule_etiquette_et_son_nom_est_echappe(s, monkeypatch, nature):
    objet = _objet(s, "M-01", nature=nature, libelle="Tondeuse <b>")
    html, vises = _planche(monkeypatch, objet)
    assert html.count('<div class="etiquette') == len(vises) == 1
    assert "Tondeuse &lt;b&gt;" in html


def test_sans_adresse_publique_pas_de_planche(moteur, monkeypatch):
    from app.routers import materiel as routeur

    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    monkeypatch.setattr(routeur, "adresse_du_site", lambda: "https://localhost")
    assert http.get("/materiel/etiquettes.pdf").status_code == 409


def test_la_planche_se_rend(moteur, s, monkeypatch):
    from app.routers import materiel as routeur

    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    monkeypatch.setattr(routeur, "adresse_du_site", lambda: "https://residence.example.com")
    monkeypatch.setattr(routeur, "planche_pdf", lambda objets, langue: b"%PDF" + bytes(len(objets)))
    assert http.get("/materiel/etiquettes.pdf").status_code == 404, "rien à imprimer"
    _objet(s)
    _objet(s, "M-01", nature="materiel")
    r = http.get("/materiel/etiquettes.pdf?nature=cle")
    assert r.headers["content-type"] == "application/pdf" and len(r.content) == 5


def test_un_nom_trop_long_est_coupe_et_ne_passe_pas_sous_le_qr_code(s, monkeypatch):
    long = _objet(s, nature="materiel", libelle="Nettoyeur haute pression " * 4, repere="M-02")
    html, _ = _planche(monkeypatch, long)
    dessous = html.split('<span class="dessous"')[1].split(">", 1)[1].split("</span>")[0]
    assert len(dessous) <= etiquettes.NOM_MAX + 1 and dessous.endswith("…")
    assert 'class="etiquette avec-qr"' in html


@besoin_weasyprint
def test_la_planche_se_rend_par_le_vrai_moteur(s, monkeypatch):
    """Dix étiquettes par nature tiennent en deux pages, et le PDF dit chaque repère."""
    monkeypatch.setattr(etiquettes, "adresse_du_site", lambda: "https://residence.exemple.test")
    objets = [_objet(s, repere=f"C-{n:02d}") for n in range(1, 11)]
    objets += [_objet(s, nature="materiel", repere=f"M-{n:02d}") for n in range(1, 11)]
    pages = PdfReader(BytesIO(etiquettes.planche_pdf(objets))).pages
    lu = "".join(page.extract_text() for page in pages)
    assert len(pages) == 2
    assert [lu.count(o.repere) for o in objets] == [2] * 10 + [1] * 10


def test_un_repere_de_la_serie_garde_sa_taille():
    assert [etiquettes._taille_du_repere("C-01", qr) for qr in (False, True)] == [30, 20]
    assert etiquettes._taille_du_repere("ABC001234", True) < 20


@pytest.mark.parametrize(
    ("repere", "lignes"),
    [("C-01", 5), ("ABC001234", 6), ("0" * REPERE_MAX, 4), ("W" * REPERE_MAX, 3)],
)
def test_un_long_repere_laisse_moins_de_lignes_au_nom(repere, lignes):
    """Ce que le rendu ci-dessous éprouve avec le vrai moteur, joué aussi sans lui (#4426)."""
    assert etiquettes._lignes_du_nom(repere) == lignes


def _defauts(objet: ObjetCommun, borne: bool = True) -> list[str]:
    """Rend les étiquettes d'un objet dans la police de l'image, et dit où un texte sort de sa
    place. `borne=False` : sans la limite de lignes du nom, pour la contre-épreuve."""
    from weasyprint import HTML
    from weasyprint.formatting_structure.boxes import InlineBlockBox, TextBox

    html = etiquettes.planche_html([objet])
    assert etiquettes.FONT_SANS in html
    html = html.replace(etiquettes.FONT_SANS, "'DejaVu Sans'")
    if not borne:
        html = re.sub(r"line-clamp:\d+", "", html)
    (page,) = HTML(string=html).render().pages
    cadres = [b for b in page._page_box.descendants() if isinstance(b, InlineBlockBox)]
    attendues = 2 if objet.nature == "cle" else 1
    defauts = [] if len(cadres) == attendues else [f"{len(cadres)} étiquette(s)"]
    for cadre in cadres:
        avec_qr = "avec-qr" in cadre.element.get("class")
        #  À droite du QR code : la marge de 3 mm, puis ses 26 mm.
        gauche = cadre.position_x + (29 * 96 / 25.4 if avec_qr else 0)
        droite = cadre.position_x + cadre.border_width()
        bas = cadre.position_y + cadre.border_height()
        textes = [b for b in cadre.descendants() if isinstance(b, TextBox)]
        lu = "".join(b.text for b in textes if b.element.get("class") == "repere")
        if lu != objet.repere:
            defauts.append("repère incomplet")
        for b in textes:
            quoi = b.element.get("class")
            if b.position_x < gauche:
                defauts.append(f"{quoi} sur le QR code")
            if b.position_x + b.width > droite:
                defauts.append(f"{quoi} coupé à droite")
            if b.position_y + b.height > bas:
                defauts.append(f"{quoi} sous le cadre")
    return defauts


#: Un nom de matériel de soixante caractères, en mots courants.
LIBELLE_LONG = "Nettoyeur haute pression à eau froide, parking du sous-sol 2"


@pytest.fixture
def site_fictif(monkeypatch):
    monkeypatch.setattr(etiquettes, "adresse_du_site", lambda: "https://residence.exemple.test")


@besoin_weasyprint
@pytest.mark.parametrize("repere", ["C-01", "ABC001234", "0" * REPERE_MAX, "W" * REPERE_MAX])
def test_un_repere_tient_dans_son_cadre_a_cote_du_qr_code(site_fictif, repere):
    """Un repère de neuf caractères était coupé au bord, ou tombait sous le QR code (#4421)."""
    cle = ObjetCommun(id=1, nature="cle", repere=repere, libelle="Chaufferie", rangement="Loge")
    assert _defauts(cle) == []


@besoin_weasyprint
@pytest.mark.parametrize("repere", ["M-01", "0" * REPERE_MAX, "W" * REPERE_MAX])
@pytest.mark.parametrize(
    "nom",
    [
        LIBELLE_LONG,
        "Électropompe-submersible-anticorrosion",
        "W" * etiquettes.NOM_MAX,
    ],
    ids=["mots", "mot long", "lettres larges"],
)
def test_le_nom_d_un_materiel_tient_sous_son_repere(site_fictif, repere, nom):
    """Sous un repère de plusieurs lignes, la fin du nom sortait du cadre (#4426)."""
    assert len(nom) <= etiquettes.NOM_MAX
    assert _defauts(ObjetCommun(id=1, nature="materiel", repere=repere, libelle=nom)) == []


@besoin_weasyprint
def test_sans_sa_limite_le_nom_sortirait_du_cadre(site_fictif):
    """La contre-épreuve du test précédent : c'est la limite de lignes qui le retient, et la
    police plus étroite d'un poste sans DejaVu ne l'aurait pas montré."""
    objet = ObjetCommun(id=1, nature="materiel", repere="W" * REPERE_MAX, libelle=LIBELLE_LONG)
    assert set(_defauts(objet, borne=False)) == {"dessous sous le cadre"}
