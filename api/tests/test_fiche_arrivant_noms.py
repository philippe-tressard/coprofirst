"""Un nom de la fiche d'accueil s'écrit en entier, sur une ligne, ou le dit (#3144, #3151).

## Pourquoi

En quatre colonnes, un nom de vingt-trois caractères passait à la ligne en 14,5 px :
le document remis à l'arrivant montrait le prénom sur une ligne et le nom sur la
suivante. La taille se décide donc avant d'écrire le document, en mesurant chaque
nom dans la police embarquée (`fiche_arrivant_noms`). Ces tests tiennent la règle
arbitrée — une taille pour tous les noms du document, conseil et syndic, photo
comprise ; un nom toujours entier ; le passage à la ligne plutôt qu'un nom coupé — et
le fait que la mesure lit bien la police. De #3144 à #3151, un nom que la photo
serrait abrégeait son prénom à l'initiale, et le syndic avait sa propre taille.
"""

from __future__ import annotations

import re

import pytest

from app.utils import fiche_arrivant_noms as noms
from app.utils.fiche_arrivant import generer_fiche_arrivant
from app.utils.fiche_arrivant_css import (
    CSS,
    ECART_CARTES_PX,
    ECART_SYNDIC_PX,
    LARGEUR_CONTENU_PX,
    PHOTO_ECART_PX,
    PHOTO_PX,
    QR_PX,
    place_lineaire,
    place_nom,
)

PLACE_4 = place_nom(4, ecart=ECART_CARTES_PX)


def _membre(prenom: str, nom: str, batiment_id: int, **k) -> dict:
    return {
        "genre": "M.",
        "prenom": prenom,
        "nom": nom,
        "batiment_id": batiment_id,
        "etage": 2,
        **k,
    }


def _fiche(
    membres: list[dict], syndic: list[dict] | None = None, site_web: str | None = None
) -> str:
    return generer_fiche_arrivant(
        cs_data={"membres": membres},
        syndic_data={
            "nom_syndic": "Syndic Témoin",
            "adresse": "1 rue Témoin",
            "membres": syndic or [],
            "site_web": site_web,
        },
        site_nom="Résidence Témoin",
        site_url="https://residence.example",
        logo_png=None,
        consignes=[],
    )


def _noms_rendus(html: str) -> list[tuple[str, str]]:
    return re.findall(r'<div class="(membre-nom(?: long)?)">(?:<img[^>]*>)?([^<]*)</div>', html)


# ── La mesure lit la police ───────────────────────────────────────────────────


def test_la_mesure_lit_la_police_embarquee():
    """Sans la police, la mesure retombe sur une estimation : ce test le verrait."""
    assert noms._metriques() is not None, "police de mesure illisible : les noms sont estimés"
    #  Atkinson n'est pas à chasse fixe : un « i » est plus étroit qu'un « M ».
    assert noms.largeur("iiii", 10) < noms.largeur("MMMM", 10)


def test_la_largeur_est_proportionnelle_a_la_taille():
    assert noms.largeur("M. Jean EXEMPLE", 20) == pytest.approx(
        2 * noms.largeur("M. Jean EXEMPLE", 10)
    )


def test_la_place_d_une_carte_suit_la_feuille():
    """Quatre colonnes sur A4 moins les marges : un peu moins de 160 px par nom."""
    assert 150 < PLACE_4 < 165
    assert place_nom(1, ecart=ECART_CARTES_PX) > 3 * PLACE_4


# ── La règle : taille commune, nom entier, ligne autorisée ────────────────────


def test_des_noms_courts_gardent_le_plafond():
    assert noms.taille_commune([("M. Paul FICTIF", PLACE_4)]) == noms.PLAFOND


def test_la_taille_commune_est_celle_du_plus_long_et_il_tient():
    longs = [("M. Paul FICTIF", PLACE_4), ("Mme Christine EXEMPLE", PLACE_4)]
    taille = noms.taille_commune(longs)
    assert noms.PLANCHER <= taille < noms.PLAFOND
    assert noms.largeur("Mme Christine EXEMPLE", taille) <= PLACE_4
    assert noms.largeur("Mme Christine EXEMPLE", taille + 0.2) > PLACE_4 - 1, "taille sous-estimée"


def test_la_taille_ne_descend_jamais_sous_le_plancher():
    assert (
        noms.taille_commune([("M. Jean-Christophe DE LA FONTAINE-TÉMOIN", PLACE_4)])
        == noms.PLANCHER
    )


