"""Le code de `app/` ne se recopie pas d'un module à l'autre (#2949, `standards/02` §1 ter).

Deux relevés sur l'AST, à côté des clones exacts de jscpd (`scripts/ci/clones_python.py`,
cinquante jetons au moins), qui ne voient ni une fonction RENOMMÉE ni un message court :

1. **Une phrase écrite dans deux modules** — une chaîne littérale de plus de vingt-cinq
   caractères qui porte une espace (une phrase, pas un nom) — est une notion recopiée,
   sauf HOMONYMIE déclarée ci-dessous avec sa raison. Une chaîne SANS espace est un nom
   (clé de réglage, code de gabarit, geste du journal, route, type MIME, adresse) : elle
   désigne une entrée de son registre, que ce registre tient (`test_reglages_*`,
   `test_email_templates`, `test_journal_securite`…). Les messages rassemblés ont leur
   porte dans `test_messages_source_unique.py`.
2. **Deux fonctions au corps identique** (`aides_empreintes.empreinte_normalisee` :
   docstrings retirées, NOMS LOCAUX renommés — paramètres, variables) — l'une appelle
   l'autre. Depuis #3435 : deux fonctions d'un MÊME module comptent aussi, et une
   fonction courte compte dès `NOEUDS_MIN` nœuds d'AST, même sous trois instructions.
   L'ancienne mesure (texte exact, trois instructions, entre modules) laissait passer
   onze groupes renommés et trois groupes d'une ligne. Les jumeaux VOULUS se déclarent
   dans `COPIES_ADMISES`, avec leur raison.

Le relevé de l'audit du 23/11/2026 comptait 65 phrases à v3.122.2 ; #3063 en a rassemblé
une partie, la v3.125.0 en comptait 52 (noms compris), et ce lot 40 — dont 13 phrases, toutes
déclarées ci-dessous. Une déclaration qui ne se répète plus échoue : elle ne survit pas à
son objet.
"""

from __future__ import annotations

import ast
import collections
import re

import pathlib

from tests.aides_empreintes import empreinte_normalisee, taille
from tests.aides_sources import Module, chaines_du_code, modules_app

LONGUEUR_MIN = 25
INSTRUCTIONS_MIN = 3
#: Sous trois instructions, une fonction compte dès ce nombre de nœuds d'AST : `return x` n'est
#: pas une notion, un `try` / `except` qui choisit un repli en est une (#3435).
NOEUDS_MIN = 15

#: Même texte, autre règle — ou mise en forme qui n'est pas une règle. Chaque entrée dit
#: pourquoi elle reste écrite à deux endroits. Liste qui ne fait que BAISSER.
HOMONYMES = {
    "Dernière sauvegarde réussie il y a ": (
        "deux règles : un retard en JOURS au registre des installations (`registre/alertes`), "
        "au-delà de 25 HEURES sur le nœud (`health_monitor`)"
    ),
    "</strong> vient d'emménager": (
        "deux rendus d'un fait (`standards/11` §14) : l'annonce de hall (lieu et succession) "
        "et la fiche de l'affaire de l'arrivant (démarches)"
    ),
    '<!DOCTYPE html>\n<html lang="': (
        "l'ouverture d'un document HTML dans la langue du lecteur : un courriel "
        "(`email/gabarit`), la fiche arrivant (#3338) et le PDF du manuel (#3339), "
        "trois documents sans rien de commun"
    ),
    "<h2>Propriété intellectuelle</h2>": (
        "le même intitulé dans deux textes légaux différents : la démo et la copropriété"
    ),
    #  Mise en forme des gabarits de courriel du seed — du style, pas une règle. Les
    #  rassembler dans `seed/emails/fragments.py` est une dette (le texte livré en base ne
    #  change pas) : chaque entrée qui part fait baisser la liste.
    '<p style="margin:0 0 4px;font-size:13px;color:': "mise en forme des gabarits de courriel",
    '<p style="margin:0;font-size:13px;color:': "mise en forme des gabarits de courriel",
    '<p style="margin:0 0 20px;font-size:13px;color:': "mise en forme des gabarits de courriel",
    ';border-radius:8px;overflow:hidden"><tr><td style="background:': (
        "mise en forme des gabarits de courriel"
    ),
    '<p style="margin:0 0 8px;font-weight:700;font-size:16px;color:': (
        "mise en forme des gabarits de courriel"
    ),
    '<p style="margin:0;font-size:14px;color:': "mise en forme des gabarits de courriel",
    '<p style="margin:0 0 16px">': "mise en forme des gabarits de courriel",
    "{% if is_commentaire %}💬 Nouveau commentaire{% else %}": (
        "mise en forme des gabarits de courriel (le sujet commun aux deux familles d'affaires)"
    ),
}

#: La traduction d'un module et son original partagent leur squelette HTML et Jinja : ce
#: n'est pas une notion recopiée, c'est le même rendu dans une autre langue, et
#: `test_courriels_anglais.py` exige que ce squelette reste IDENTIQUE (#3298). Une phrase
#: relevée seulement entre un module et son miroir n'est donc pas une copie ; ailleurs, elle
#: le reste. Le miroir qui ne filtre plus rien échoue (`test_les_miroirs_servent`).
MIROIRS = {"seed/emails/en/": "seed/emails/"}


