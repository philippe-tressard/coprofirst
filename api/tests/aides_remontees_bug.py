"""Les aides des tests de la remontée des bugs : une clé d'App jetable, un GitHub simulé.

Lues par `test_remontees_bug.py` et `test_remontees_bug_dialogue.py`. Aucun appel réseau
ne part : `httpx.MockTransport` répond à la place de GitHub.
"""

from __future__ import annotations

import base64

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.config import get_settings


@pytest.fixture()
def cle_rsa(monkeypatch):
    privee = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = privee.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    monkeypatch.setattr(get_settings(), "remontee_github_app_id", "123")
    monkeypatch.setattr(get_settings(), "remontee_github_installation_id", "456")
    monkeypatch.setattr(get_settings(), "remontee_github_cle", base64.b64encode(pem).decode())
    return privee.public_key()


def client_github(reponses: dict[str, httpx.Response], vues: list[httpx.Request]) -> httpx.Client:
    def repondre(requete: httpx.Request) -> httpx.Response:
        vues.append(requete)
        return reponses[requete.url.path]

    return httpx.Client(transport=httpx.MockTransport(repondre))
