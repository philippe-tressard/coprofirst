"""Ce qu'un badge OUVRE, et comment on le devine quand personne ne l'a dit.

## La règle (14/09/2026, #953 ; élargie le 18/12/2026 : le ou les bâtiments)

> « par défaut le bâtiment du logement possédé ; exceptionnellement certains
>   badges ont accès à tous les bâtiments »
>
> puis : « si le vigik est résolu à un propriétaire, alors étends-le, sauf s'il
>   possède plusieurs appartements »

## Pourquoi une fonction PURE

La même décision se prend à trois moments — la migration de reprise, la création
d'un badge par le conseil syndical, et la résolution d'une ligne d'import. Écrite
trois fois, elle divergerait au premier ajustement : c'est exactement ce qui est
arrivé au `lot_id` de la télécommande, recopié d'un côté et pas de l'autre
(corrigé en v1.36.8).

Isolée ici, elle s'éprouve sans base ni session — le motif que `standards/04` §11
impose aux décisions d'infra, appliqué à une règle métier.

⚠️ La migration 0190 en porte l'équivalent **en SQL**, et ne peut pas appeler
cette fonction : une migration ne doit pas importer le code de l'application, qui
change alors qu'elle non. Les deux écritures sont donc assumées, et
`test_acces_perimetre.py` vérifie qu'elles décrivent le même comportement sur les
mêmes cas.
"""

from __future__ import annotations

from typing import Iterable, Optional

from app.utils.perimetres import perimetre_du_batiment

#: Le préfixe d'un code de périmètre de bâtiment — la convention du seed.
#:
#: ⚠️ Il est écrit ici parce qu'on CONSTRUIT un code, pas parce qu'on en
#: reconnaît un : `perimetreDuBatiment` (front) interroge l'arbre pour lire, et
#: c'est la bonne façon de lire. Écrire demande une convention, et elle est
#: celle du seed.
PREFIXE_BATIMENT = "bat:"


def code_batiment(batiment_id: int) -> str:
    """Le code de périmètre d'un bâtiment — celui de l'ARBRE, sinon la convention.

    🔴 L'arbre d'abord (14/09/2026). La première version fabriquait toujours
    `bat:3`, et cela tenait tant que personne ne comparait ce code à l'arbre. Ce
    n'est plus vrai : depuis que la liste des accès autorisés est calculée sur
    les nœuds réels (`utils/acces_choix`), un code fabriqué qui ne serait pas
    celui du nœud se ferait refuser par la validation — la déduction et la
    restriction se contrediraient sur le même badge.

    ⚠️ Le repli sur la convention du seed reste, et il sert : sur un arbre vide —
    un test unitaire, une base neuve — il n'y a rien à lire, et rendre `None`
    ferait échouer une déduction qui est par ailleurs juste.
    """
    noeud = perimetre_du_batiment(batiment_id)
    return noeud.code if noeud else f"{PREFIXE_BATIMENT}{batiment_id}"


def acces_deduit(batiments: Iterable[Optional[int]]) -> Optional[list[str]]:
    """L'accès déduit des bâtiments où la personne a des lots — le ou les bâtiments.

    >>> acces_deduit([2])
    ['bat:2']
    >>> acces_deduit([2, 2, 2])
    ['bat:2']
    >>> acces_deduit([3, 2, 3])
    ['bat:3', 'bat:2']
    >>> acces_deduit([]) is None
    True
    >>> acces_deduit([None]) is None
    True
    >>> acces_deduit([2, None])
    ['bat:2']

    🔴 **Le ou les bâtiments des lots possédés** (règle de la copropriété du 18/12/2026,
    qui remplace « deux bâtiments rendent *on ne sait pas* » de #953) : le propriétaire
    d'un logement au bâtiment 1 et d'un autre au bâtiment 2 reçoit les deux. C'est aussi
    ce que le constat exige (`acces_constats`, « manque ») : la déduction et le constat
    disaient deux choses sur le même badge.

    Dans l'ordre d'arrivée, chacun une fois ; `completer_acces` les range ensuite dans
    l'ordre de l'arbre.

    ⚠️ Les lots **sans bâtiment** (une place de parking) sont ignorés : ils ne disent
    rien du bâtiment. Sans aucun bâtiment, **`None`** — *« on ne sait pas »* (#953) :
    une case vide se remarque, une porte posée au hasard non.
    """
    codes: list[str] = []
    for b in batiments:
        if b is not None and (code := code_batiment(b)) not in codes:
            codes.append(code)
    return codes or None
