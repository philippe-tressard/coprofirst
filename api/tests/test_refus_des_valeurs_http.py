"""Une valeur française placée dans un refus se lit dans la langue de la réponse (#3523).

Le pendant de `test_refus_des_valeurs.py`, qui lit le dépôt : ici, des refus réels. En
français, chacun est celui d'avant, au caractère près.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.auth.jwt import creer_jeton_acces, hash_password
from app.erreurs_globales import corps_du_refus
from app.models.core import RoleUtilisateur
from app.utils.signatures_fichiers import signature_incoherente
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

ACTUEL = "Ancien-mot-2026"


@pytest.mark.parametrize(
    "langue, attendu",
    [
        (
            "fr",
            "Le mot de passe doit contenir : au moins 8 caractères, une lettre majuscule, "
            "un chiffre, un caractère spécial (@$!%*?&#._-+).",
        ),
        (
            "en",
            "The password must contain: at least 8 characters, an uppercase letter, a digit, "
            "a special character (@$!%*?&#._-+).",
        ),
    ],
)
def test_un_mot_de_passe_faible_se_refuse_dans_la_langue(moteur, langue, attendu):
    empreinte = hash_password(ACTUEL)
    http, ident = client_http(
        moteur, RoleUtilisateur.propriétaire, langue=langue, hashed_password=empreinte
    )
    #  Le jeton suit l'empreinte du mot de passe (`jwt.empreinte_du_compte`).
    http.cookies.set("access_token", creer_jeton_acces(ident, empreinte))
    reponse = http.post(
        "/auth/change-password",
        json={"mot_de_passe_actuel": ACTUEL, "nouveau_mot_de_passe": "abc"},
    )
    assert reponse.status_code == 400, reponse.text
    assert reponse.json()["detail"] == attendu


def _en(detail: str) -> str:
    return corps_du_refus(HTTPException(422, detail), "en")["detail"]


#: Les cinq motifs de `versement_transfert.motif_bloquant`, et leur anglais.
MOTIFS_DU_TRANSFERT = {
    "ce transfert a déjà été annulé": "this transfer has already been cancelled",
    "ce transfert a été validé": "this transfer has been confirmed",
    "une suite a été écrite dans cette affaire depuis ce transfert": (
        "a follow-up has been written in this case since this transfer"
    ),
    "un transfert suivant a été validé dans cette affaire": (
        "a later transfer has been confirmed in this case"
    ),
    "un transfert suivant a été versé dans cette affaire : annulez-le d'abord": (
        "a later transfer has been added to this case: cancel it first"
    ),
}


@pytest.mark.parametrize("motif", sorted(MOTIFS_DU_TRANSFERT))
def test_le_motif_d_un_transfert_bloque_se_traduit(motif):
    assert _en(f"Ce transfert ne peut plus être défait : {motif}.") == (
        f"This transfer can no longer be undone: {MOTIFS_DU_TRANSFERT[motif]}."
    )


def test_un_fichier_refuse_garde_son_extension_et_se_traduit():
    motif = signature_incoherente(b"pas un document", ".pdf")
    assert motif is not None
    assert _en(f"Fichier refusé : {motif}.") == (
        "File refused: the content does not match a .pdf file (the file signature is "
        "inconsistent with its extension)."
    )


def test_un_refus_place_dans_un_autre_se_traduit():
    """`{detail}` d'une visite et `{trop_bas}` d'un périmètre : des refus entiers du
    catalogue, relus par `traduire` — le libellé saisi reste tel quel."""
    assert _en("Visite 2 : Ce contrat n'est plus en cours.") == (
        "Visit 2: This contract is no longer current."
    )
    francais = "L'arborescence s'arrête au niveau 4 : ce geste poserait un périmètre au niveau 5."
    assert _en(f"Sous « Bâtiment A » : {francais}") == (
        "Under “Bâtiment A”: The tree stops at level 4: this would place a scope at level 5."
    )


def test_le_libelle_d_un_type_d_acces_se_traduit():
    assert _en("Télécommande déjà enregistré sur votre compte") == (
        "Remote control already registered on your account"
    )


def test_une_valeur_inconnue_reste_telle_quelle():
    """Une valeur `traduits` qu'aucune forme ne connaît passe telle qu'écrite."""
    assert _en("Fichier refusé : un motif que personne n'a écrit.") == (
        "File refused: un motif que personne n'a écrit."
    )