def test_un_nom_qui_tient_reste_entier():
    assert noms.poser("M.", "Paul", "Fictif", 14.5, PLACE_4) == ("M. Paul FICTIF", True)


def test_un_nom_qui_deborde_reste_entier_et_le_dit():
    pose = noms.poser("M.", "Jean-Christophe", "Martineau", 14.5, PLACE_4)
    assert pose == ("M. Jean-Christophe MARTINEAU", False)


def test_un_nom_trop_long_passe_a_la_ligne_plutot_que_d_etre_coupe():
    pose = noms.poser("Mme", "Anne", "Martin-Leroy Durandal Martineau", 12.5, PLACE_4)
    assert pose.tient is False
    assert pose.texte == "Mme Anne MARTIN-LEROY DURANDAL MARTINEAU", "le nom est tronqué"


# ── Ce que la fiche en fait ───────────────────────────────────────────────────


def test_la_fiche_porte_la_taille_commune_et_l_annonce_au_document():
    fiche = _fiche(
        [_membre("Paul", "Fictif", b) for b in (1, 2, 3)] + [_membre("Christine", "Exemplaire", 4)]
    )
    tailles = [float(t) for t in re.findall(r"--taille-nom: ([\d.]+)px", fiche)]
    assert tailles and all(noms.PLANCHER <= t <= noms.PLAFOND for t in tailles)


def test_un_nom_trop_long_porte_la_classe_qui_autorise_la_ligne():
    fiche = _fiche([_membre("Marie", "De La Fontaine-Témoin-Exemplaire", b) for b in (1, 2, 3, 4)])
    assert all(classe == "membre-nom long" for classe, _ in _noms_rendus(fiche))


def test_le_nom_est_echappe():
    fiche = _fiche([_membre("<b>", "<script>x</script>", 1)])
    assert "<script>x" not in fiche and "&lt;SCRIPT&gt;" in fiche


# ── Le conseil : nom, étage, vignette ─────────────────────────────────────────


def test_un_membre_s_ecrit_en_trois_lignes_nom_etage_vignette():
    fiche = _fiche([_membre("Paul", "Fictif", 1, etage=3, est_president=True)])
    corps = fiche.split('<div class="membre">', 1)[1]
    nom, etage, vignette = (
        corps.index(x) for x in ("FICTIF", "3ème étage", 'class="vignette">Président')
    )
    assert nom < etage < vignette


def test_le_rez_de_chaussee_reste_lisible():
    fiche = _fiche([_membre("Paul", "Fictif", 1, etage=0)])
    assert '<div class="membre-detail">RDC</div>' in fiche


# ── Le syndic : la fonction en bandeau, l'interlocuteur principal en vignette ──


def _contact(prenom: str, nom: str, fonction: str | None, principal: bool = False) -> dict:
    return {
        "genre": "Mme",
        "prenom": prenom,
        "nom": nom,
        "fonction": fonction,
        "est_principal": principal,
    }


def test_la_fonction_est_dans_le_bandeau_et_le_principal_en_vignette():
    fiche = _fiche(
        [],
        [
            _contact("Anne", "Essai", "Gestionnaire de copropriétés", True),
            _contact("Paul", "Fictif", "Comptable"),
        ],
    )
    assert re.findall(r'<div class="bat-label">([^<]*)</div>', fiche) == [
        "Gestionnaire de copropriétés",
        "Comptable",
    ]
    assert fiche.count("Interlocuteur principal") == 1
    assert "★" not in fiche


def test_un_contact_sans_fonction_a_quand_meme_un_bandeau():
    fiche = _fiche([], [_contact("Anne", "Essai", None, True), _contact("Paul", "Fictif", None)])
    assert re.findall(r'<div class="bat-label">([^<]*)</div>', fiche) == ["Gestionnaire", "Contact"]


def test_le_cabinet_monte_dans_le_titre_echappe():
    fiche = generer_fiche_arrivant(
        cs_data={"membres": []},
        syndic_data={
            "nom_syndic": "<i>Cabinet</i>",
            "adresse": "1 rue <b>Témoin</b>",
            "membres": [],
        },
        site_nom="Résidence Témoin",
        site_url="https://residence.example",
        logo_png=None,
        consignes=[],
    )
    titre = fiche.split("🏛 Syndic</h3>", 1)[1].split("</div>", 1)[0]
    assert "&lt;i&gt;Cabinet&lt;/i&gt;" in titre and "1 rue &lt;b&gt;Témoin&lt;/b&gt;" in titre


# ── Un nom entier, une taille pour tout le document (#3151) ───────────────────


