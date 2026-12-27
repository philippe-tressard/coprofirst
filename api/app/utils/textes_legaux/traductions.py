"""Les traductions des textes légaux : servies seulement relues (#3303).

## La décision

Philippe, 09/12/2026 (#3291) : la version française fait foi, et l'interface anglaise le
dit ; une traduction est relue avant publication, et d'ici là ces textes restent servis en
français. Ce qu'une copropriété réécrit reste dans la langue où elle l'a écrit.

La relecture était celle d'un juriste ; elle ne l'est plus depuis le 26/12/2026 (Philippe,
#3303). Elle se fait deux fois, séparément, face au français, puis Philippe accepte le
texte. La traduction se dit de COURTOISIE, et n'est **jamais** dite relue par un juriste.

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

`DEFAULT_LEGAL_EN` est relu deux fois, séparément, face à `DEFAULT_LEGAL` ; Philippe
accepte le texte ; alors seulement on inscrit les lignes que rend `lignes_a_inscrire("AAAA-MM-JJ")`, le
jour de l'accord — une fonction pure, sans base ni configuration :

    from app.utils.textes_legaux.traductions import lignes_a_inscrire
    print("\\n".join(lignes_a_inscrire("AAAA-MM-JJ")))

Un français retouché ensuite rend sa ligne caduque : `test_textes_legaux_langues.py` échoue
jusqu'à ce que la traduction retouchée soit acceptée à son tour, ou la ligne retirée —
l'interface anglaise relit alors le français, et le dit.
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
    #: Le jour où Philippe a accepté le texte relu (AAAA-MM-JJ).
    le: str


#: Les traductions relues, par (clé, langue), au jour où Philippe a accepté le texte (#3303).
TRADUCTIONS_RELUES: dict[tuple[str, str], TraductionRelue] = {
    ("mentions_legales", "en"): TraductionRelue(
        source="d4259dd24182d10cbb3fa51610cbdfc104cf20228cd8d639f60e3e82b1c7d61e",
        traduction="0a8fdb782120e99519f3666b973f4c6ecd341ad2612102f6997107511144a09f",
        le="2026-12-26",
    ),
    ("politique_confidentialite", "en"): TraductionRelue(
        source="319bde43dd69238a43be1258fa1ff651eb2a642e17e0bc22193c5b40cb28d208",
        traduction="87658e86541ed8bd22efc54010cd768e0c4e9f63c1c536a51848ebb9a33d84d6",
        le="2026-12-27",
    ),
}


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
