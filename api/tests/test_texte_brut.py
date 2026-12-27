"""`texte_brut` décode TOUTES les entités HTML, en une passe (17/10/2026).

Il ne remplaçait que cinq entités nommées : l'apostrophe que l'éditeur écrit
`&#x27;` restait en clair, et « L&#x27;Art des toits » s'affichait sous le titre
d'une affaire au Suivi des entretiens périodiques — l'aperçu du relevé passe
par lui, comme le PDF et le courriel de relance.

Depuis #4230, une seule fonction retire les balises : les résumés qu'elle rend sont ceux
d'avant, chaque appelant lit en temps linéaire, et `app/` n'en porte aucune autre écriture.
"""

import ast
import re
from html import unescape

import pytest

from app.routers.flux.commun import strip_html
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.utils.conservation_politique import _en_clair
from app.utils.extrait_texte import couper_au_mot
from app.utils.manuel_pdf import titres_ancres
from app.utils.reclassement_tickets import proposer
from app.utils.texte_brut import sans_balises, texte_brut
from app.utils.whatsapp_message import construire_message
from tests.aides_durees import exiger_lineaire
from tests.aides_sources import chaines_du_code, modules_app


@pytest.mark.parametrize(
    "html, attendu",
    [
        ("<p>L&#x27;Art des toits — Entretien</p>", "L'Art des toits — Entretien"),
        ("L&#39;entretien", "L'entretien"),
        ("<p>A&nbsp;&amp;&nbsp;B</p>", "A & B"),
        ("&lt;b&gt; &quot;cité&quot;", '<b> "cité"'),
        ("<p>un</p><p>deux</p>", "un deux"),
        # Une seule passe : un `&` échappé ne se décode pas une seconde fois.
        ("&amp;lt;", "&lt;"),
        ("", ""),
        (None, ""),
        #  Un chevron qui n'ouvre rien est du texte.
        ("a < b <p>c</p>", "a < b c"),
        ("a <> b", "a <> b"),
    ],
)
def test_texte_brut_decode_les_entites(html, attendu):
    assert texte_brut(html) == attendu


def test_assez_s_arrete_a_une_balise_jamais_dedans():
    image = f'<img src="data:image/png;base64,{"A" * 50_000}">'
    assert texte_brut(f"{image}<p>un</p><p>deux</p>", assez=2) == "un"
    assert texte_brut(f"{'<b></b>' * 5_000}un<p>deux</p>", assez=2) == "un"
    assert texte_brut("<p>un</p><p>deux</p>", assez=50) == "un deux"


# ── Les résumés d'avant ──────────────────────────────────────────────────────


def _resume_d_avant(texte: str, longueur: int) -> str:
    clair = unescape(re.sub(r"<[^>]+>", " ", texte))
    return couper_au_mot(re.sub(r"\s+", " ", clair).strip(), longueur)


CONTENUS = [
    *DEFAULT_LEGAL.values(),
    "texte simple, sans balise. " * 40,
    "<ul><li>Porte&nbsp;A</li><li>Porte B &amp; C</li></ul>" * 30,
    '<p>Voir <a href="https://exemple.test/a?x=1&amp;y=2" target="_blank">la page</a>.</p>' * 20,
    f'<p>Avant</p><img src="data:image/png;base64,{"A" * 200_000}"><p>{"après " * 200}</p>',
    f'<img src="data:image/png;base64,{"A" * 200_000}" alt="Hall">',
    f"{'<p><br></p>' * 8_000}enfin un mot",
    f"<p>{'&nbsp;' * 3_000}</p><p>L&#x27;ascenseur est en panne depuis lundi.</p>",
    f"<p>https://exemple.test/{'x' * 900}</p><p>suite</p>",
    "<p>3 &lt; 5 et 7 &gt; 2, &lt;b&gt;lu tel quel&lt;/b&gt;</p>" * 20,
    f"<p>de 3 &lt; 5</p>{'<p>encore un mot</p>' * 200}<p>à 7 &gt; 2</p>",
    "<p></p>",
]


