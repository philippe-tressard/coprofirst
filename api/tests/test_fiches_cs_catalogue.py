"""Les textes fixes de la fiche du conseil ont leur anglais (#3780) — un balayage, sans base.

Le PDF de la fiche passe ses textes par une fonction locale (`t`), et « à vérifier » par une
table (`_MANQUES`) : ni l'un ni l'autre n'est un appel littéral à `formuler`, que
`test_messages_api.py` relève. Ce fichier tient le catalogue pour eux. Séparé de
`test_fiches_cs.py` : un module qui lit le source ne reçoit pas de base neuve
(`aides_balayages.est_un_balayage`).
"""

from __future__ import annotations

import ast
import inspect

from app.routers.admin import fiches_lecture, fiches_pdf
from app.utils import etiquettes_compte, messages_api


def test_chaque_texte_fixe_a_son_anglais():
    """Le PDF passe ses textes par une fonction locale (`t`), et « à vérifier » par une
    table : ni l'un ni l'autre n'est un appel littéral à `formuler`, que
    `test_messages_api.py` relève. Ce test tient donc le catalogue pour eux."""
    source = ast.parse(inspect.getsource(fiches_pdf))
    phrases = {
        noeud.args[0].value
        for noeud in ast.walk(source)
        if isinstance(noeud, ast.Call)
        and getattr(noeud.func, "id", None) == "t"
        and noeud.args
        and isinstance(noeud.args[0], ast.Constant)
    }
    assert len(phrases) >= 60, "le relevé ne voit plus les textes du PDF"
    absentes = sorted(phrases - set(messages_api.catalogue("documents").par_phrase))
    assert not absentes, f"textes du PDF sans anglais (section `documents`) : {absentes}"
    du_patrimoine = {*fiches_lecture._MANQUES.values(), "Sans compte"}
    absentes = sorted(du_patrimoine - set(messages_api.catalogue("patrimoine").par_phrase))
    assert not absentes, f"phrases sans anglais (section `patrimoine`) : {absentes}"
    #  Chaque étiquette de compte a sa phrase : une étiquette neuve ne passe pas muette.
    assert set(fiches_lecture._MANQUES) == set(
        etiquettes_compte.etiquettes(
            a_lot=False,
            a_tc=False,
            a_vigik=False,
            a_bail=False,
            types_lots=set(),
            statut="",
            types_tc=(),
            types_vigik=(),
        )
    )
