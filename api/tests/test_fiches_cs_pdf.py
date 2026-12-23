"""Le PDF d'une fiche du conseil (#3780) : il échappe tout ce qu'il reçoit, se rédige dans la
langue du demandeur, ne dit jamais le sens d'un vote, et s'exporte.

Les deux premiers tests lisent le HTML que `fiches_pdf` compose — WeasyPrint n'est pas
requis ; le dernier rend le PDF (`besoin_weasyprint`), que la CI joue. ⚠️ Aucun ne juge la
MISE EN PAGE : elle se vérifie par un rendu réel dans l'image de l'API.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur, TypeLien, UserLot
from app.routers.admin.fiches_pdf import html_fiche_lot, html_fiche_personne
from app.routers.admin.fiches_schemas import FicheLot, FichePersonne
from tests.aides_base import compte
from tests.aides_fiches_cs import dossier_d_essai
from tests.aides_http import base_http, client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_pdf import besoin_weasyprint


def test_le_pdf_echappe_tout_ce_qu_il_recoit(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    personne = FichePersonne.model_validate(
        http.get(f"/admin/fiches/personnes/{ids['claire']}").json()
    )
    html = html_fiche_personne(
        personne,
        site_nom="Résidence <Test>",
        logo_png=None,
        langue="fr",
        site_url="https://exemple.test",
    )
    assert "Résidence &lt;Test&gt;" in html
    assert "<script>" not in html and "Remis en main propre &lt;script&gt;" in html
    assert "<b>versée</b>" not in html and "Caution &lt;b&gt;versée&lt;/b&gt;" in html
    assert "Confidentiel" in html and "Fiche de Claire MERCIER" in html
    assert "Paul ROUSSEL" in html and "paul.roussel@exemple.test" in html
    #  Une copropriétaire : la colonne « Copropriétaire » ne lui redit pas qui elle est.
    assert "<th>Copropriétaire</th>" not in html
    #  La personne extérieure à qui le lot a confié le badge : nommée, échappée.
    assert "Infirmière — Inès &lt;DUPONT&gt;" in html and "06 00 00 00 03" in html
    #  Le vote : le sondage, jamais l'option.
    assert "vert sapin" not in html
    #  Le numéro d'un dossier et le titre d'un sondage voté mènent à l'objet, sur le site.
    affaire, sondage = personne.affaires[0], personne.participation.sondages[0]
    assert f'<a href="https://exemple.test/tickets/{affaire.id}">{affaire.numero}</a>' in html
    assert f'<a href="https://exemple.test/sondages/{sondage.id}">' in html
    #  Une sous-section par nature, les trois toujours et dans l'ordre de l'écran ; une
    #  nature vide le dit (#3840).
    intitules = ["<h3>Sondages votés (1)</h3>", "<h3>Idées proposées (0)</h3>"]
    intitules.append("<h3>Petites annonces (0)</h3>")
    rangs = [html.index(i) for i in intitules]
    assert rangs == sorted(rangs)
    assert "Aucune idée proposée." in html and "Aucune petite annonce." in html

    lot = FicheLot.model_validate(http.get(f"/admin/fiches/lots/{ids['logement']}").json())
    html = html_fiche_lot(lot, site_nom="R", logo_png=None, langue="fr")
    assert "Fiche du lot — Logement (lot\u00a0214)" in html and "Personnes liées" in html
    assert "<script>" not in html


def test_le_pdf_se_redige_en_anglais():
    with base_http() as moteur:
        ids = dossier_d_essai(moteur)
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        lot = FicheLot.model_validate(http.get(f"/admin/fiches/lots/{ids['logement']}").json())
    html = html_fiche_lot(lot, site_nom="R", logo_png=None, langue="en")
    assert "Confidential" in html and "Confidentiel" not in html
    assert "Personnes liées" not in html


def test_le_pdf_d_un_locataire_nomme_le_coproprietaire(moteur):
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        paul = compte(s, prefixe="paul", prenom="Paul", nom="ROUSSEL")
        s.add(
            UserLot(user_id=paul.id, lot_id=ids["place"], type_lien=TypeLien.locataire, actif=True)
        )
        s.commit()
        paul_id = paul.id
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fiche = FichePersonne.model_validate(http.get(f"/admin/fiches/personnes/{paul_id}").json())
    for langue, entete, sans in (("fr", "Copropriétaire", "sans compte"), ("en", "Co-owner", "")):
        html = html_fiche_personne(fiche, site_nom="R", logo_png=None, langue=langue)
        assert f"<th>{entete}</th>" in html
        assert "Sophie LAMBERT" in html and sans in html


@besoin_weasyprint
@pytest.mark.parametrize(
    "route", ["personnes/{claire}", "lots/{logement}", "sans-compte/fichier-{place}"]
)
def test_l_export_rend_un_pdf(moteur, route):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    reponse = http.get(f"/admin/fiches/{route.format(**ids)}/pdf")
    assert reponse.status_code == 200, reponse.text
    assert reponse.headers["content-type"] == "application/pdf"
    assert reponse.content.startswith(b"%PDF")
    assert "fiche-" in reponse.headers["content-disposition"]
