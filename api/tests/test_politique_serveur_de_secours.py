"""La politique dit le fichier effacé qui attend sur le serveur de secours (#3878).

Le rejeu des effacements est armé le 22/12/2026 (`REJEU_EFFACEMENTS`, accord écrit de
l'administrateur) : la puce `SERVEUR_DE_SECOURS` dit la borne — au plus jusqu'au relais
de la nuit suivante. Le gabarit la porte après les sauvegardes, et `selon_forme_servie`
donne à un passage la forme du texte servi (gabarit ou éditeur).

La 0395, qui posait la puce dans le texte servi, est livrée dans la v4.22.0 : son test
est retiré (#3928, règle de `test_migrations_livrees_sans_test.py`).
"""

from __future__ import annotations

from app.seed.contenus_legaux_sauvegardes import (
    SAUVEGARDES,
    SERVEUR_DE_SECOURS,
    SERVEUR_DE_SECOURS_EN,
)
from app.utils.textes_livres import forme_editeur, selon_forme_servie


def test_le_gabarit_porte_la_puce_apres_les_sauvegardes():
    from app.seed.contenus_legaux import DEFAULT_LEGAL
    from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN

    assert SAUVEGARDES + SERVEUR_DE_SECOURS in DEFAULT_LEGAL["politique_confidentialite"]
    assert SERVEUR_DE_SECOURS_EN in DEFAULT_LEGAL_EN["politique_confidentialite"]


def test_la_forme_servie_suit_la_marque_de_l_editeur():
    assert selon_forme_servie("sans marque", SERVEUR_DE_SECOURS) == SERVEUR_DE_SECOURS
    assert selon_forme_servie("a&nbsp;b", SERVEUR_DE_SECOURS) == forme_editeur(SERVEUR_DE_SECOURS)
    assert selon_forme_servie("a&nbsp;b", "fin\xa0d'une puce.</li>") == (
        "fin&nbsp;d'une puce.</p></li>"
    )
