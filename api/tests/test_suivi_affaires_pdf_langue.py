"""Le rapport « Suivi des affaires » dans la langue du compte qui le demande (#3298).

Décision de Philippe du 10/12/2026 : le suivi des affaires part dans la langue du
demandeur ; le compte rendu CS/Syndic et la fiche arrivant restent en français. Ce
qui est tenu ici :

- le français par défaut, celui d'avant — un compte sans choix reçoit le même rapport ;
- l'anglais, sans un texte fixe français, et sans toucher à ce que la copropriété a
  écrit (titres, périmètres, résumés) ;
- chaque texte fixe du rapport au catalogue (section `documents`) : un oubli y
  partirait en français sans un mot ;
- la route lit la langue du compte, jamais celle de l'appareil.
"""

from __future__ import annotations

import ast
import inspect
import json
from dataclasses import replace

import pytest

from app.models.core import RoleUtilisateur
from app.models.tickets import Ticket
from app.routers import suivi_affaires as routeur
from app.utils import horloge
from app.utils.messages_api import catalogue
from app.utils.suivi_affaires import pdf
from app.utils.suivi_affaires.releve import Releve, lire_affaire
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import client_http
from tests.aides_suivi import affaire_ouverte
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

#: Les textes fixes du rapport, tels qu'on les lisait avant #3298.
FRANCAIS = (
    "Suivi des affaires",
    "Édité le",
    "affaires non fermées",
    "de plus de 90 jours",
    "affaires fusionnées",
    "Par catégorie",
    "Par bâtiment",
    "Âge",
    "Ouverte le",
    "Catégorie",
    "Périmètre :",
)

#  Le relevé du catalogue lit `pdf` par son source : le fichier se déclare avec base,
#  le balayage sans base ne le joue pas (#3172). Les jours se posent à l'heure hostile.
pytestmark = [pytest.mark.avec_base, pytest.mark.usefixtures("heure_hostile")]


def _releve() -> Releve:
    jour = horloge.aujourd_hui()

    def ticket(i: int, jours: int, perimetre: list[str]) -> Ticket:
        return Ticket(
            id=i,
            numero=f"S-{i}",
            titre="Fuite colonne B" if i == 1 else f"Interphone {i}",
            description="<p>Plombier mandaté.</p>",
            categorie="panne",
            statut="en_cours",
            perimetre_cible=json.dumps(perimetre),
            cree_le=il_y_a_jours(jours),
            resume_ia="Le syndic attend le devis.",
        )

    affaires = [
        lire_affaire(ticket(1, 120, ["batiment_b"]), jour, {"en_cours": "Chez le syndic"}),
        lire_affaire(ticket(2, 4, ["batiment_a"]), jour, {"en_cours": "Chez le syndic"}),
    ]
    affaires[0] = replace(affaires[0], fusionnees=["S-8", "S-9"])
    return Releve(jour=jour, affaires=affaires)


def test_le_rapport_d_un_compte_sans_choix_est_le_rapport_francais():
    r = _releve()
    html = pdf.html_rapport(r, site_nom="R", logo_png=None)
    assert html == pdf.html_rapport(r, site_nom="R", logo_png=None, langue="fr")
    assert "<html lang='fr'>" in html
    for texte in FRANCAIS:
        assert texte in html, texte
    assert "120 j" in html


def test_le_rapport_anglais_traduit_ses_textes_et_garde_ceux_de_la_copropriete():
    html = pdf.html_rapport(_releve(), site_nom="R", logo_png=None, langue="en")
    assert "<html lang='en'>" in html
    for texte in FRANCAIS:
        assert texte not in html, texte
    for texte in (
        "Case tracking",
        "Issued on",
        "open cases",
        "over 90 days old",
        "merged cases",
        "By category",
        "By block",
        "Age",
        "Opened on",
        "Category",
        "Scope:",
        "120 d",
        "Fault",
    ):
        assert texte in html, texte
    #  Ce que la copropriété a écrit reste dans sa langue.
    assert "Fuite colonne B" in html
    assert "Le syndic attend le devis." in html


