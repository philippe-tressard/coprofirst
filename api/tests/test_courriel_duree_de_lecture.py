"""Un courriel reçu se lit en une passe, quelle que soit sa longueur.

La relève lit tout message non lu — ses images, son texte, ses en-têtes cités — avant de
savoir s'il la concerne. Chaque lecture est donc linéaire, et ne lève rien : le message
serait repris à la relève suivante.
"""

from __future__ import annotations

import time
from email.message import EmailMessage

import pytest

from app.utils import courriel_decodage as decodage
from app.utils import courriel_fil as fil
from app.utils.courriel_entrant import numero_dans_sujet
from app.utils.courriel_pieces_jointes import trier
from app.utils.courriel_signature import _en_pixels
from tests.aides_courriel import image_png

LONGUEUR = 60_000
#: Une passe prend quelques millièmes de seconde ; la marge couvre un poste chargé.
SECONDES = 1.5


def _message(html: str) -> EmailMessage:
    m = EmailMessage()
    m["From"], m["Subject"] = "x@exemple.test", "Re: dossier"
    m.set_content("Bonjour")
    m.add_alternative(html, subtype="html", cte="base64")
    m.get_payload()[1].add_related(image_png(900, 700), "image", "png", cid="<a>")
    return m


def _transfert(corps: str) -> decodage.Transfert:
    return decodage.Transfert(
        note="",
        de="Nom <nom@exemple.test>",
        adresse="nom@exemple.test",
        corps=corps,
        date="12/09/2026 10:20",
    )


def _mesure(lecture) -> object:
    debut = time.process_time()
    rendu = lecture()
    assert time.process_time() - debut < SECONDES
    return rendu


@pytest.mark.parametrize("remplissage", [" ", "\t", "\n", "1", ".", "1 ", "a", "%"])
@pytest.mark.parametrize("forme", ['width="1{}!"', "style='width:1{}!'", "style='width{}:1px'"])
def test_le_tri_d_un_message_entier(forme, remplissage):
    html = f"<p>x</p><img src='cid:a' {forme.format(remplissage * LONGUEUR)}>"
    [piece] = _mesure(lambda: trier(_message(html))).pieces
    assert piece.integree


@pytest.mark.parametrize(
    "ligne",
    [
        "Message du " + " " * LONGUEUR + "x",
        "Message du 1" + " " * LONGUEUR + "x",
        "Le " + " " * LONGUEUR + "x",
        "De :" + " " * LONGUEUR + "x",
        " >" * LONGUEUR + "x",
    ],
)
def test_le_texte_et_le_transfert(ligne):
    _mesure(lambda: decodage._sans_citation(ligne))
    assert _mesure(lambda: decodage.transfert_dans("TR: x", ligne)) is None
    assert _mesure(lambda: fil._a_ecrit([ligne, "x"], 0)) is None


@pytest.mark.parametrize("prefixe", ["Re: Affaire", "Dossier #", "TR:", "Re:"])
def test_l_objet(prefixe):
    objet = prefixe + " " * LONGUEUR + "x"
    assert _mesure(lambda: numero_dans_sujet(objet)) is None
    _mesure(lambda: fil.titre_du_fil(objet))
    _mesure(lambda: fil.repere_ecrit(objet))


@pytest.mark.parametrize("remplissage", [" ", "a", "a.", "a@", "@"])
def test_l_adresse_d_un_message_transfere(remplissage):
    for fin in ("@", "x"):
        texte = f"---- Message transféré ----\nDe : {remplissage * LONGUEUR}{fin}\nDate : 1\n\nx"
        _mesure(lambda t=texte: decodage.transfert_dans("TR: x", t))


def test_les_marques_finales():
    lignes = _mesure(lambda: fil._sans_marques_finales(["Bonjour", *["-" * 9, ""] * LONGUEUR]))
    assert lignes == ["Bonjour"]


MESSAGE_DU = "Message du 29/09/26 08:43\n"


