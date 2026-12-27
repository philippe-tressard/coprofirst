"""Un extrait finit sur un mot et le dit par « … » — une seule coupe (#4173).

⚠️ Ce que le garde-fou lit : une tranche `x[:n]` écrite là où un texte part vers quelqu'un
(`sonner`, `html_riche`…), suivie de « … », ou prise sur `texte_brut(…)` ou à une longueur
d'aperçu. Une tranche rangée d'abord dans une variable au nom neutre lui échappe.
"""

from __future__ import annotations

import ast
import re

import pytest

from app.utils.extrait_texte import couper_au_mot
from app.utils.html_sur import assainir_html
from tests.aides_sources import modules_app

PHRASE = "Pouvez-vous indiquer le détail des charges dans votre logiciel ? Une réponse suffit."


@pytest.mark.parametrize("texte", ["", "court", PHRASE, "<p>déjà <b>riche</b></p>", "  bords  "])
def test_un_texte_qui_tient_ne_change_pas(texte):
    assert couper_au_mot(texte, len(PHRASE)) == texte


def test_rien_a_couper():
    assert couper_au_mot(None, 10) == ""


def test_la_coupe_tombe_a_la_fin_d_un_mot_sans_depasser():
    mots = PHRASE.split()
    for maximum in range(20, len(PHRASE)):
        rendu = couper_au_mot(PHRASE, maximum)
        assert len(rendu) <= maximum and rendu.endswith("…"), rendu
        assert rendu[:-1].split() == mots[: len(rendu[:-1].split())], rendu


def test_le_mot_qui_tient_juste_reste():
    assert couper_au_mot("un deux trois", 8) == "un deux…"
    assert couper_au_mot("un deux trois", 12) == "un deux…"


def test_un_texte_sans_espace_se_coupe_a_la_longueur():
    assert couper_au_mot("x" * 300, 200) == "x" * 199 + "…"


def test_un_mot_demesure_se_coupe_au_lieu_de_vider_l_extrait():
    adresse = "https://exemple.test/" + "x" * 300
    assert couper_au_mot(f"Voir {adresse}", 200) == f"Voir {adresse}"[:199] + "…"
    #  Assez de mots avant lui : il s'en va, comme un autre.
    debut = "mot " * 30
    assert couper_au_mot(debut + adresse, 200) == debut.rstrip() + "…"


@pytest.mark.parametrize("maximum", range(12, 90))
def test_ni_balise_ni_entite_coupee(maximum):
    texte = (
        '<p>Voir <a href="https://exemple.test/une/page">la page</a> de l&#x27;ascenseur.</p>'
        "<p>Merci d&eacute;j&agrave; <strong>beaucoup</strong> &amp; bonne journée à tous.</p>"
    )
    rendu = couper_au_mot(texte, maximum)
    assert len(rendu) <= maximum and rendu.endswith("…"), rendu
    assert rendu.count("<") == rendu.count(">"), rendu
    assert not re.search(r"&#?\w*…", rendu), rendu
    assert assainir_html(rendu).count("…") == 1


def test_un_mot_unique_ne_garde_pas_une_entite_ouverte():
    assert couper_au_mot("abcdef&eacute;ghijkl", 10) == "abcdef…"


def test_une_balise_plus_longue_que_la_place_laisse_lire_son_texte():
    lien = f'<a href="https://exemple.test/{"x" * 300}">Le devis signé</a>'
    assert couper_au_mot(lien, 200) == "Le devis signé"
    assert couper_au_mot(f'<img src="/uploads/{"x" * 300}.png">', 200) == ""


# ── Le garde-fou : aucune coupe nette ailleurs ───────────────────────────────

ENVOIS = {"sonner", "sonner_systeme", "html_riche", "formuler"}
LONGUEUR_D_APERCU = re.compile(r"APERCU|EXTRAIT_MAX")

#: Les coupes qui ne montrent pas un extrait à quelqu'un, avec leur raison.
ADMISES = {
    (
        "utils/conservation_archive.py",
        "p.empreinte[:12]",
    ): "le début d'une empreinte, pas d'un texte",
    ("utils/remontees_bug/contrat.py", "texte[:maximum - 1]"): "la description entière d'un "
    "ticket GitHub, au plafond du contrat entre installations : elle porte du code",
    (
        "utils/synthese_affaire/rassemblement.py",
        "texte_brut(html or '')[:MAX_CARACTERES_ENTREE]",
    ): "l'entrée du modèle, jamais montrée",
    (
        "utils/suivi_affaires/releve.py",
        "texte_brut(ticket.description or '')[:MAX_CARACTERES_DESCRIPTIF]",
    ): "l'entrée du modèle, jamais montrée",
}


def _nom(appel: ast.AST) -> str | None:
    if not isinstance(appel, ast.Call):
        return None
    return getattr(appel.func, "id", None) or getattr(appel.func, "attr", None)


def _tranches(noeud: ast.AST) -> list[ast.Subscript]:
    return [
        n
        for n in ast.walk(noeud)
        if isinstance(n, ast.Subscript)
        and isinstance(n.slice, ast.Slice)
        and n.slice.lower is None
        and n.slice.upper is not None
        and not isinstance(n.slice.upper, ast.UnaryOp)  # `x[:-1]` : tout sauf le dernier
    ]


def _dit_la_suite(noeud: ast.AST) -> bool:
    return (
        isinstance(noeud, ast.Constant)
        and isinstance(noeud.value, str)
        and noeud.value.lstrip().startswith("…")
    )


def coupes_nettes(arbre: ast.AST) -> set[str]:
    trouvees: list[ast.Subscript] = []
    for n in ast.walk(arbre):
        if _nom(n) in ENVOIS:
            trouvees += _tranches(n)
        elif isinstance(n, ast.BinOp) and _dit_la_suite(n.right):
            trouvees += _tranches(n.left)
        elif isinstance(n, ast.JoinedStr):
            for avant, apres in zip(n.values, n.values[1:]):
                if _dit_la_suite(apres):
                    trouvees += _tranches(avant)
    trouvees += [
        t
        for t in _tranches(arbre)
        if _nom(t.value) == "texte_brut" or LONGUEUR_D_APERCU.search(ast.unparse(t.slice.upper))
    ]
    return {ast.unparse(t) for t in trouvees}


@pytest.mark.parametrize(
    "source",
    [
        "sonner(session, corps=t.description[:200])",
        "sonner_systeme(s, 'bug', corps=f'{x} — {motif[:150]}')",
        "html_riche(contenu[:300])",
        "x = texte[:80].rstrip() + '…'",
        "x = f'{texte[:80]}…'",
        "x = texte_brut(html)[:LONGUEUR]",
        "x = (texte or '')[:LONGUEUR_APERCU]",
    ],
)
def test_le_garde_fou_voit_une_coupe_nette(source):
    assert coupes_nettes(ast.parse(source))


def test_une_seule_coupe_dans_l_api():
    trouvees = {
        (m.rel, coupe)
        for m in modules_app()
        if m.rel != "utils/extrait_texte.py"
        for coupe in coupes_nettes(m.arbre)
    }
    assert trouvees == set(ADMISES), (
        "Un extrait se coupe par `utils/extrait_texte.couper_au_mot` ; une exception qui ne "
        f"sert plus se retire. Écart : {trouvees ^ set(ADMISES)}"
    )
