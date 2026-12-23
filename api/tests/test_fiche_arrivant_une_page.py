"""La fiche servie en PDF tient sur UNE feuille A4, et rien n'y chevauche rien (11/12/2026).

## Pourquoi

Imprimée depuis le navigateur, la fiche passait sur deux feuilles dans Safari, même
après v3.148.3 : il imprime à environ 90 px par pouce au lieu de 96, et ses en-têtes et
pieds de page retirent près de 3 cm à la feuille. Il n'annonce au CSS ni la largeur ni
la hauteur de la feuille : une réglette `@media print and (max-width: …)` imprimée dans
Safari est restée muette, case cochée ou non. Le site ouvre donc la fiche en PDF
(`GET /admin/fiche-arrivant?format=pdf`), rendu par le serveur sur une feuille A4.

Le premier rendu PDF comptait bien UNE page, et il était faux : le serveur donnait à la
section des consignes moins de hauteur que ses rubriques (404 px pour 457), si bien que
la dernière passait sous la note et le pied. Compter les pages ne le voyait pas. Ce test
exige aussi que chaque bloc tienne dans son parent et finisse avant le suivant —
`fiche_arrivant_css.CSS_PDF` dit le correctif.

## Le témoin

Les consignes du pire cas réaliste : trois rubriques, dont une de collectes par rue, un
conseil de sept membres sur quatre bâtiments aux noms longs, trois contacts de syndic.
En français, et en anglais (gabarit du produit, la langue qui allonge le texte).
Sans photo, puis avec celle de **chacun**, conseil et syndic (#3379) : une photo est plus
haute que la ligne de son nom et lui prend de la largeur, et la fiche n'en montrait
qu'une, celle du gestionnaire du site.

⚠️ Ce qu'il ne voit pas : la fiche HTML imprimée depuis un navigateur — elle reste
servie par défaut, au contrat des apps, sans promesse d'une feuille.
"""

from __future__ import annotations

import pytest

from app.models.core import RoleUtilisateur
from app.seed.consignes_arrivant import ACCUEIL_GABARIT_EN, GABARIT_EN
from app.utils.consignes_arrivant import Consigne, Consignes, consignes_en_html
from app.utils.fiche_arrivant import generer_fiche_arrivant
from tests.aides_http import client_http
from tests.aides_pdf import PIXEL_PNG, besoin_weasyprint
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

#: Une demi-unité d'arrondi : deux blocs qui se touchent ne se chevauchent pas.
TOLERANCE_PX = 0.5

