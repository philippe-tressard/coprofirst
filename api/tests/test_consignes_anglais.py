"""Les consignes de l'arrivant en anglais : proposées, validées par le conseil (#3338).

Ce que ce fichier tient :

1. le gabarit anglais du produit a la forme du français et les termes du glossaire ;
2. 🔴 une version PROPOSÉE n'est jamais servie : le lecteur anglais lit le français ;
3. une version validée est servie ; le français change → elle est PÉRIMÉE, dite au conseil ;
4. la pré-traduction du produit réemploie ce qui est déjà traduit, et n'invente rien ;
5. la porte : le conseil et l'administration, rubrique par rubrique comme le français ;
6. la fiche se choisit en français ou en anglais à l'impression, et échappe l'anglais ;
7. la migration n'écrit la proposition que sur le français qu'elle traduit.
"""

from __future__ import annotations

import ast
import json
import re

import pytest
from sqlmodel import Session

from app.models.core import ConfigSite, RoleUtilisateur
from app.seed.consignes_arrivant import ACCUEIL_GABARIT, ACCUEIL_GABARIT_EN, GABARIT, GABARIT_EN
from app.utils import fiche_arrivant, fiche_arrivant_consignes
from app.utils.consignes_anglais import (
    CLE_ANGLAIS,
    brouillon,
    consignes_servies,
    enregistrer_anglais,
    francais_de,
    lire_anglais,
)
from app.utils.consignes_arrivant import (
    CLE,
    MARQUEUR_SITE,
    MARQUEUR_SYNDIC,
    Consigne,
    consignes_en_html,
    enregistrer_consignes,
    lire_consignes,
)
from app.utils.etages import etage_label
from app.utils.fiche_arrivant import generer_fiche_arrivant, libelle_du_batiment
from app.utils.fiche_arrivant_consignes import decouper_titre
from app.utils.langue import LANGUE_PAR_DEFAUT, langue_admise
from app.utils.messages_api import catalogue
from tests import aides_migrations
from tests.aides_base import moteur_de_test
from tests.aides_glossaire import fautes_de_terme, formes_retirees
from tests.aides_http import base_http, client_http

pytestmark = pytest.mark.avec_base

FRANCAIS = [Consigne(titre="🚲 1. Vélos", contenu="Au **sous-sol**.\nSyndic : {syndic}.")]
ANGLAIS = [Consigne(titre="🚲 1. Bicycles", contenu="In the **basement**.\nAgent: {syndic}.")]


@pytest.fixture(name="moteur")
def moteur_fixture():
    with base_http() as moteur:
        yield moteur


# ── 1. Le gabarit du produit ────────────────────────────────────────────────


def _paires():
    yield ACCUEIL_GABARIT, ACCUEIL_GABARIT_EN
    for fr, en in zip(GABARIT, GABARIT_EN, strict=True):
        yield fr["titre"], en["titre"]
        yield fr["contenu"], en["contenu"]


def test_le_gabarit_anglais_a_la_forme_du_francais():
    assert len(GABARIT_EN) == len(GABARIT)
    for fr, en in zip(GABARIT, GABARIT_EN, strict=True):
        #  Même pictogramme, même numéro : la fiche découpe l'un et numérote l'autre.
        assert decouper_titre(fr["titre"])[:2] == decouper_titre(en["titre"])[:2]
        assert fr["contenu"].count("\n") == en["contenu"].count("\n")
    for fr, en in _paires():
        for marque in (MARQUEUR_SYNDIC, MARQUEUR_SITE, "**"):
            assert fr.count(marque) == en.count(marque), (marque, en)


def test_le_gabarit_anglais_suit_le_glossaire():
    for fr, en in _paires():
        assert not fautes_de_terme(fr, en), (fr, fautes_de_terme(fr, en))
        assert not formes_retirees(en), (en, formes_retirees(en))


def test_les_textes_de_la_fiche_suivent_le_glossaire():
    for entree in catalogue("documents").messages:
        if entree.code.startswith("fiche_"):
            assert not fautes_de_terme(entree.francais, entree.anglais), entree.code
            assert not formes_retirees(entree.anglais), entree.code