@pytest.mark.parametrize("longueur", [120, 200, 300, 400, 500])
def test_le_resume_reste_celui_d_avant(longueur):
    for contenu in CONTENUS:
        assert strip_html(contenu, longueur) == _resume_d_avant(contenu, longueur), contenu[:80]


def test_un_contenu_absent_n_a_pas_de_resume():
    assert strip_html(None) is None and strip_html("") is None


@pytest.mark.parametrize(
    "html, attendu",
    [
        ("<p>Un <b>mot</b> et <strong class='x'>deux</strong></p>", "Un *mot* et *deux*"),
        ("<i>a</i> <EM>b</EM> <s>c</s> <strike>d</strike> <del>e</del>", "_a_ _b_ ~c~ ~d~ ~e~"),
        ("<b>sur\ndeux lignes</b> puis <b>ouvert", "*sur\ndeux lignes* puis ouvert"),
        ("<b><i>les deux</i></b><br>suite <br/>fin", "*_les deux_*\nsuite \nfin"),
        ("<b></b><b>x</b>", "*x*"),
    ],
)
def test_le_gras_d_un_message_de_groupe(html, attendu):
    message = construire_message("Titre", html, False, None, {})
    assert message.split("\n\n", 1)[1].rsplit("\n\n", 1)[0] == attendu


# ── Le temps ─────────────────────────────────────────────────────────────────

APPELANTS = {
    "texte_brut": texte_brut,
    "résumé du fil": strip_html,
    "message de groupe": lambda t: construire_message("Titre", t, False, None, {}),
    "reclassement": lambda t: proposer("Titre", t, "panne"),
    "sommaire du manuel": lambda t: titres_ancres(f"<main><h2>{t}</h2></main>"),
    "politique lue": _en_clair,
}


@pytest.mark.parametrize("motif", ["<", "<b", "<b ", "<b>", "<i>", "<del>", "</b><b"])
@pytest.mark.parametrize("appelant", APPELANTS)
def test_chaque_appelant_lit_en_temps_lineaire(appelant, motif):
    exiger_lineaire(lambda n: APPELANTS[appelant](motif * n), 10_000)


# ── Le garde-fou : aucune autre écriture ─────────────────────────────────────

#: « Tout ce qui est entre deux chevrons », pas une balise nommée (`<main[^>]*>`).
N_IMPORTE_QUELLE_BALISE = re.compile(r"<\[\^<?>\][*+]")

ADMISES = {
    "utils/texte_brut.py": "la fonction partagée",
    "utils/extrait_texte.py": "ne retire rien : sépare les balises des mots pour couper",
}


def _ecritures(arbre: ast.AST) -> list[str]:
    return [c.value for c in chaines_du_code(arbre) if N_IMPORTE_QUELLE_BALISE.search(c.value)]


@pytest.mark.parametrize(
    "source",
    [
        """re.sub(r"<[^>]+>", " ", texte)""",
        """_BALISES = re.compile(r"<[^>]*>")""",
        """re.sub(rf"{x}|<[^<>]+>", "", texte)""",
    ],
)
def test_le_garde_fou_voit_une_autre_ecriture(source):
    assert _ecritures(ast.parse(source))


def test_le_garde_fou_laisse_une_balise_nommee():
    assert not _ecritures(ast.parse("""re.compile(r"<main[^>]*>(.*?)</main>")"""))


def test_une_seule_ecriture_dans_l_api():
    trouvees = {m.rel for m in modules_app() if _ecritures(m.arbre)}
    assert trouvees == set(ADMISES), (
        "Le texte d'un contenu riche se lit par `utils/texte_brut` (`texte_brut`, "
        f"`sans_balises`). Écart : {trouvees ^ set(ADMISES)}"
    )


def test_seules_les_balises_partent():
    assert sans_balises("<p>a&nbsp;b</p>  c", "") == "a&nbsp;b  c"