def sans_miroir(lieu: str) -> str:
    """« seed/emails/en/tickets.py:12 » → « seed/emails/tickets.py:12 ». PURE."""
    for traduction, original in MIROIRS.items():
        if lieu.startswith(traduction):
            return original + lieu[len(traduction) :]
    return lieu


def hors_miroirs(recopiees: dict[str, set[str]]) -> dict[str, set[str]]:
    """Les phrases encore écrites dans deux modules une fois chaque traduction ramenée à son
    original. PURE."""
    return {
        texte: lieux
        for texte, lieux in recopiees.items()
        if len({sans_miroir(lieu).rsplit(":", 1)[0] for lieu in lieux}) >= 2
    }


#: Les mots qu'une traduction garde tels quels, parce que les deux langues les écrivent pareil.
MOTS_DES_DEUX_LANGUES = {"URGENT"}


def prose(texte: str) -> list[str]:
    """Les mots qu'un destinataire LIT dans un fragment de gabarit — sans Jinja, balises
    (même coupées), attributs, déclarations CSS ni chemins d'URL. PURE."""
    texte = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", " ", texte)
    #  Un fragment coupé au milieu d'une balise commence par sa fin (`;color:#fff">`) :
    #  ce début ne se retire que s'il ne porte aucune espace, donc aucune phrase.
    texte = re.sub(r"<[^<>]*>?|^[^<>\s]*>", " ", texte)
    texte = re.sub(r'[\w-]+\s*=\s*"[^"]*"?', " ", texte)
    texte = re.sub(r'[\w-]+\s*:\s*[^;"<>]*|/[\w/-]+', " ", texte)
    return [m for m in re.findall(r"[A-Za-zÀ-ÿ]{3,}", texte) if m not in MOTS_DES_DEUX_LANGUES]


#: Jumeaux VOULUS — même texte, objet différent —, chacun avec sa raison (#3435). Une entrée
#: qui ne désigne plus un groupe relevé échoue.
COPIES_ADMISES: dict[frozenset[str], str] = {
    frozenset({"routers/annonces.py:_reponses_for", "routers/idees.py:_reponses_for"}): (
        "la règle vit dans `reponses_de` ; le corps lit la `RUBRIQUE` de SON module "
        "(annonces, idées) : même texte, deux rubriques"
    ),
    frozenset(
        {
            "utils/acces_constats.py:ecart_de_badge",
            "utils/acces_constats_telecommandes.py:ecart_de_telecommande",
        }
    ): (
        "la règle vit dans `phrase_de_l_ecart` ; chaque corps lit la table `_ECARTS` de SON "
        "module (badges, télécommandes) : même texte, deux tables (#3780)"
    ),
    frozenset({"utils/mes_batiments.py:invalider_cache", "utils/statuts_lus.py:invalider_cache"}): (
        "chacun vide le cache de SON module (`_cache()`), deux mémoires distinctes"
    ),
    frozenset({"utils/consignes_anglais.py:rendu", "utils/consignes_arrivant.py:rendu"}): (
        "la règle vit dans `rendu_de` ; deux classes (la version française, sa traduction "
        "validée) la servent par la même méthode"
    ),
    frozenset(
        {"utils/visibility/objets.py:annonce_visible", "utils/visibility/objets.py:idee_visible"}
    ): (
        "la règle vit dans `cible_visible` ; chaque prédicat NOMME la décision de sa rubrique et "
        "garde la place d'une divergence future (commentaire du module)"
    ),
}


def est_une_phrase(texte: str) -> bool:
    """Une chaîne qui compte : assez longue, et qui porte une espace — un nom n'en porte pas."""
    propre = texte.strip()
    return len(propre) > LONGUEUR_MIN and " " in propre


def phrases_recopiees(modules) -> dict[str, set[str]]:
    """Chaque phrase écrite dans au moins deux modules → les `module:ligne`. PURE."""
    vues: dict[str, set[str]] = collections.defaultdict(set)
    for m in modules:
        for noeud in chaines_du_code(m.arbre):
            if est_une_phrase(noeud.value):
                vues[noeud.value].add(f"{m.rel}:{noeud.lineno}")
    return {
        texte: lieux
        for texte, lieux in vues.items()
        if len({lieu.rsplit(":", 1)[0] for lieu in lieux}) >= 2
    }


def compte(noeud: ast.AST) -> bool:
    """Une fonction assez grande pour porter une notion. PURE."""
    return taille(noeud) >= INSTRUCTIONS_MIN or sum(1 for _ in ast.walk(noeud)) >= NOEUDS_MIN


def fonctions_recopiees(modules) -> list[frozenset[str]]:
    """Les groupes de fonctions (`module:nom`) au corps identique, aux noms locaux près —
    dans deux modules ou dans le même. PURE."""
    par_corps: dict[str, set[str]] = collections.defaultdict(set)
    for m in modules:
        for noeud in ast.walk(m.arbre):
            if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef)) and compte(noeud):
                par_corps[empreinte_normalisee(noeud)].add(f"{m.rel}:{noeud.name}")
    return [frozenset(groupe) for groupe in par_corps.values() if len(groupe) >= 2]