@pytest.mark.parametrize(
    "lignes",
    [
        "Objet : x\n",
        "Cc : x\n",
        "Cc : x\nsuite\n",
        "A:\n",
        "De : a\n",
        "De :\n",
        "De : a\nDate :\n",
        "Date :\n",
        MESSAGE_DU,
        "Cc : x\n" + MESSAGE_DU,
        "De : a\nCc : x\n" + MESSAGE_DU,
        "Le a\n",
        "Bonjour\n",
    ],
)
def test_le_decoupage_d_un_fil(lignes):
    """Le corps d'une réponse, quelle que soit la forme de ses lignes."""
    corps = "Bonjour\n\n" + lignes * (LONGUEUR // len(lignes))
    [message, *_] = _mesure(lambda: fil.messages_du_fil(_transfert(corps)))
    assert message.adresse == "nom@exemple.test"


# ── Le même résultat qu'avant ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("mesure", "attendu"),
    [
        ("120", 120),
        ("120px", 120),
        (" 120 PX ", 120),
        ("3.3229in", 319),
        ("1in", 96),
        ("2.54cm", 96),
        ("25.4 mm", 96),
        ("72pt", 96),
        ("0", 0),
        ("1.2.3", None),
        ("50%", None),
        ("auto", None),
        ("2em", None),
        ("1 2", None),
        ("-5px", None),
        ("", None),
        (None, None),
        ("9" * 400, None),
    ],
)
def test_une_mesure_se_lit_en_pixels(mesure, attendu):
    assert _en_pixels(mesure) == attendu


@pytest.mark.parametrize(
    ("ligne", "attendu"),
    [
        ("Message du 29/09/26 08:43", "29/09/26 08:43"),
        ("Message du   29/09/26 à 8 h 43 ", "29/09/26 à 8 h 43 "),
        ("Message du syndic", None),
        ("Message du 29/09/26", None),
    ],
)
def test_message_du(ligne, attendu):
    lu = decodage.MESSAGE_DU.match(ligne)
    assert (lu and lu[1]) == attendu


@pytest.mark.parametrize(
    ("de", "attendu"),
    [
        ("Nom <jean.dupre+essai@mail.exemple.test>", "jean.dupre+essai@mail.exemple.test"),
        ("jean@exemple.test, luc@exemple.test", "jean@exemple.test"),
        ("a@b@exemple.test", "b@exemple.test"),
        ("Nom", None),
        ("a@local", None),
    ],
)
def test_l_adresse_d_un_en_tete_cite(de, attendu):
    lu = decodage._ADRESSE.search(de)
    assert (lu and lu[0]) == attendu


def test_a_ecrit_garde_l_auteur_et_la_date():
    lignes = ["Le 12 sept. 2026 à 10:20, Nom", "<nom@exemple.test>   a  écrit  :", "x"]
    assert fil._a_ecrit(lignes, 0) == (
        {"de": "Nom <nom@exemple.test>", "date": "12 sept. 2026 à 10:20"},
        2,
    )


@pytest.mark.parametrize("jeu", ["inconnu", "x-mac-inconnu"])
def test_un_jeu_de_caracteres_inconnu_se_lit_en_utf8(jeu):
    m = EmailMessage()
    m["Content-Type"] = f"text/plain; charset={jeu}"
    m["Content-Transfer-Encoding"] = "8bit"
    m.set_payload("Été".encode())
    assert decodage._corps_lisible(m) == "Été"


@pytest.mark.parametrize(
    ("bloc", "auteurs"),
    [
        ("Objet : devis\nDe : Luc\nDate : 1/10/2026 8:05", ["Nom", "Luc"]),
        #  La première valeur d'une clé compte : le bloc commence à la seconde ligne « De : ».
        ("De :\nDe : Luc\nDate : 1/10/2026 8:05", ["Nom", "Luc"]),
        ("De : Eva\nDate :\nDe : Luc\nDate : 1/10/2026 8:05", ["Nom", "Luc"]),
        #  « Message du … » apporte sa date à un bloc qui n'en avait pas.
        ("De : Eva\nCc : x\nMessage du 1/10/26 8:05\nDe : Luc", ["Nom", "Luc"]),
        ("Objet : devis\nImportance : haute", ["Nom"]),
        ("De : Luc\nObjet : devis", ["Nom"]),
        ("Date : 1/10/2026 8:05\nObjet : devis", ["Nom"]),
    ],
)
def test_ou_commence_un_message_cite(bloc, auteurs):
    messages = fil.messages_du_fil(_transfert(f"Bonjour\n\n{bloc}\n\nMerci"))
    assert [m.nom for m in messages] == auteurs
