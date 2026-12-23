"""L'export du parc en classeur Excel — le code en TEXTE, rangé par bâtiment puis par nom (#3903).

## Ce qu'il éprouve

1. un code qu'Excel lirait comme un nombre (`719869E08`, `00123456`) sort intact, en
   cellule TEXTE (`data_type` « s », format « @ ») : c'est le défaut signalé, où le CSV
   affichait `7,19869E+08` ;
2. aucune cellule n'est une formule, même un nom saisi « =… » ;
3. les lignes se rangent par bâtiment (ordre NATUREL : « 2 » avant « 10 »), puis par
   NOM de famille, puis par code — et sans bâtiment (en stock), après tous ;
4. une télécommande de PARKING, lot sans bâtiment, se range sous le bâtiment du
   logement de son porteur — sans quoi toutes les télécommandes tomberaient à la fin ;
5. la route sert un classeur au conseil, et le type inconnu reste un 422 ;
6. la colonne Accès dit ce que dit l'écran : vide sous le périmètre par défaut comme
   sous un accès sans périmètre, là où elle écrivait « Copropriété entière » (#3916).
"""

from __future__ import annotations

import io
import sys

import openpyxl
import pytest
from sqlmodel import Session

import app.models.core  # noqa: F401 — relations entre modèles
from app.models.copropriete import Batiment, Copropriete
from app.models.core import RoleUtilisateur
from app.routers.acces import parc_export
from app.utils.types_acces import TELECOMMANDE, VIGIK
from tests.aides_badges import _badge, _compte, _lier, _lot
from tests.aides_http import base_http, client_http

#: Un nom saisi comme une formule : il doit rester du texte dans le classeur.
NOM_EN_FORMULE = "=1+1"


def _feuille(contenu: bytes):
    return openpyxl.load_workbook(io.BytesIO(contenu)).active


def _batiment(session: Session, copro: Copropriete, numero: str) -> Batiment:
    bat = Batiment(numero=numero, copropriete_id=copro.id)
    session.add(bat)
    session.commit()
    session.refresh(bat)
    return bat


def _residence(session: Session):
    """Deux bâtiments, « 10 » créé AVANT « 2 » : l'ordre d'insertion contredit l'ordre
    naturel, qu'un tri de chaînes (« 10 » < « 2 ») contredirait aussi."""
    copro = Copropriete(nom="Résidence", adresse="1 rue Test")
    session.add(copro)
    session.commit()
    session.refresh(copro)
    return _batiment(session, copro, "10"), _batiment(session, copro, "2")


def _colonne(feuille, nom: str) -> list:
    rang = parc_export.COLONNES_EXPORT.index(nom) + 1
    return [feuille.cell(row=r, column=rang).value for r in range(2, feuille.max_row + 1)]


def test_le_code_reste_du_texte_dans_le_classeur():
    with base_http() as moteur, Session(moteur) as s:
        porteur = _compte(s, "Durand")
        for code in ("719869E08", "00123456"):
            _badge(s, VIGIK, code=code, detenteur=porteur)

        feuille = _feuille(parc_export.xlsx_du_parc(s, VIGIK))

    assert [c.value for c in feuille[1]] == parc_export.COLONNES_EXPORT
    codes = {feuille.cell(row=r, column=1) for r in range(2, feuille.max_row + 1)}
    assert {c.value for c in codes} == {"719869E08", "00123456"}, (
        "Un code a changé dans le classeur : Excel l'a lu comme un nombre."
    )
    for cellule in codes:
        assert cellule.data_type == "s", f"{cellule.value} n'est pas une cellule texte"
        assert cellule.number_format == "@", f"{cellule.value} n'est pas au format texte"


def test_aucune_cellule_n_est_une_formule():
    """🔒 Un nom « =… » s'exécuterait à l'ouverture si openpyxl en faisait une formule."""
    with base_http() as moteur, Session(moteur) as s:
        porteur = _compte(s, "Durand")
        porteur.prenom = NOM_EN_FORMULE
        s.add(porteur)
        s.commit()
        _badge(s, VIGIK, code="F-1", detenteur=porteur)

        feuille = _feuille(parc_export.xlsx_du_parc(s, VIGIK))

    for ligne in feuille.iter_rows():
        for cellule in ligne:
            assert cellule.data_type != "f", f"formule en {cellule.coordinate} : {cellule.value}"
    assert any(NOM_EN_FORMULE in (v or "") for v in _colonne(feuille, "Porteur"))