def _Faux(rel: str, source: str) -> Module:
    return Module(pathlib.Path(rel), rel, source)


def test_le_releve_sait_REFUSER_et_laisse_les_noms():
    phrase = "Cette phrase dit une règle, et elle est recopiée"
    corps = "    x = 1\n    y = x + 1\n    return y\n"
    a = _Faux(
        "a.py", f'MSG = "{phrase}"\nCLE = "une_cle_de_reglage_assez_longue_ici"\ndef f():\n{corps}'
    )
    b = _Faux(
        "b.py",
        f'def g():\n    raise ValueError("{phrase}")\n'
        f'CLE = "une_cle_de_reglage_assez_longue_ici"\ndef h():\n{corps}',
    )
    assert set(phrases_recopiees([a, b])) == {phrase}  # le nom sans espace n'est pas relevé
    assert fonctions_recopiees([a, b]) == [frozenset({"a.py:f", "b.py:h"})]
    #  Renommée, courte, ou dans le même module : toujours une copie (#3435).
    repli = "    try:\n        return T({0})\n    except ValueError:\n        return T.defaut\n"
    d = _Faux("d.py", f"def u(s):\n{repli.format('s')}\ndef v(valeur):\n{repli.format('valeur')}")
    assert fonctions_recopiees([d]) == [frozenset({"d.py:u", "d.py:v"})]
    #  `return x + 1` ne porte pas de notion : sous le seuil, il n'est pas relevé.
    e = _Faux("e.py", "def p(x):\n    return x + 1\ndef q(y):\n    return y + 1\n")
    assert fonctions_recopiees([e]) == []
    #  Une docstring raconte : elle peut citer la phrase sans la recopier.
    c = _Faux("c.py", f'def k():\n    """{phrase}"""\n')
    assert phrases_recopiees([a, c]) == {}


def test_aucune_phrase_recopiee_hors_homonymie_declaree():
    recopiees = hors_miroirs(phrases_recopiees(modules_app(minimum=100)))
    neuves = {t: sorted(lieux) for t, lieux in recopiees.items() if t not in HOMONYMES}
    assert not neuves, (
        "Phrase écrite dans plusieurs modules — si c'est la même règle, une constante dans le "
        "module de la notion (et sa porte dans `test_messages_source_unique.py`) ; sinon une "
        "HOMONYMIE déclarée avec sa raison :\n"
        + "\n".join(f"  « {t[:80]} » : {', '.join(lieux)}" for t, lieux in neuves.items())
    )
    perimees = sorted(set(HOMONYMES) - set(recopiees))
    assert not perimees, f"homonymie déclarée qui ne se répète plus — la retirer : {perimees}"


def test_les_miroirs_servent():
    """Un miroir déclaré filtre au moins une phrase ; une copie hors miroir reste vue."""
    recopiees = phrases_recopiees(modules_app(minimum=100))
    for traduction in MIROIRS:
        filtrees = {
            t
            for t, lieux in recopiees.items()
            if t not in hors_miroirs(recopiees) and any(x.startswith(traduction) for x in lieux)
        }
        assert filtrees, f"miroir {traduction} déclaré qui ne filtre plus rien — le retirer"
        #  Une phrase NON traduite est identique à son original, donc filtrée : le miroir
        #  n'excuse que le squelette, jamais un texte que le destinataire lit.
        lues = {t[:80]: mots for t in filtrees if (mots := prose(t))}
        assert not lues, f"texte resté dans la langue d'origine sous {traduction} : {lues}"
    phrase = "Cette phrase dit une règle, et elle est recopiée"
    a = _Faux("seed/emails/en/a.py", f'MSG = "{phrase}"\n')
    b = _Faux("seed/emails/a.py", f'MSG = "{phrase}"\n')
    c = _Faux("routers/c.py", f'MSG = "{phrase}"\n')
    assert hors_miroirs(phrases_recopiees([a, b])) == {}
    assert prose('<p style="margin:0">{{ x }}</p>') == []
    assert prose('<p style="margin:0">Bonjour {{ x }},</p>') == ["Bonjour"]
    assert prose('Bonjour madame">{{ x }}</p>') == ["Bonjour", "madame"]
    assert set(hors_miroirs(phrases_recopiees([a, c]))) == {phrase}


def test_aucune_fonction_recopiee_d_un_module_a_l_autre():
    groupes = fonctions_recopiees(modules_app(minimum=100))
    neufs = [sorted(g) for g in groupes if g not in COPIES_ADMISES]
    assert not neufs, (
        "Fonction(s) au corps identique, aux noms locaux près, dans `app/` — l'une appelle "
        "l'autre, ou le jumeau voulu se déclare dans COPIES_ADMISES avec sa raison :\n"
        + "\n".join(f"  • {', '.join(g)}" for g in neufs)
    )
    perimees = [sorted(g) for g in COPIES_ADMISES if g not in groupes]
    assert not perimees, f"copie admise qui n'existe plus — la retirer : {perimees}"