def test_chaque_texte_fixe_de_la_fiche_est_au_catalogue():
    """`formuler` retombe sur le français sans un mot : un texte oublié resterait français."""
    textes = set()
    arbres = [
        ast.parse(open(m.__file__, encoding="utf-8").read())
        for m in (fiche_arrivant, fiche_arrivant_consignes)
    ]
    #  Les constantes des DEUX modules : l'un importe celles de l'autre (`TITRE_CONSIGNES`).
    constantes = {
        n.targets[0].id: n.value.value
        for arbre in arbres
        for n in ast.walk(arbre)
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and isinstance(n.value, ast.Constant)
    }
    for arbre in arbres:
        for n in ast.walk(arbre):
            if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "dire" and n.args:
                premier = n.args[0]
                for branche in (
                    [premier.body, premier.orelse] if isinstance(premier, ast.IfExp) else [premier]
                ):
                    if isinstance(branche, ast.Constant):
                        textes.add(branche.value)
                    elif isinstance(branche, ast.Name):
                        textes.add(constantes[branche.id])
    #  Le relevé lui-même doit voir les textes : un analyseur qui ne trouve rien est muet.
    assert {
        fiche_arrivant_consignes.TITRE_CONSIGNES,
        "Gestionnaire",
        "Contact",
        fiche_arrivant_consignes.RAPPEL,
    } <= textes
    absents = sorted(t for t in textes if t not in catalogue("documents").par_phrase)
    assert not absents, f"Au catalogue (section documents) : {absents}"


def test_l_etage_se_dit_en_anglais():
    assert [etage_label(n, suffixe=True, langue="en") for n in (0, -1, 1, 2, 3, 4, 11, 22)] == [
        "Ground floor",
        "Basement 1",
        "1st floor",
        "2nd floor",
        "3rd floor",
        "4th floor",
        "11th floor",
        "22nd floor",
    ]
    assert etage_label(2, suffixe=True) == "2ème étage"


# ── 2 et 3. Ce qui est servi ────────────────────────────────────────────────


def test_le_gabarit_se_sert_traduit_sans_validation(session):
    lues, langue = consignes_servies(session, "en")
    assert langue == "en"
    assert [c.model_dump() for c in lues.consignes] == GABARIT_EN
    assert lues.accueil == ACCUEIL_GABARIT_EN
    assert lire_anglais(session).etat == "modele"
    assert consignes_servies(session, "fr")[0].consignes == lire_consignes(session).consignes


def test_sans_version_le_lecteur_anglais_lit_le_francais(session):
    enregistrer_consignes(session, FRANCAIS)
    lues, langue = consignes_servies(session, "en")
    assert (langue, lues.consignes) == ("fr", FRANCAIS)
    etat = lire_anglais(session)
    assert (etat.etat, etat.servie) == ("aucune", False)


def test_une_proposition_n_est_jamais_servie(session):
    enregistrer_consignes(session, FRANCAIS)
    etat = enregistrer_anglais(session, ANGLAIS, "Welcome.", valider=False)
    assert (etat.etat, etat.servie, etat.perimee) == ("proposee", False, False)
    lues, langue = consignes_servies(session, "en")
    assert (langue, lues.consignes) == ("fr", FRANCAIS)


def test_une_version_validee_est_servie(session):
    enregistrer_consignes(session, FRANCAIS)
    etat = enregistrer_anglais(session, ANGLAIS, "Welcome.", valider=True)
    assert (etat.etat, etat.servie, etat.perimee) == ("validee", True, False)
    lues, langue = consignes_servies(session, "en")
    assert (langue, lues.consignes, lues.accueil) == ("en", ANGLAIS, "Welcome.")


def test_le_francais_change_l_anglais_est_perime_et_reste_servi(session):
    enregistrer_consignes(session, FRANCAIS)
    enregistrer_anglais(session, ANGLAIS, "Welcome.", valider=True)
    enregistrer_consignes(session, [*FRANCAIS, Consigne(titre="Tri", contenu="Le mardi.")])
    etat = lire_anglais(session)
    assert (etat.etat, etat.perimee, etat.servie) == ("validee", True, True)
    #  Le brouillon suit le français d'aujourd'hui : l'ancienne rubrique reprend sa
    #  traduction, la neuve arrive vide — rien ne la retraduit sans le conseil.
    assert [(r.titre, r.contenu) for r in etat.consignes] == [
        (ANGLAIS[0].titre, ANGLAIS[0].contenu),
        ("", ""),
    ]
    assert consignes_servies(session, "en")[0].consignes == ANGLAIS


