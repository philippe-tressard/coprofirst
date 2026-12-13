"""Un document et deux lecteurs fictifs, pour les règles qui disent OÙ un document se trouve
(`utils/documents` : `endroit_document`, `lien_document`). Sans base : un `SimpleNamespace`
suffit, ces règles ne lisent que la catégorie, l'affaire et le contrat du document."""

from __future__ import annotations

from types import SimpleNamespace

ADMIN = SimpleNamespace(has_role=lambda *roles: True)
RESIDENT = SimpleNamespace(has_role=lambda *roles: False)


def doc_fictif(code: str | None = None, **champs) -> SimpleNamespace:
    """Un document de la catégorie `code` (aucune si `None`) ; `champs` en surcharge."""
    valeurs = {"id": 7, "ticket_id": None, "contrat_id": None}
    valeurs.update(champs)
    return SimpleNamespace(categorie=SimpleNamespace(code=code) if code else None, **valeurs)


__all__ = ["ADMIN", "RESIDENT", "doc_fictif"]
