"""Les traductions des textes légaux : servies seulement relues par un juriste (#3303).

## La décision

Philippe, 09/12/2026 (#3291) : la version française fait foi, et l'interface anglaise le
dit ; les traductions des textes juridiques sont relues par un juriste avant
publication, et d'ici là ces textes restent servis en français. Ce qu'une copropriété
réécrit reste dans la langue où elle l'a écrit.

## La porte

Une traduction du GABARIT (`seed/contenus_legaux_en`) n'est servie que si elle est
inscrite dans `TRADUCTIONS_RELUES` avec deux empreintes — celle du français qu'elle
traduit et la sienne —, et que les deux valent encore. Toute retouche de l'un ou de
l'autre la referme d'elle-même : l'anglais ne dit jamais autre chose que le français qui
fait foi. Elle vit dans le code, et non en base : la relecture porte sur le texte du
produit, le même pour toutes les copropriétés.

Et la copropriété dont le texte n'est plus celui du gabarit — réécrit en base — garde
son français : aucune traduction du gabarit ne le remplace (la référence, dont les
textes sont écrits à la main, est dans ce cas).

## Le geste qui ouvre

Un juriste relit `DEFAULT_LEGAL_EN` face à `DEFAULT_LEGAL` ; Philippe le confirme ;
alors seulement on inscrit la ligne que donne

    python -m app.utils.textes_legaux.traductions

et on retire le test qui tient la porte fermée (`test_textes_legaux_langues.py`).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.textes_legaux.empreinte import empreinte

#: La langue qui fait foi : celle où les textes sont écrits.
LANGUE_QUI_FAIT_FOI = LANGUE_PAR_DEFAUT

#: Le gabarit du produit, par langue.
GABARITS: dict[str, dict[str, str]] = {LANGUE_QUI_FAIT_FOI: DEFAULT_LEGAL, "en": DEFAULT_LEGAL_EN}


@dataclass(frozen=True)
class TraductionRelue:
    #: L'empreinte du texte français relu avec elle.
    source: str
    #: L'empreinte de la traduction relue.
    traduction: str
    #: Le jour de la relecture par le juriste (AAAA-MM-JJ).
    le: str


#: Les traductions relues, par (clé, langue). VIDE : aucune n'est publiée (#3303).
TRADUCTIONS_RELUES: dict[tuple[str, str], TraductionRelue] = {}


def traduction_publiee(cle: str, langue: str, source_francaise: str) -> str | None:
    """La traduction à servir de ce texte dans cette langue, ou `None` : le français.

    `source_francaise` est le texte source que la copropriété sert aujourd'hui : s'il
    n'est plus celui du gabarit, la copropriété l'a réécrit, et il reste dans sa langue.
    """
    if langue == LANGUE_QUI_FAIT_FOI:
        return None
    gabarit_fr = GABARITS[LANGUE_QUI_FAIT_FOI][cle]
    traduction = GABARITS.get(langue, {}).get(cle)
    relue = TRADUCTIONS_RELUES.get((cle, langue))
    if traduction is None or relue is None or source_francaise != gabarit_fr:
        return None
    if (relue.source, relue.traduction) != (empreinte(gabarit_fr), empreinte(traduction)):
        return None
    return traduction


def lignes_a_inscrire(le: str) -> list[str]:
    """Les lignes de `TRADUCTIONS_RELUES` pour les traductions telles qu'elles sont."""
    return [
        f'    ("{cle}", "{langue}"): TraductionRelue(\n'
        f'        source="{empreinte(GABARITS[LANGUE_QUI_FAIT_FOI][cle])}",\n'
        f'        traduction="{empreinte(texte)}",\n'
        f'        le="{le}",\n'
        "    ),"
        for langue, textes in GABARITS.items()
        if langue != LANGUE_QUI_FAIT_FOI
        for cle, texte in textes.items()
    ]


if __name__ == "__main__":  # pragma: no cover — le geste de Philippe, au poste
    from app.utils import horloge

    print("\n".join(lignes_a_inscrire(horloge.aujourd_hui().isoformat())))