def test_une_version_illisible_vaut_rien(session):
    enregistrer_consignes(session, FRANCAIS)
    session.add(ConfigSite(cle=CLE_ANGLAIS, valeur="{pas du json"))
    session.commit()
    assert consignes_servies(session, "en")[1] == "fr"
    assert lire_anglais(session).etat == "aucune"


# ── 4. La pré-traduction du produit ─────────────────────────────────────────


def test_la_pre_traduction_reemploie_le_gabarit_champ_par_champ(session):
    modifiee = [Consigne(**c) for c in GABARIT]
    modifiee[1] = Consigne(titre=GABARIT[1]["titre"], contenu="Collecte le **mardi**.")
    enregistrer_consignes(session, modifiee)
    rubriques, accueil = brouillon(francais_de(lire_consignes(session)), None)
    assert accueil == ACCUEIL_GABARIT_EN
    assert [r.titre for r in rubriques] == [c["titre"] for c in GABARIT_EN]
    assert [r.contenu for r in rubriques] == [
        GABARIT_EN[0]["contenu"],
        "",
        GABARIT_EN[2]["contenu"],
    ]


# ── 5. La porte ─────────────────────────────────────────────────────────────

ROUTE = "/admin/consignes-arrivant/anglais"
SAISIE = {"consignes": [c.model_dump() for c in ANGLAIS], "accueil": "Welcome.", "valider": True}


def test_un_resident_ne_lit_ni_ne_propose_ni_ne_valide_l_anglais(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.résident)
    assert http.get(ROUTE).status_code == 403
    #  Ni une proposition, ni une validation : les deux gestes sont au conseil.
    for valider in (False, True):
        assert http.put(ROUTE, json={**SAISIE, "valider": valider}).status_code == 403


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_le_conseil_relit_et_valide(moteur, role):
    http, _ = client_http(moteur, role)
    assert (
        http.put(
            "/admin/consignes-arrivant", json={"consignes": [FRANCAIS[0].model_dump()]}
        ).status_code
        == 200
    )
    assert http.get(ROUTE).json()["etat"] == "aucune"
    r = http.put(ROUTE, json=SAISIE)
    assert r.status_code == 200, r.text
    assert (r.json()["etat"], r.json()["servie"]) == ("validee", True)
    #  L'écran d'édition du français reste en français, quoi que dise l'anglais.
    assert http.get("/admin/consignes-arrivant").json()["consignes"] == [FRANCAIS[0].model_dump()]


