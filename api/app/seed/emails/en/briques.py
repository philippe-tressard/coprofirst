"""Briques des modèles anglais partagées par deux familles (#3298).

L'ouverture d'un objet TRANSMIS — une affaire ou une publication envoyée au syndic, au
conseil ou en copie à son auteur — est la même dans les deux familles : un titre qui dit
« nouveau commentaire » ou la création, une phrase, puis le cadre du commentaire et
l'historique. Écrite une fois ici, comme le français l'écrit une fois par famille.
"""

from __future__ import annotations

from app.seed.emails.fragments import historique_discret, titre


def ouverture_transmise(
    titre_creation: str, phrase_creation: str, phrase_commentaire: str, cadre: str
) -> str:
    """Le titre, la phrase de création ou de commentaire, puis `cadre` et l'historique."""
    return (
        titre("{% if is_commentaire %}💬 New comment{% else %}" + titre_creation + "{% endif %}")
        + '<p style="margin:0 0 16px">'
        + "{% if is_commentaire %}"
        + phrase_commentaire
        + "{% else %}"
        + phrase_creation
        + "{% endif %}"
        + "</p>"
        + "{% if is_commentaire %}"
        + cadre
        + historique_discret("en")
        + "{% endif %}"
    )
