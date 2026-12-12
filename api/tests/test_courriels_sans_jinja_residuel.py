"""Aucun courriel du produit ne laisse un morceau de Jinja dans ce qu'il envoie (#3324).

Le courriel de validation d'un point CS / Syndic affichait « }} » après chaque titre
d'affaire : dans le seed, une f-string coupée en deux (`default(` d'un côté, `) }}}}` de
l'autre, hors f-string) écrivait `{{ a.marque | default() }}}}`. Jinja rendait la marque,
puis les deux accolades en trop, telles quelles. La traduction anglaise recopiait la même
forme. Aucun contrôle ne l'a vu, pour deux raisons :

- les contrôles de forme (`test_courriels_anglais`, `test_email_templates`) lisent les
  VARIABLES et le squelette : `}}` hors balise n'est ni l'un ni l'autre ;
- `test_l_anglais_se_rend` rend chaque modèle sans contexte : la boucle
  `{% for a in affaires %}` ne tournait pas, et la ligne fautive n'était jamais rendue.

Ce fichier tient donc deux lectures, complémentaires :

1. **le rendu** — chaque modèle, français (`EMAIL_TEMPLATES`) et anglais (`MODELES_EN`),
   passe par le moteur réel (`utils/email/rendu._render`) avec un contexte d'exemple où
   toute variable est VRAIE, se parcourt et rend une valeur sans accolade : chaque
   boucle tourne et chaque `{% if %}` entre. Le gabarit commun (`_wrap_email`) reste hors du
   rendu : son CSS n'est pas un texte de modèle ;
2. **le texte brut** — les branches `{% else %}` ne se rendent pas avec un contexte vrai :
   le lexique de Jinja relit chaque morceau de TEXTE du modèle, et y refuse `{{`, `}}`, `{%`.
"""

from __future__ import annotations

import pytest
from jinja2 import BaseLoader
from jinja2.sandbox import SandboxedEnvironment

from app.seed.emails import EMAIL_TEMPLATES
from app.seed.emails.en import MODELES_EN
from app.utils.email.rendu import _render
from app.utils.email.variables import VARIABLES_DU_GABARIT, variables_de

#: Ce qui ne doit jamais rester dans un courriel rendu : un morceau de syntaxe Jinja.
RESIDUS = ("{{", "}}", "{%", "%}", "{#", "#}")

FRANCAIS = {code: (sujet, corps) for code, _libelle, sujet, corps, _d in EMAIL_TEMPLATES}
MODELES = [(f"fr:{code}", *champs) for code, champs in sorted(FRANCAIS.items())] + [
    (f"en:{code}", *champs) for code, champs in sorted(MODELES_EN.items())
]


class Exemple:
    """Une valeur d'exemple qui ouvre chaque branche : vraie, plus grande que tout nombre
    (`historique | length > 1`, `item.relance_count > 0`), parcourue en deux éléments, et
    dont tout attribut, toute clé, tout appel rend une autre valeur d'exemple. Sa forme
    écrite est un mot sans accolade : une accolade dans le rendu vient du modèle, jamais
    d'elle."""

    def __getattr__(self, nom: str):
        if nom.startswith("__"):  # `__html__` et les autres protocoles : absents
            raise AttributeError(nom)
        return Exemple()

    def __getitem__(self, _cle):
        return Exemple()

    def __call__(self, *_args, **_kwargs):
        return Exemple()

    def __iter__(self):
        return iter([Exemple(), Exemple()])

    def __len__(self) -> int:
        return 2

    def __gt__(self, _autre) -> bool:
        return True

    __ge__ = __lt__ = __le__ = __gt__  # toute comparaison ouvre sa branche

    def __int__(self) -> int:  # `| int`, `| round`
        return 2

    __float__ = __int__

    def __add__(self, _autre):  # `item.relance_count + 1`
        return Exemple()

    __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __add__

    def __bool__(self) -> bool:
        return True

    def __str__(self) -> str:
        return "exemple"


def _contexte(sujet: str, corps: str) -> dict:
    return {nom: Exemple() for nom in variables_de(sujet, corps) | VARIABLES_DU_GABARIT}


def _residus(texte: str) -> list[str]:
    return [r for r in RESIDUS if r in texte]


def test_la_portee_voit_les_modeles():
    """Cas zéro : une liste vide rendrait chaque test ci-dessous vert sans rien lire."""
    assert len(FRANCAIS) >= 38, "la portée ne voit plus les modèles français"
    assert set(MODELES_EN) == set(FRANCAIS)


@pytest.mark.parametrize("nom,sujet,corps", MODELES, ids=[m[0] for m in MODELES])
def test_le_courriel_rendu_ne_garde_aucun_jinja(nom, sujet, corps):
    contexte = _contexte(sujet, corps)
    objet = _render(sujet, contexte, html=False)
    rendu = _render(corps, contexte, html=True)
    assert "exemple" in objet + rendu or not contexte, f"{nom} : le contexte n'a rien rendu"
    for champ, texte in (("l'objet", objet), ("le corps", rendu)):
        assert not _residus(texte), (
            f"{nom} : {champ} rendu garde {_residus(texte)} — une accolade ou une balise "
            "Jinja que le moteur n'a pas lue (souvent une f-string mal coupée dans le seed)."
        )


@pytest.mark.parametrize("nom,sujet,corps", MODELES, ids=[m[0] for m in MODELES])
def test_le_texte_du_modele_ne_porte_aucun_jinja_orphelin(nom, sujet, corps):
    env = SandboxedEnvironment(loader=BaseLoader())
    for champ, texte in (("l'objet", sujet), ("le corps", corps)):
        orphelins = [
            valeur
            for _ligne, jeton, valeur in env.lex(texte)
            if jeton == "data" and _residus(valeur)
        ]
        assert not orphelins, f"{nom} : {champ} porte du Jinja hors balise : {orphelins}"


def test_le_controle_refuse_le_defaut_de_3324():
    """Le contrôle lui-même : la forme fautive est refusée par les deux lectures."""
    fautif = "{% for a in affaires %}<p>{{ a.titre }}{{ a.marque | default() }}}}</p>{% endfor %}"
    assert _residus(_render(fautif, _contexte("", fautif), html=True)) == ["}}"]
    env = SandboxedEnvironment(loader=BaseLoader())
    assert any(j == "data" and "}}" in v for _l, j, v in env.lex(fautif))