def _photos_temoins(monkeypatch) -> None:
    """Une photo lisible pour toute adresse donnée, aucune sans adresse : ce que fait
    `pdf_theme.image_data_uri`, sans fichier sur le disque."""
    monkeypatch.setattr(
        "app.utils.fiche_arrivant._photo_data_uri",
        lambda url: "data:image/png;base64,AA==" if url else None,
    )


def _fiche_avec_photo(monkeypatch) -> tuple[str, list[dict], list[dict]]:
    """Le conseil sur quatre bâtiments, le gestionnaire du site avec sa photo, et un
    syndic aux noms courts : le cas où v3.127.0 abrégeait le prénom du gestionnaire
    et imprimait le syndic plus gros que le conseil."""
    _photos_temoins(monkeypatch)
    membres = [
        _membre("Christine", "Exemple", 1),
        _membre("Christine", "Exemple", 2, est_gestionnaire_site=True, photo_url="/p.png"),
        #  Le plus long du conseil : sans photo, il le faisait déjà passer sous le
        #  plafond, quand le syndic restait à 14,5 px.
        _membre("Christine", "Exemplaire", 3),
        _membre("Paul", "Fictif", 4),
    ]
    syndic = [_contact("Anne", "Essai", "Gestionnaire", True), _contact("Paul", "Fictif", None)]
    return _fiche(membres, syndic), membres, syndic


def test_aucun_prenom_n_est_reduit_a_son_initiale(monkeypatch):
    """Chaque nom s'imprime en entier, prénom compris, photo ou non — et sur une ligne."""
    fiche, membres, syndic = _fiche_avec_photo(monkeypatch)
    attendus = [noms.nom_complet(m["genre"], m["prenom"], m["nom"]) for m in membres + syndic]
    rendus = _noms_rendus(fiche)
    assert [texte for _, texte in rendus] == attendus, "un prénom a été abrégé"
    assert all(classe == "membre-nom" for classe, _ in rendus), "un nom passe sur deux lignes"


def test_le_conseil_et_le_syndic_ont_une_seule_taille_de_nom(monkeypatch):
    """Une taille pour tous les noms du document, et c'est celle où le plus contraint
    — le nom que la photo serre — tient encore."""
    fiche, _, _ = _fiche_avec_photo(monkeypatch)
    tailles = {float(t) for t in re.findall(r"--taille-nom: ([\d.]+)px", fiche)}
    assert len(tailles) == 1, f"plusieurs tailles de nom sur la fiche : {sorted(tailles)}"
    (taille,) = tailles
    place_photo = PLACE_4 - PHOTO_PX - PHOTO_ECART_PX
    assert noms.largeur("M. Christine EXEMPLE", taille) <= place_photo - 1, "la photo est oubliée"


# ── La photo de chacun, comme l'Annuaire (#3379) ──────────────────────────────
#
#  La fiche ne montrait que celle du gestionnaire du site : un membre du conseil ou un
#  contact du syndic qui avait la sienne, visible à l'Annuaire, n'avait que son nom.


def _photos_rendues(html: str) -> list[str]:
    """Le nom qui suit chaque photo de la fiche, dans l'ordre du document."""
    return re.findall(r'<img class="membre-photo"[^>]*>([^<]+)</div>', html)


def test_chaque_membre_et_chaque_contact_qui_a_une_photo_la_montre(monkeypatch):
    _photos_temoins(monkeypatch)
    membres = [
        _membre("Paul", "Fictif", 1, photo_url="/uploads/p.png"),
        _membre("Anne", "Essai", 2),
    ]
    syndic = [
        {**_contact("Christine", "Exemple", "Comptable"), "photo_url": "/uploads/c.png"},
        _contact("Anne", "Essai", "Assistante"),
    ]
    assert _photos_rendues(_fiche(membres, syndic)) == ["M. Paul FICTIF", "Mme Christine EXEMPLE"]


def test_la_photo_d_un_contact_du_syndic_reserve_sa_place_au_nom(monkeypatch):
    """La taille commune déduit la photo d'un contact du syndic, comme celle d'un membre
    du conseil : sinon son nom, qui tenait sans elle, déborde de sa carte."""
    _photos_temoins(monkeypatch)
    serre = {**_contact("Christine", "Exemplaire", "Comptable"), "photo_url": "/uploads/c.png"}
    syndic = [serre, _contact("Anne", "Essai", None), _contact("Paul", "Fictif", None)]
    fiche = _fiche([_membre("Paul", "Fictif", 1)], syndic, site_web="https://syndic.example")
    (taille,) = {float(t) for t in re.findall(r"--taille-nom: ([\d.]+)px", fiche)}
    place = place_nom(3, ecart=ECART_SYNDIC_PX, reserve=QR_PX + ECART_SYNDIC_PX)
    texte = noms.nom_complet("Mme", "Christine", "Exemplaire")
    #  Le cas n'a de sens que si la photo est ce qui le serre.
    assert noms.largeur(texte, noms.PLAFOND) <= place - 1
    assert noms.largeur(texte, taille) <= place - PHOTO_PX - PHOTO_ECART_PX - 1, "photo oubliée"


