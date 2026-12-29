"""Les courriels qu'un test fait « partir » : interceptés, jamais envoyés (#3775).

La fixture `courriels` vivait dans `test_changement_adresse.py` ; un second fichier
(`test_passkeys.py`) en a eu besoin, et un test qui sert de bibliothèque ne se découpe
plus sans casser ceux qui s'en servent. Elle s'importe par son nom :
`from tests.aides_envois import courriels  # noqa: F401 — la fixture`.
"""

from __future__ import annotations

import pytest


@pytest.fixture()
def courriels(monkeypatch) -> list[tuple[str, str, dict]]:
    """Les courriels « envoyés » : (code, destinataire, contexte) — rien ne part."""
    envois: list[tuple[str, str, dict]] = []

    async def _intercepter(code, to, context, *args, **kwargs):
        envois.append((code, to, context))

    monkeypatch.setattr("app.utils.email.send_email", _intercepter)
    return envois


def poser_modele(session, code: str, *, actif: bool = True) -> None:
    """Le modèle du seed en base, et l'envoi allumé : le moteur réel peut partir (`faux_smtp`)."""
    from app.models.exploitation import ModeleEmail
    from app.models.reglages import ConfigSite
    from app.seed.emails import EMAIL_TEMPLATES

    _code, libelle, sujet, corps, _ = next(t for t in EMAIL_TEMPLATES if t[0] == code)
    session.add(ModeleEmail(code=code, libelle=libelle, sujet=sujet, corps_html=corps, actif=actif))
    session.add(ConfigSite(cle="smtp_enabled", valeur="1"))
    session.commit()


def rendre(code: str, contexte: dict) -> tuple[str, str]:
    """L'objet et le corps que ce modèle du seed écrit, en français, avec ce contexte."""
    from app.models.exploitation import ModeleEmail
    from app.seed.emails import EMAIL_TEMPLATES
    from app.utils.email import composer_email

    _code, libelle, sujet, corps, _actif = next(t for t in EMAIL_TEMPLATES if t[0] == code)
    commun = {
        "annee": 2026,
        "app": {"url": "https://exemple.test"},
        "residence": {"nom": "Les Tilleuls"},
        "reference_copro": "",
        "prefixe_copro": "",
    }
    return composer_email(
        ModeleEmail(code=code, libelle=libelle, sujet=sujet, corps_html=corps),
        {**commun, **contexte},
        site_nom="Les Tilleuls",
        site_url="https://exemple.test",
        email_footer="",
        langue="fr",
    )[:2]
