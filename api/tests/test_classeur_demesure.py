"""Un classeur d'import se borne sur ce qu'il DEVIENT, pas seulement sur ce qu'il pèse reçu."""

from __future__ import annotations

import io
import struct
import zipfile

import pytest
from fastapi import HTTPException
from openpyxl.xml.constants import SHEET_MAIN_NS

from app.utils import import_xlsx, tours
from tests.aides_xlsx import classeur

_TETE = f'<worksheet xmlns="{SHEET_MAIN_NS}"><sheetData>'.encode()
_PIED = b"</sheetData></worksheet>"


def _avec(feuille: bytes | None = None, ajout: bytes | None = None) -> bytes:
    """Un vrai classeur, dont la feuille est remplacée, ou auquel une pièce est ajoutée."""
    sortie = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(classeur([["Lot"]]))) as source,
        zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as cible,
    ):
        for nom in source.namelist():
            remplacee = feuille is not None and nom.endswith("sheet1.xml")
            cible.writestr(nom, feuille if remplacee else source.read(nom))
        if ajout is not None:
            cible.writestr("xl/media/ajout.bin", ajout)
    return sortie.getvalue()


def _ligne(rang: int, colonne: str = "A") -> bytes:
    return b'<row r="%d"><c r="%s%d"><v>1</v></c></row>' % (rang, colonne.encode(), rang)


def _refuse(contenu: bytes) -> None:
    for lire in (
        import_xlsx.lignes_du_classeur,
        lambda c: import_xlsx.feuille_du_classeur(c, "Sheet"),
    ):
        with pytest.raises(HTTPException) as refus:
            lire(contenu)
        assert (refus.value.status_code, refus.value.detail) == (413, import_xlsx.CLASSEUR_DEMESURE)


def test_un_classeur_ordinaire_se_lit_comme_avant():
    lignes = [["Lot", "Nom"], [1, "Dupré"], [None, None], [3, None]]
    assert import_xlsx.lignes_du_classeur(classeur(lignes)) == [tuple(li) for li in lignes]


def test_la_taille_decompressee_est_bornee(monkeypatch):
    monkeypatch.setattr(import_xlsx, "DECOMPRESSE_MAX_MO", 1)
    contenu = _avec(ajout=bytes(1024 * 1024 + 1))
    assert len(contenu) < 20_000, "reçu, il est minuscule : seul son contenu est énorme"
    _refuse(contenu)


def test_une_taille_annoncee_a_tort_ne_livre_pas_plus():
    """Le contrôle lit la taille ANNONCÉE : la bibliothèque ne doit rien rendre au-delà."""
    contenu = bytearray(_avec(ajout=bytes(100_000)))
    fiche = contenu.rfind(b"xl/media/ajout.bin") - 46
    assert contenu[fiche : fiche + 4] == b"PK\x01\x02"
    contenu[fiche + 24 : fiche + 28] = struct.pack("<I", 10)
    with zipfile.ZipFile(io.BytesIO(bytes(contenu))) as archive:
        try:
            lu = archive.read("xl/media/ajout.bin")
        except zipfile.BadZipFile:
            lu = b""
    assert len(lu) <= 10


def test_le_nombre_de_lignes_est_borne(monkeypatch):
    monkeypatch.setattr(import_xlsx, "LIGNES_MAX", 50)
    juste = _avec(_TETE + b"".join(_ligne(i) for i in range(1, 51)) + _PIED)
    assert len(import_xlsx.lignes_du_classeur(juste)) == 50
    _refuse(_avec(_TETE + b"".join(_ligne(i) for i in range(1, 52)) + _PIED))


def test_une_ligne_au_bout_d_un_grand_vide_est_refusee():
    _refuse(_avec(_TETE + _ligne(1) + _ligne(900_000) + _PIED))


def test_un_rang_hors_d_excel_ne_se_parcourt_pas(monkeypatch):
    monkeypatch.setattr(import_xlsx, "_DERNIERE_LIGNE_EXCEL", 100_000)
    _refuse(_avec(_TETE + _ligne(1) + b'<row r="4000000000"></row>' + _PIED))


def test_une_mise_en_forme_tiree_jusqu_en_bas_ne_fait_rien_refuser():
    """Un classeur légitime dont le tableau est mis en forme sur toute la feuille."""
    vides = b'<row r="1048576"><c r="A1048576"/></row>'
    lignes = import_xlsx.lignes_du_classeur(_avec(_TETE + _ligne(1) + _ligne(2) + vides + _PIED))
    assert lignes == [(1,), (1,)]


def test_une_ligne_ne_garde_que_ses_premieres_colonnes():
    """Une cellule en dernière colonne fait compléter sa ligne jusqu'à elle : 16 384 valeurs."""
    feuille = _TETE + b"".join(_ligne(i) + b"" for i in range(1, 3)) + _ligne(3, "XFD") + _PIED
    lignes = import_xlsx.lignes_du_classeur(_avec(feuille))
    assert max(len(li) for li in lignes) <= import_xlsx.COLONNES_MAX


def test_un_classeur_se_lit_a_son_tour(monkeypatch):
    prises: list = []
    vrai = import_xlsx._valeurs

    def valeurs(feuille):
        prises.extend(d.file for d in tours._etat.demandes if d.en_cours)
        return vrai(feuille)

    monkeypatch.setattr(import_xlsx, "_valeurs", valeurs)
    import_xlsx.lignes_du_classeur(classeur([["a"]]))
    import_xlsx.feuille_du_classeur(classeur([["a"]]), "Sheet")
    assert prises == [tours.CLASSEUR] * 2