def test_rangees_par_batiment_puis_par_nom_puis_par_code():
    with base_http() as moteur, Session(moteur) as s:
        bat10, bat2 = _residence(s)
        martin, durand = _compte(s, "Martin"), _compte(s, "Durand")
        logement_10 = _lot(s, VIGIK, numero="101", batiment_id=bat10.id)
        logement_2 = _lot(s, VIGIK, numero="21", batiment_id=bat2.id)
        _lier(s, martin, logement_2)
        _lier(s, durand, logement_10)
        #  Créés dans le désordre : rien ne doit tenir à l'ordre d'insertion.
        _badge(s, VIGIK, code="A-STOCK")
        _badge(s, VIGIK, code="B-DUR", lot=logement_10)
        _badge(s, VIGIK, code="Z-MAR", lot=logement_2)
        _badge(s, VIGIK, code="Y-MAR", lot=logement_2)

        feuille = _feuille(parc_export.xlsx_du_parc(s, VIGIK))

    assert _colonne(feuille, "Code") == ["Y-MAR", "Z-MAR", "B-DUR", "A-STOCK"], (
        "Ordre attendu : bâtiment 2, puis 10 (ordre naturel), le code départageant ; "
        "en stock en dernier."
    )
    batiments = _colonne(feuille, "Bâtiment")
    assert batiments[:3] == ["Bât. 2", "Bât. 2", "Bât. 10"]
    assert not batiments[3], "un badge en stock n'a pas de bâtiment"
    #  Le nom servi porte une insécable (#3993) ; la cellule, une espace ordinaire : c'est
    #  elle qu'on tape dans un filtre ou une RECHERCHEV.
    assert _colonne(feuille, "Lot")[0].endswith("(lot 21)")


def test_le_nom_de_famille_range_dans_un_meme_batiment():
    """« Alix MARTIN » avant « Zoé DURAND » si l'on triait sur le nom affiché ; par
    NOM de famille, DURAND passe devant."""
    with base_http() as moteur, Session(moteur) as s:
        _, bat2 = _residence(s)
        martin, durand = _compte(s, "Martin"), _compte(s, "Durand")
        martin.prenom, durand.prenom = "Alix", "Zoé"
        s.add_all([martin, durand])
        s.commit()
        for porteur, numero, code in ((martin, "21", "A-1"), (durand, "22", "Z-9")):
            lot = _lot(s, VIGIK, numero=numero, batiment_id=bat2.id)
            _lier(s, porteur, lot)
            _badge(s, VIGIK, code=code, lot=lot)

        feuille = _feuille(parc_export.xlsx_du_parc(s, VIGIK))

    assert _colonne(feuille, "Code") == ["Z-9", "A-1"]


def test_une_telecommande_de_parking_suit_le_batiment_de_son_porteur():
    with base_http() as moteur, Session(moteur) as s:
        bat10, bat2 = _residence(s)
        martin, durand = _compte(s, "Martin"), _compte(s, "Durand")
        _lier(s, martin, _lot(s, VIGIK, numero="21", batiment_id=bat2.id))
        _lier(s, durand, _lot(s, VIGIK, numero="101", batiment_id=bat10.id))
        for porteur, numero, code in ((durand, "P1", "T-DUR"), (martin, "P2", "T-MAR")):
            place = _lot(s, TELECOMMANDE, numero=numero)  # un parking : aucun bâtiment
            _lier(s, porteur, place)
            _badge(s, TELECOMMANDE, code=code, lot=place)

        feuille = _feuille(parc_export.xlsx_du_parc(s, TELECOMMANDE))

    assert _colonne(feuille, "Code") == ["T-MAR", "T-DUR"]
    assert _colonne(feuille, "Bâtiment") == ["Bât. 2", "Bât. 10"], (
        "La télécommande d'une place de parking doit prendre le bâtiment du logement "
        "de son porteur : la place n'en a pas."
    )


def test_la_colonne_acces_se_tait_comme_l_ecran_sous_le_perimetre_par_defaut(monkeypatch):
    """🔴 #3916 : l'écran montre « — », l'export écrivait « Copropriété entière ».

    L'écran lit le libellé SERVI (`perimetre_libelle`), muet pour le périmètre par
    défaut ; l'export le recomposait par `perimetre_label`, qui nomme la racine. Un
    accès qui nomme un autre lieu, lui, garde son libellé.
    """
    #  La racine de l'arbre livré, sans charger tout l'arbre (#3916).
    #  Le module par `sys.modules` : le paquet `perimetres` exporte une fonction `arbre`.
    monkeypatch.setattr(
        sys.modules["app.utils.perimetres.arbre"], "code_par_defaut", lambda: "residence"
    )
    with base_http() as moteur, Session(moteur) as s:
        poses = {"D-DEF": '["residence"]', "D-VIDE": None, "D-ZONE": '["zone-z"]'}
        for code, perimetre in poses.items():
            _badge(s, VIGIK, code=code).perimetre_cible = perimetre
        s.commit()

        feuille = _feuille(parc_export.xlsx_du_parc(s, VIGIK))

    acces = dict(zip(_colonne(feuille, "Code"), _colonne(feuille, "Accès")))
    assert (acces["D-DEF"] or "", acces["D-VIDE"] or "") == ("", ""), (
        f"Accès sans périmètre propre : « {acces['D-DEF']} », « {acces['D-VIDE']} » — "
        "l'écran montre « — », l'export ne doit rien nommer."
    )
    assert "zone-z" in acces["D-ZONE"]


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_la_route_sert_un_classeur_au_conseil(role):
    with base_http() as moteur:
        http, _ = client_http(moteur, role)
        reponse = http.get("/acces/admin/vigik/export.xlsx")
        assert reponse.status_code == 200, reponse.text
        assert reponse.headers["content-type"].startswith("application/vnd.openxmlformats")
        assert ".xlsx" in reponse.headers["content-disposition"]
        _feuille(reponse.content)  # un classeur lisible, pas un CSV renommé

        inconnu = http.get("/acces/admin/x/export.xlsx")
        assert (inconnu.status_code, inconnu.json()["code"]) == (422, "type_invalide_types_acces")