_CONSEIL = [
    {"genre": "Mr", "prenom": "Marc", "nom": "DUPONT", "batiment_id": 1, "etage": 2},
    {"genre": "Mr", "prenom": "Alain", "nom": "MOREL", "batiment_id": 1, "etage": 2},
    {"genre": "Mr", "prenom": "Jean-Christophe", "nom": "MARTINEAU", "batiment_id": 2, "etage": 2},
    {"genre": "Mr", "prenom": "Marco", "nom": "ROSSI", "batiment_id": 2, "etage": 1},
    {"genre": "Mr", "prenom": "Bruno", "nom": "LAMBERT", "batiment_id": 3, "etage": None},
    {"genre": "Mme", "prenom": "Christine", "nom": "MORIN-LEGRAND", "batiment_id": 4, "etage": 3},
    {
        "genre": "Mr",
        "prenom": "Paul",
        "nom": "MERCIER",
        "batiment_id": 4,
        "etage": 2,
        "est_gestionnaire_site": True,
    },
]
_SYNDIC = {
    "nom_syndic": "Syndic Témoin",
    "adresse": "66 route Témoin, Parc des Témoins - Bâtiment 4, 78230 LE TÉMOIN",
    "site_web": "https://syndic.example/extranet",
    "membres": [
        {
            "genre": "M.",
            "prenom": "Pierre",
            "nom": "DURAND",
            "fonction": "Gestionnaire de Copropriétés",
            "est_principal": True,
            "email": "gestion@syndic.example",
            "telephone": "01 34 51 99 97, 01 34 51 00 01",
        },
        {
            "genre": "Mme",
            "prenom": "Hélène",
            "nom": "RENARD",
            "fonction": "Assistante de gestion",
            "email": "assistance@syndic.example",
            "telephone": "01 34 51 05 40, 01 34 51 00 01",
        },
        {
            "genre": "Mme",
            "prenom": "Sophie",
            "nom": "PERRIN",
            "fonction": "Comptable de copropriété",
            "email": "comptabilite@syndic.example",
            "telephone": "01 34 51 93 94",
        },
    ],
}
#: Les consignes françaises du pire cas réaliste : la rubrique des collectes, par rue.
_CONSIGNES_FR = Consignes(
    consignes=[
        Consigne(
            titre="📦 1. Emménagement / déménagement",
            contenu=(
                "Prévenez le conseil syndical du bâtiment concerné, **1 semaine à l'avance**, "
                "pour toute arrivée ou départ afin de permettre à ce dernier d'effectuer un état "
                "des lieux des parties communes avant et après.\n"
                "Pensez à demander l'autorisation à la mairie pour le stationnement des camions "
                "devant la copropriété.\n"
                "Protégez au mieux les parties communes lors des déménagements (ascenseur, "
                "escaliers, halls) et évacuez les cartons et encombrants rapidement, sans les "
                "laisser dans les couloirs ou les locaux à poubelles.\n"
                "Demander au syndic {syndic} de changer les noms sur la boîte aux lettres et "
                "l'interphone."
            ),
        ),
        Consigne(
            titre="🗑 2. Sortie des poubelles et tri",
            contenu=(
                "Déchets encombrants : **ne pas les laisser dans les parties communes**. "
                "Apportez-les à la déchèterie ou en collecte sur le trottoir :\n"
                "**Boulevard Témoin** : Collecte des encombrants à partir de 6h, le 3ème samedi "
                "de chaque mois. Sortir la veille après 19h.\n"
                "**Rue Témoin-Longue** : Collecte des encombrants à partir de 6h, le 4ème samedi "
                "de chaque mois. Sortir la veille après 19h."
            ),
        ),
        Consigne(
            titre="🏢 3. Parties communes",
            contenu=(
                "Gardez les couloirs, escaliers et halls propres. Ne laissez rien traîner : "
                "poubelles, poussettes, vélos, cartons, etc.\n"
                "Respectez la tranquillité des lieux : évitez de faire du bruit, surtout entre "
                "22h et 7h.\n"
                "Ne donnez pas de code ou de clé aux personnes non autorisées."
            ),
        ),
    ]
)
_CONSIGNES_EN = Consignes(consignes=[Consigne(**c) for c in GABARIT_EN])


def _fiche(langue: str, *, pour_pdf: bool = True) -> str:
    consignes = _CONSIGNES_EN if langue == "en" else _CONSIGNES_FR
    return generer_fiche_arrivant(
        cs_data={"ag_annee": 2026, "ag_date": "2026-06-22", "membres": _CONSEIL},
        syndic_data=_SYNDIC,
        site_nom="Résidence Témoin",
        site_url="https://residence.example",
        logo_png=None,
        whatsapp_url="https://chat.whatsapp.example/temoin",
        consignes=consignes_en_html(consignes, _SYNDIC["nom_syndic"], langue),
        accueil=ACCUEIL_GABARIT_EN if langue == "en" else None,
        langue=langue,
        langue_consignes=langue,
        pour_pdf=pour_pdf,
    )


# ── La règle, pure ────────────────────────────────────────────────────────────


def defauts_de_pose(parent: tuple[str, float, float], enfants: list[tuple[str, float, float]]):
    """Ce qui est mal posé dans `parent` : un enfant qui en sort par le bas, ou qui
    commence avant la fin du précédent. PURE — `(nom, haut, bas)`, dans l'ordre du
    document."""
    nom, _, bas = parent
    defauts = [f"« {e[0]} » sort de « {nom} »" for e in enfants if e[2] > bas + TOLERANCE_PX]
    defauts += [
        f"« {b[0]} » chevauche « {a[0]} »"
        for a, b in zip(enfants, enfants[1:])
        if b[1] < a[2] - TOLERANCE_PX
    ]
    return defauts


def test_la_regle_voit_le_chevauchement_mesure_le_11_12_2026():
    """Témoin : les positions du premier rendu PDF, où la dernière rubrique passait sous
    la note et le pied, sont refusées ; les mêmes blocs à la suite sont admis."""
    section = ("section", 621, 1025)
    rubriques = [("regle", 686, 836), ("regle", 836, 985), ("regle", 985, 1078)]
    assert defauts_de_pose(section, rubriques) == ["« regle » sort de « section »"]
    page = ("page", 19, 1096)
    assert defauts_de_pose(page, [("note", 1029, 1045), ("regle", 985, 1078)])
    assert not defauts_de_pose(page, [("regle", 985, 1026), ("note", 1026, 1042)])


