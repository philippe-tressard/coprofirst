"""L'anglais est la seconde langue d'interface, et les consignes le disent (#3296).

`standards/11-interface-et-ux.md` §8 admet l'anglais comme seule seconde langue
d'INTERFACE, en catalogue de traduction aux clés françaises, « annoncée dans le
`CLAUDE.md` du produit » ; Philippe a lancé le chantier le 09/12/2026 (#3291).
Jusque-là `CLAUDE.md`, `CONTRIBUTING.md`, le pré-flight injecté à chaque session et
les spécifications disaient « français exclusif » : une consigne périmée relue à
chaque session fait refuser le travail qu'on lui demande.

Ce contrôle refuse le retour de la formule dans un document versionné, et exige
l'annonce dans `CLAUDE.md`.
"""

from __future__ import annotations

import re

from tests.conftest import fichiers_versionnes, racine_depot

#: Ce que disait la consigne d'avant le chantier.
PERIMEE = re.compile(r"fran[cç]ais\s+exclusif|exclusivement\s+en\s+fran[cç]ais", re.IGNORECASE)


def test_aucun_document_ne_dit_plus_francais_exclusif():
    documents = fichiers_versionnes("*.md")
    assert len(documents) >= 50, "la portée a changé : le contrôle ne mesure plus rien"
    fautes = [
        f"{chemin.relative_to(racine_depot())}:{n}"
        for chemin in documents
        for n, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1)
        if PERIMEE.search(ligne)
    ]
    assert not fautes, "« français exclusif » est périmé depuis #3291 : " + ", ".join(fautes)


def test_claude_md_annonce_l_anglais_et_renvoie_au_standard():
    """L'entrée « Langue » de la Stack, ses lignes de suite comprises."""
    lignes = (racine_depot() / "CLAUDE.md").read_text(encoding="utf-8").splitlines()
    debut = next(i for i, lg in enumerate(lignes) if lg.startswith("- **Langue**"))
    suite = lignes[debut + 1 :]
    fin = next((i for i, lg in enumerate(suite) if not lg.startswith("  ")), len(suite))
    entree = " ".join([lignes[debut], *suite[:fin]])
    assert "anglais" in entree and "standards/11" in entree and "glossaire" in entree, entree