def test_un_rapport_vide_dit_qu_il_n_y_a_rien_dans_la_langue():
    vide = Releve(jour=horloge.aujourd_hui())
    assert "Aucune affaire ouverte." in pdf.html_rapport(vide, site_nom="R", logo_png=None)
    assert "No open cases." in pdf.html_rapport(vide, site_nom="R", logo_png=None, langue="en")


def _textes_fixes() -> set[str]:
    """Les chaînes que `pdf` passe à `formuler_document`, branches d'un `a if c else b` comprises,
    et les titres de `TITRES` — lues sur le code, pas recopiées."""
    textes = set(pdf.TITRES.values())
    for noeud in ast.walk(ast.parse(inspect.getsource(pdf))):
        if not (
            isinstance(noeud, ast.Call)
            and isinstance(noeud.func, ast.Name)
            and noeud.func.id == "formuler_document"
            and noeud.args
        ):
            continue
        premier = noeud.args[0]
        branches = [premier.body, premier.orelse] if isinstance(premier, ast.IfExp) else [premier]
        textes |= {b.value for b in branches if isinstance(b, ast.Constant)}
    for valeur in inspect.signature(pdf.tableau_html).parameters.values():
        if valeur.name in ("entete", "vide"):
            textes.add(valeur.default)
    return textes


def test_chaque_texte_fixe_du_rapport_est_au_catalogue():
    textes = _textes_fixes()
    #  Le relevé lui-même doit voir les textes : un analyseur qui ne trouve rien est muet.
    assert {"Âge", "Suivi des affaires", "affaire fusionnée", "Aucune affaire ouverte."} <= textes
    connus = catalogue("documents").par_phrase
    absents = sorted(t for t in textes if t not in connus)
    assert not absents, f"Au catalogue (section documents) : {absents}"


def test_l_export_suit_la_langue_du_compte(moteur, monkeypatch):
    recus: list[str] = []

    def generer(_r, **kw):
        recus.append(kw["langue"])
        return b"%PDF-1.7"

    monkeypatch.setattr(routeur, "generer_pdf", generer)
    affaire_ouverte(moteur, "Interphone muet", jours=3)
    anglais, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue="en")
    assert anglais.post("/suivi-affaires/pdf").status_code == 200
    #  Sans choix : le français, même si l'appareil annonce l'anglais.
    sans_choix, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    reponse = sans_choix.post("/suivi-affaires/pdf", headers={"Accept-Language": "en"})
    assert reponse.status_code == 200
    assert recus == ["en", "fr"]


def test_un_nom_de_batiment_n_est_jamais_traduit():
    """Au rendu, seuls une catégorie et « Plusieurs bâtiments » se traduisent, reconnus à
    leur clé : un libellé de bâtiment qui ressemblerait à un texte du catalogue (« Panne »)
    reste tel quel.

    Le libellé CALCULÉ d'un bâtiment (« Bât. N » → « Block N », #3518) se dit dans la
    langue en amont (`libelles_batiments`) ; ce que la copropriété a SAISI — son numéro —
    n'y est jamais traduit : « Block Panne », jamais « Block Fault »."""
    from types import SimpleNamespace

    from app.utils.batiments import libelle_batiment
    from app.utils.suivi_affaires.pdf_barres import repartition_html
    from app.utils.suivi_affaires.repartition import (
        CLE_PLUSIEURS,
        LIBELLE_PLUSIEURS,
        Barre,
        Tranche,
    )

    barres = [
        Barre("batiment_1", "Panne", 2, [Tranche("panne", "Panne", 2, "s1")]),
        Barre(CLE_PLUSIEURS, LIBELLE_PLUSIEURS, 1, [Tranche("batiment_1", "Panne", 1, "p1")]),
    ]
    html = repartition_html("T", barres, "en")
    assert '<td class="nom">Panne</td>' in html
    assert '<td class="nom">Several blocks</td>' in html
    assert ">Fault</span>" in html  # la catégorie, dans la légende
    assert ">Panne</span>" in html  # le bâtiment, dans la légende

    calcule = libelle_batiment(SimpleNamespace(numero="Panne"), "en")
    assert calcule == "Block Panne"
    html = repartition_html("T", [Barre("bat:1", calcule, 1, [])], "en")
    assert '<td class="nom">Block Panne</td>' in html
