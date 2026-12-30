"""La politique dit qui a une clé ou un matériel de la copropriété, et jusqu'à quand (#4362).

Le texte se sert tel que Philippe l'a accepté, dans les deux langues ; ses durées sont celles que
la purge applique. La migration 0449 le pose dans un texte déjà en base, sous sa forme d'origine
comme sous celle de l'éditeur, une seule fois, et le retire de même.
"""

from __future__ import annotations

import pytest

from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.seed.contenus_legaux_materiel import PASSAGES_MATERIEL
from app.utils.textes_livres import selon_forme_servie
from tests.aides_politique import texte_lu

CLE = "politique_confidentialite"

#: Les changer est la décision de Philippe (ticket #4362).
PHRASES = (
    "Clés et matériel de la copropriété : le conseil syndical note qui a en main une clé ou un "
    "matériel de la copropriété (résident, entreprise ou autre personne), depuis quand et "
    "jusqu'à quand. Pour une personne sans compte, il note sa fonction, son nom et, s'ils sont "
    "donnés, son téléphone et son adresse électronique. Seuls le conseil syndical et "
    "l'administration les lisent. Une personne qui a un compte est prévenue qu'un objet lui est "
    "confié, puis que son retour est dépassé, par une notification qui ne porte que le repère de "
    "l'objet et la date de retour. Aucun nom ni aucune coordonnée ne figure dans ces "
    "notifications ni dans les journaux.",
    "et les détenteurs de badges, de télécommandes, de clés et de matériel de la copropriété.",
    "Clés et matériel de la copropriété : le nom de la personne qui a eu un objet en main est "
    "effacé 12 mois après son retour ou sa perte ; celui de la dernière personne à l'avoir eu, "
    "3 ans après, pour pouvoir retrouver l'objet. Le téléphone et l'adresse électronique d'une "
    "personne sans compte sont effacés dès le retour ou la perte.",
)
PHRASES_EN = (
    "Keys and equipment of the co-owned building: the co-owners' council records who has a key or "
    "a piece of equipment of the co-owned building in hand (resident, company or other person), "
    "since when and until when. For a person without an account, it records their role, their "
    "name and, if given, their telephone and e-mail address. Only the co-owners' council and the "
    "administrators read them. A person with an account is told that an item has been handed over "
    "to them, then that its return is overdue, by a notification that carries only the item's tag "
    "and the return date. No name and no contact detail appears in these notifications or in the "
    "logs.",
    "and the keys and equipment of the co-owned building.",
    "Keys and equipment of the co-owned building: the name of the person who had an item in hand "
    "is deleted 12 months after its return or its loss; the name of the last person who had it, "
    "3 years after, so that the item can be traced. The telephone and e-mail address of a person "
    "without an account are deleted as soon as the item is returned or lost.",
)


@pytest.mark.parametrize(
    ("servi", "phrases"),
    [(DEFAULT_LEGAL[CLE], PHRASES), (DEFAULT_LEGAL_EN[CLE], PHRASES_EN)],
    ids=["fr", "en"],
)
def test_le_texte_accepte_est_servi_une_fois(servi, phrases):
    lu = texte_lu(servi)
    assert [lu.count(p) for p in phrases] == [1, 1, 1]


@pytest.mark.parametrize("espace", ["\xa0", "&nbsp;"], ids=["gabarit", "éditeur"])
def test_la_migration_pose_chaque_passage_une_fois_et_le_retire(espace):
    """Le texte servi est refait SANS ce lot, sous ses deux formes ; la migration y est rejouée."""
    apres = "".join(DEFAULT_LEGAL[CLE])
    for avant, neuf in PASSAGES_MATERIEL:
        assert apres.count(neuf) == 1
        apres = apres.replace(neuf, avant)
    if espace == "&nbsp;":
        apres = selon_forme_servie("&nbsp;", apres.replace("\xa0", "&nbsp;"))
        apres = apres.replace("<li>", "<li><p>").replace("</li>", "</p></li>")
    for avant, neuf in PASSAGES_MATERIEL:
        a, n = selon_forme_servie(apres, avant), selon_forme_servie(apres, neuf)
        assert apres.count(a) == 1, "l'ancre que la 0449 cherche"
        apres = apres.replace(a, n)
    lu = texte_lu(apres.replace("&nbsp;", " "))
    assert [lu.count(p) for p in PHRASES] == [1, 1, 1]
