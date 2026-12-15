"""Les derniers refus restés français dans une réponse anglaise, servis traduits (#3532).

Suite de #3523 : les refus passés à une porte par une constante, un nom composé ou un
paramètre relayé, les refus du registre, les messages d'une `ReponseIllisible`, et les
valeurs que rendent les règles. En français, chacun est celui d'avant, au caractère près.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.erreurs_globales import corps_du_refus
from app.models.roles import RoleUtilisateur
from app.utils.courriel_delegation import refus_des_delegations
from app.utils.fichiers import message_format_refuse
from tests.aides_http import client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

AUCUN = 2_000_000_000


@pytest.mark.parametrize(
    "langue, attendu",
    [("fr", f"Ticket {AUCUN} introuvable"), ("en", f"Case {AUCUN} not found")],
)
def test_une_affaire_absente_de_la_relance_se_dit_dans_la_langue(moteur, langue, attendu):
    """`ou_404(…, f"Ticket {tid}")` : un nom composé, tenu en gabarit par `textes`."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
    reponse = http.post("/tickets/relance-syndic", json={"ticket_ids": [AUCUN]})
    assert reponse.status_code == 404, reponse.text
    assert reponse.json()["detail"] == attendu


def _en(detail: str) -> str:
    return corps_du_refus(HTTPException(409, detail), "en")["detail"]


@pytest.mark.parametrize(
    "francais, anglais",
    [
        #  Le refus passé à `exiger_objet_autorise`, par son défaut ou par l'appelant.
        ("Accès refusé", "Access denied"),
        ("Seul son auteur peut modifier un avis", "Only its author can edit a review"),
        (
            "Seuls son auteur et l'administration suppriment une question.",
            "Only its author and the administration can delete a question.",
        ),
        #  `FUSIONNER`, importé au module.
        (
            "Seul le conseil syndical fusionne des affaires",
            "Only the co-owners' council merges cases",
        ),
        #  Un refus du registre (`DecisionRefusee`) : une donnée reste telle quelle.
        ("Vague inconnue : Lente", "Unknown wave: Lente"),
        (
            "Seule une installation résiliée se supprime — et la référence jamais.",
            "Only a terminated installation can be deleted — and never the reference.",
        ),
        #  La porte des fichiers reçus, en démo (`demo.refuser_fichier_recu`).
        (
            "Indisponible en démonstration. Les visiteurs ne déposent pas de fichiers ; la démo "
            "apporte les siens.",
            "Unavailable in the demo. Visitors do not upload files; the demo brings its own.",
        ),
        #  Le repli de la synthèse.
        ("L'assistant n'a pas rendu de synthèse", "The assistant did not return a summary"),
    ],
)
def test_un_refus_relu_se_traduit(francais, anglais):
    assert _en(francais) == anglais


def test_le_message_d_une_reponse_illisible_se_traduit_dans_sa_phrase():
    assert _en("Réponse de l'assistant illisible : Réponse du modèle sans « reponse ».") == (
        "Unreadable answer from the assistant: Model response without “reponse”."
    )


def test_le_refus_d_une_delegation_se_traduit_et_garde_la_ligne_saisie():
    francais = refus_des_delegations("exemple.test = gmail, com")
    assert francais == (
        "Signataires délégués — « exemple.test = gmail, com » : « gmail, com » n'est pas un "
        "nom de domaine."
    )
    assert _en(francais) == (
        "Delegated signers — “exemple.test = gmail, com”: “gmail, com” is not a domain name."
    )


def test_un_type_inconnu_se_traduit_un_type_annonce_reste():
    inconnu = message_format_refuse("application/octet-stream", None, {".pdf"})
    assert inconnu == "Format non supporté : type inconnu. Attendu : .pdf."
    assert _en(inconnu) == "Unsupported format: unknown type. Expected: .pdf."
    assert _en(message_format_refuse("image/heic", "x.heic", {".pdf"})) == (
        "Unsupported format: image/heic. Expected: .pdf."
    )


@pytest.mark.parametrize(
    "langue, attendu",
    [("fr", "ce transfert a été validé"), ("en", "this transfer has been confirmed")],
)
def test_le_motif_d_un_transfert_bloque_est_servi_dans_la_langue(monkeypatch, langue, attendu):
    """`bloque` (`GET …/transferts`) : l'écran le place dans sa phrase traduite ; le motif
    suit la langue de la requête, et reste celui d'avant en français."""
    from datetime import datetime
    from types import SimpleNamespace

    from app.routers.tickets import transferts

    versement = SimpleNamespace(id=1, transfere_par_id=None, cree_le=datetime(2026, 1, 1))
    versement.affaire_creee = False
    monkeypatch.setattr(transferts, "exiger_objet_autorise", lambda *a, **k: None)
    monkeypatch.setattr(transferts, "peut_defaire_le_versement", lambda *a, **k: True)
    monkeypatch.setattr(transferts.versements, "a_proposer", lambda *a: [versement])
    monkeypatch.setattr(transferts.versements, "suites_du", lambda *a: [])
    monkeypatch.setattr(
        transferts.versements, "motif_bloquant", lambda *a: "ce transfert a été validé"
    )
    requete = SimpleNamespace(state=SimpleNamespace(), headers={"accept-language": langue})
    (lu,) = transferts.lister_transferts(
        1, session=SimpleNamespace(get=lambda *a: None), user=None, request=requete
    )
    assert lu.bloque == attendu