def test_l_anglais_suit_le_francais_rubrique_par_rubrique(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    r = http.put(ROUTE, json={**SAISIE, "consignes": SAISIE["consignes"] * 2})
    assert r.status_code == 400
    assert http.put(ROUTE, json={**SAISIE, "accueil": ""}).status_code == 422
    #  Des espaces seules ne sont pas une phrase : refusées à la saisie, pas en 500.
    assert http.put(ROUTE, json={**SAISIE, "accueil": "   "}).status_code == 422


# ── 6. La fiche ─────────────────────────────────────────────────────────────


def _fiche(session, langue: str, langue_document: str | None = None) -> str:
    """La fiche servie dans `langue` ; `langue_document` force ce que reçoit le générateur."""
    lues, langue_consignes = consignes_servies(session, langue)
    return generer_fiche_arrivant(
        cs_data={
            "ag_annee": 2026,
            "membres": [
                {
                    "genre": "Mme",
                    "prenom": "Ada",
                    "nom": "Exemple",
                    "etage": 0,
                    "batiment_id": None,
                },
                {
                    "genre": "M.",
                    "prenom": "Léo",
                    "nom": "Témoin",
                    "etage": 2,
                    "batiment_id": 3,
                    "est_gestionnaire_site": True,
                },
            ],
        },
        syndic_data={"nom_syndic": "", "adresse": "", "membres": []},
        site_nom="Résidence Témoin",
        site_url="https://exemple.test",
        logo_png=None,
        consignes=consignes_en_html(lues, "", langue_consignes),
        accueil=lues.accueil,
        langue=langue_document or langue,
        langue_consignes=langue_consignes,
    )


def test_la_fiche_anglaise_traduit_l_habillage_et_le_gabarit(session):
    fiche = _fiche(session, "en")
    assert '<html lang="en">' in fiche
    for attendu in (
        "Welcome to your residence!",
        "Co-owners&#x27; council",
        "Ground floor",
        #  « Ms », l'usage britannique neutre — plus « Mrs » (Philippe, 11/12/2026, #3358).
        "Ms Ada",
        #  « Site manager » est le chef de chantier : deux notions, deux mots (#3358).
        "Website administrator",
        "Block 3",
    ):
        assert attendu in fiche or attendu.replace("&#x27;", "'") in fiche, attendu
    assert "Ask the managing agent of the co-owned building to change" in fiche
    assert "Mrs " not in fiche and "Site manager" not in fiche
    for francais in ("Bienvenue dans votre résidence", "Conseil syndical", "RDC", "Mme ", "Bât"):
        assert francais not in fiche, francais
    assert ' lang="fr"' not in fiche


def test_la_fiche_anglaise_garde_le_francais_non_valide_et_le_dit(session):
    enregistrer_consignes(session, FRANCAIS, "Bonjour.")
    enregistrer_anglais(session, ANGLAIS, "Welcome.", valider=False)
    fiche = _fiche(session, "en")
    assert "Welcome to your residence!" in fiche
    assert '<p class="accueil" lang="fr">Bonjour.</p>' in fiche
    assert '<div lang="fr">' in fiche and "Vélos" in fiche and "Bicycles" not in fiche
    assert "Syndic : de la copropriété." in fiche


def test_l_anglais_valide_s_imprime_echappe(session):
    enregistrer_consignes(session, FRANCAIS)
    enregistrer_anglais(
        session,
        [Consigne(titre="<b>Bikes</b>", contenu="<script>x</script> **here**")],
        "<i>Hi</i>",
        True,
    )
    fiche = _fiche(session, "en")
    assert "&lt;b&gt;Bikes&lt;/b&gt;" in fiche and "&lt;script&gt;" in fiche
    assert "<script>x" not in fiche and "<i>Hi" not in fiche
    assert "<strong>here</strong>" in fiche


def test_la_fiche_francaise_ne_change_pas(session):
    enregistrer_consignes(session, FRANCAIS)
    enregistrer_anglais(session, ANGLAIS, "Welcome.", valider=True)
    fiche = _fiche(session, "fr")
    assert '<html lang="fr">' in fiche and "Bienvenue dans votre résidence !" in fiche
    assert "Bicycles" not in fiche and ' lang="en"' not in fiche


def test_la_langue_du_document_vient_de_la_liste_fermee(session):
    """Une langue hors liste ne s'écrit pas dans `lang` : la constante par défaut la remplace
    (alerte CodeQL du #3338). La route la borne déjà ; la fiche ne compte pas sur elle."""
    assert langue_admise("en") == "en" and langue_admise(None) == LANGUE_PAR_DEFAUT
    piege = '"><script>alert(1)</script>'
    assert langue_admise(piege) == LANGUE_PAR_DEFAUT
    hostile = _fiche(session, "fr", piege)
    assert '<html lang="fr">' in hostile and "<script>alert" not in hostile
    assert hostile == _fiche(session, "fr")


def test_la_langue_se_choisit_a_l_impression_sinon_celle_du_lecteur(moteur):
    http, ident = client_http(moteur, RoleUtilisateur.résident)
    assert '<html lang="fr">' in http.get("/admin/fiche-arrivant").text
    assert '<html lang="en">' in http.get("/admin/fiche-arrivant?langue=en").text
    #  Sans paramètre : l'appareil, puis le choix du compte qui l'emporte.
    assert (
        '<html lang="en">'
        in http.get("/admin/fiche-arrivant", headers={"Accept-Language": "en-GB"}).text
    )
    from app.models.core import Utilisateur

    with Session(moteur) as s:
        compte = s.get(Utilisateur, ident)
        compte.langue = "fr"
        s.add(compte)
        s.commit()
    assert (
        '<html lang="fr">'
        in http.get("/admin/fiche-arrivant", headers={"Accept-Language": "en-GB"}).text
    )
    assert http.get("/admin/fiche-arrivant?langue=de").status_code == 422


# ── 7. La migration ─────────────────────────────────────────────────────────

_0359 = aides_migrations.charger_migration("0359")


def _base(consignes: list[dict], accueil: str | None = None, anglais: str | None = None):
    moteur = moteur_de_test()
    with Session(moteur) as s:
        s.add(ConfigSite(cle=CLE, valeur=json.dumps(consignes, ensure_ascii=False)))
        if accueil is not None:
            s.add(ConfigSite(cle="accueil_arrivant", valeur=accueil))
        if anglais is not None:
            s.add(ConfigSite(cle=CLE_ANGLAIS, valeur=anglais))
        s.commit()
    return moteur


def test_la_migration_propose_sur_le_francais_qu_elle_traduit():
    moteur = _base(_0359.CONSIGNES_FR)
    aides_migrations.jouer_pas(moteur, _0359.upgrade)
    aides_migrations.jouer_pas(moteur, _0359.upgrade)  # rejouée : rien de plus
    with Session(moteur) as s:
        etat = lire_anglais(s)
        assert (etat.etat, etat.servie, etat.perimee) == ("proposee", False, False)
        assert [r.titre for r in etat.consignes] == [c["titre"] for c in GABARIT_EN]
        #  Proposée : le lecteur anglais lit encore le français.
        assert consignes_servies(s, "en")[1] == "fr"
    aides_migrations.jouer_pas(moteur, _0359.downgrade)
    with Session(moteur) as s:
        assert s.get(ConfigSite, CLE_ANGLAIS) is None
    moteur.dispose()


def test_la_proposition_reprend_le_gabarit_traduit():
    """Les rubriques 1 et 3 de la résidence sont celles du gabarit : même traduction."""
    for i in (0, 2):
        assert _0359.CONSIGNES_FR[i] == GABARIT[i]
        assert _0359.CONSIGNES_EN[i] == GABARIT_EN[i]
    assert (_0359.ACCUEIL_FR, _0359.ACCUEIL_EN) == (ACCUEIL_GABARIT, ACCUEIL_GABARIT_EN)
    for fr, en in zip(_0359.CONSIGNES_FR, _0359.CONSIGNES_EN, strict=True):
        assert not fautes_de_terme(fr["contenu"], en["contenu"])
        assert fr["contenu"].count("**") == en["contenu"].count("**")


@pytest.mark.parametrize(
    "consignes, accueil, anglais",
    [
        (GABARIT, None, None),  # une autre copropriété : le gabarit
        (_0359.CONSIGNES_FR, "Un accueil saisi.", None),  # l'accueil a été saisi depuis
        (_0359.CONSIGNES_FR, None, '{"deja": "la"}'),  # une version existe déjà
    ],
)
def test_la_migration_ne_touche_pas_un_autre_francais(consignes, accueil, anglais):
    moteur = _base(consignes, accueil, anglais)
    aides_migrations.jouer_pas(moteur, _0359.upgrade)
    with Session(moteur) as s:
        ligne = s.get(ConfigSite, CLE_ANGLAIS)
        assert (ligne.valeur if ligne else None) == anglais
    moteur.dispose()


def test_aucun_nom_de_rue_dans_le_gabarit_anglais():
    texte = json.dumps(GABARIT_EN, ensure_ascii=False) + ACCUEIL_GABARIT_EN
    assert not re.search(r"Hostachy|Berteaux", texte)


@pytest.mark.parametrize(
    ("libelle", "anglais"),
    [
        ("Bâtiment 3", "Block 3"),
        ("Bât. 12", "Block 12"),
        #  Un nom libre, saisi par la copropriété, reste tel quel (#3358).
        ("Les Tilleuls", "Les Tilleuls"),
        ("Bâtiment A", "Bâtiment A"),
        ("Bâtiment 3 bis", "Bâtiment 3 bis"),
    ],
)
def test_le_batiment_numerote_se_dit_block_sur_la_fiche_anglaise(libelle, anglais):
    assert libelle_du_batiment(libelle, "en") == anglais
    #  Le français, à l'octet.
    assert libelle_du_batiment(libelle, "fr") == libelle