@pytest.fixture(name="photos", params=[False, True], ids=["sans photo", "photo de chacun"])
def photos_fixture(request, monkeypatch) -> bool:
    """Le témoin tel quel, puis chaque membre et chaque contact avec sa photo (#3379)."""
    if request.param:
        monkeypatch.setattr("app.utils.fiche_arrivant._photo_data_uri", lambda _url: PIXEL_PNG)
    return request.param


@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_temoin_porte_tout_ce_que_la_fiche_imprime(langue, photos):
    fiche = _fiche(langue)
    attendues = len(_CONSEIL) + len(_SYNDIC["membres"]) if photos else 0
    assert fiche.count('<img class="membre-photo"') == attendues
    for attendu in ("MORIN-LEGRAND", "PERRIN", "consigne-footer-note", 'class="footer"'):
        assert attendu in fiche
    assert fiche.count('class="regle"') == 3
    assert "display: block" in fiche, "la mise en page du PDF manque à la fiche rendue en PDF"


# ── Le rendu réel (WeasyPrint, en CI) ─────────────────────────────────────────

#: Les conteneurs dont les enfants s'empilent : la feuille, le contenu, chaque section.
CONTENEURS = ("page", "content")


def _nom(boite) -> str:
    classe = boite.element.get("class") or ""
    return f"{boite.element.tag}.{classe}" if classe else boite.element.tag


def _bornes(boite) -> tuple[str, float, float]:
    haut = boite.position_y
    return (_nom(boite), haut, haut + boite.margin_height())


def _empiles(boite) -> list:
    """Les enfants de `boite` qui s'empilent dans le flux : ni positionnés, ni anonymes."""
    return [
        e
        for e in getattr(boite, "children", None) or []
        if getattr(e, "element_tag", None)
        and e.element is not None
        and e.style["position"] not in ("absolute", "fixed")
    ]


def _poses(page_box) -> list[str]:
    defauts = []

    def parcourir(boite):
        element = getattr(boite, "element", None)
        tag = getattr(boite, "element_tag", None)
        if (
            element is not None
            and tag
            and ((element.get("class") or "") in CONTENEURS or element.tag == "section")
        ):
            enfants = _empiles(boite)
            defauts.extend(defauts_de_pose(_bornes(boite), [_bornes(e) for e in enfants]))
        for enfant in getattr(boite, "children", None) or []:
            parcourir(enfant)

    parcourir(page_box)
    return defauts


@besoin_weasyprint
@pytest.mark.parametrize("langue", ["fr", "en"])
def test_le_pdf_tient_sur_une_feuille_sans_rien_chevaucher(langue, photos):
    from weasyprint import HTML

    pages = HTML(string=_fiche(langue)).render().pages
    assert len(pages) == 1, f"la fiche {langue} sort sur {len(pages)} feuilles A4"
    defauts = _poses(pages[0]._page_box)
    assert not defauts, f"fiche {langue} : {defauts}"


# ── La route ──────────────────────────────────────────────────────────────────


def test_le_html_reste_servi_par_defaut(moteur):
    """Le contrat des apps : sans `format`, la fiche reste du HTML."""
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    reponse = http.get("/admin/fiche-arrivant")
    assert reponse.headers["content-type"].startswith("text/html")
    assert http.get("/admin/fiche-arrivant?format=docx").status_code == 422


@pytest.mark.parametrize("format", ["html", "pdf"])
def test_un_visiteur_sans_compte_ne_lit_rien_de_la_fiche(moteur, format):
    """L'adresse `/consignes` part au groupe (#3969) : la fiche nomme des personnes."""
    http, _ = client_http(moteur, None)
    reponse = http.get(f"/admin/fiche-arrivant?format={format}")
    assert reponse.status_code == 401
    assert set(reponse.json()) == {"detail", "code"}


@besoin_weasyprint
@pytest.mark.parametrize("langue,nom", [("fr", "fiche-arrivant.pdf"), ("en", "welcome-sheet.pdf")])
def test_la_route_rend_la_fiche_en_pdf(moteur, langue, nom):
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    reponse = http.get(f"/admin/fiche-arrivant?format=pdf&langue={langue}")
    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "application/pdf"
    assert reponse.content.startswith(b"%PDF")
    assert "inline" in reponse.headers["content-disposition"]
    assert nom in reponse.headers["content-disposition"]
    #  Données personnelles, régénérées à chaque appel : jamais de cache, comme le HTML.
    assert "no-store" in reponse.headers["cache-control"]