# ── À la largeur où le navigateur imprime (11/12/2026) ────────────────────────
#
#  Safari imprime plus étroit que la feuille A4 : les noms qui tenaient juste y
#  étaient coupés par le bord de leur carte. La taille suit la largeur réelle du
#  contenu ; ces tests évaluent l'expression CSS comme le navigateur le ferait.


def _evaluer(expression: str, contenu: float) -> float:
    """La valeur en px de `min(...)` de `taille_selon_la_page` pour un contenu donné."""
    assert expression.startswith("min(") and expression.endswith(")")
    valeurs = []
    for terme in re.split(r",\s*(?![^()]*\))", expression[4:-1]):
        m = re.fullmatch(r"calc\(([\d.]+)cqi - ([\d.]+)px\)", terme)
        if m:
            valeurs.append(float(m[1]) * contenu / 100 - float(m[2]))
        elif terme.endswith("cqi"):
            valeurs.append(float(terme[:-3]) * contenu / 100)
        else:
            assert terme.endswith("px"), terme
            valeurs.append(float(terme[:-2]))
    return min(valeurs)


_NOMS_PAGE = [
    ("M. Paul FICTIF", place_lineaire(4, ecart=ECART_CARTES_PX)),
    ("Mme Christine EXEMPLE", place_lineaire(4, ecart=ECART_CARTES_PX)),
    (
        "M. Paul TÉMOIN",
        place_lineaire(4, ecart=ECART_CARTES_PX).moins(PHOTO_PX + PHOTO_ECART_PX),
    ),
]


def test_sur_la_feuille_la_taille_de_la_page_est_celle_decidee():
    taille = noms.taille_commune([(t, p.nominale) for t, p in _NOMS_PAGE])
    css = noms.taille_selon_la_page(_NOMS_PAGE, taille)
    assert taille <= _evaluer(css, LARGEUR_CONTENU_PX) <= taille + 0.1


@pytest.mark.parametrize("rapport", [1.0, 0.94, 0.9, 0.8])
def test_plus_etroit_chaque_nom_qui_tenait_tient_encore(rapport):
    taille = noms.taille_commune([(t, p.nominale) for t, p in _NOMS_PAGE])
    contenu = LARGEUR_CONTENU_PX * rapport
    page = _evaluer(noms.taille_selon_la_page(_NOMS_PAGE, taille), contenu)
    assert all(noms.largeur(t, taille) < p.nominale - 1 for t, p in _NOMS_PAGE), (
        "un nom du témoin ne tient plus sur la feuille : le test ne mesure plus rien"
    )
    for texte, place in _NOMS_PAGE:
        assert noms.largeur(texte, page) <= place.a(contenu), f"{texte} coupé à {rapport:.0%}"


def test_un_nom_trop_long_ne_donne_que_le_plancher_a_l_echelle():
    long = [("Mme Anne DE LA FONTAINE-TÉMOIN-EXEMPLAIRE", place_lineaire(4, ecart=6))]
    css = noms.taille_selon_la_page(long, noms.PLANCHER)
    assert _evaluer(css, LARGEUR_CONTENU_PX) == pytest.approx(noms.PLANCHER, abs=0.01)


def test_la_fiche_porte_la_taille_de_la_page_et_la_feuille_la_lit():
    fiche = _fiche([_membre("Paul", "Fictif", b) for b in (1, 2, 3, 4)])
    feuille = re.search(
        r'<style media="([^"]*)">\.membre-nom \{ font-size: (min\([^;]*\)); \}', fiche
    )
    assert feuille, "la taille des noms à la largeur de la page n'est plus dans la fiche"
    assert feuille[1] == noms.MEDIA_NAVIGATEURS
    #  WeasyPrint écarte la feuille : son `media` n'est pas un simple type de média.
    assert feuille[1] not in ("all", "print", "screen")
    assert re.search(r"\.content \{[^}]*container-type: inline-size", CSS)
