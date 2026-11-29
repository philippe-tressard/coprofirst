"""Deux prestataires de test ne portent jamais le même nom (#3198).

`aides_affaire._prestataire` tirait le nom au sort sur quatre caractères hexadécimaux :
deux prestataires d'un même test portaient le même nom une fois sur 65 536, et un test
qui cherche le nom de l'un dans l'historique (`in`) échouait à tort — vécu sur la PR
`dev → main` #3197. Ce test tient la règle : des noms deux à deux distincts, aucun
contenu dans un autre.
"""

from __future__ import annotations

from tests.aides_affaire import nom_de_prestataire

#: Plus que ce qu'un test crée de prestataires — assez pour que l'ancien tirage collisionne.
ESSAIS = 2000


def test_aucun_nom_de_prestataire_n_en_contient_un_autre():
    noms = [nom_de_prestataire() for _ in range(ESSAIS)]
    assert len(set(noms)) == ESSAIS, "deux prestataires portent le même nom"
    assert len({len(n) for n in noms}) == 1, "largeur variable : « … 1 » est dans « … 12 »"
