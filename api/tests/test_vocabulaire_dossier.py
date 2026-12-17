"""L'API dit « dossier », plus « affaire » (#3643, 16/12/2026).

Philippe a tranché le 16/12/2026 : « affaire » portait des sens parasites (une affaire
commerciale, judiciaire, une bonne affaire) ; l'écran, les courriels, les cloches, les
PDF et les messages de l'API disent « dossier ». Le front a son garde-fou
(`front/scripts/check-vocabulaire-ecran.mjs`) ; celui-ci tient l'API :

- toute chaîne du code de `api/app` — hors docstrings et commentaires, qui parlent du
  code et gardent le nom des modules (`suivi_affaires`, `nature_affaire`) ;
- les phrases françaises du catalogue `utils/messages_api.json` (`fr`, et les clés de
  `textes`, qui SONT des phrases françaises).

Un identifiant (`"affaire"`, `"affaires_liees"`) n'est pas un mot affiché : il passe.
Ce qui garde le mot exprès se déclare dans `EXCEPTIONS`, avec sa raison ; une
exception qui ne sert plus fait échouer le test.

L'historique déjà écrit (cloches, synthèses, journaux) garde « affaire » : ce test ne
lit que le code et le catalogue. Un texte livré en base (modèle de courriel, FAQ,
politique de confidentialité, prompt) se corrige par migration (0363).
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from tests.conftest import fichiers_versionnes

RACINE_API = Path(__file__).resolve().parents[1]

#: Le mot, tel qu'une phrase l'écrit — pas dans un identifiant, une adresse ou un chemin
#: (`affaire@`, `/suivi-affaires`, `.affaire-table`, `affaires-…zip`).
MOT = re.compile(r"(?<![\w.{/@-])[Aa]ffaires?(?![\w@-])")

#: Une chaîne qui n'est qu'un identifiant : une clé, un nom de champ, un code.
IDENTIFIANT = re.compile(r"^[a-z_]*affaires?[a-z_]*$")

#: (fichier relatif à `api/`, extrait de la chaîne) → raison.
EXCEPTIONS: dict[tuple[str, str], str] = {
    ("app/contrat/retraits.py", "GET /prestataires/affaires-a-noter"): (
        "l'annonce d'une route RETIRÉE, figée telle que les apps l'ont lue"
    ),
    ("app/utils/courriel_entrant.py", "(?:dossier|affaire|ticket|case)"): (
        "les courriels partis avant le 16/12/2026 disent « Affaire #TK-… » : on y répond encore"
    ),
    ("app/utils/courriel_fil.py", "(?:dossier|affaire|ticket)"): (
        "le repère écrit par le conseil peut garder l'ancien mot"
    ),
    ("app/utils/courriel_a_classer.py", "notre affaire dossier"): (
        "mots vides du rapprochement : l'ancien mot ne rapproche pas plus deux titres"
    ),
    ("app/seed/emails/vie_collective.py", "{% for a in affaires %}"): (
        "variable Jinja du contexte d'envoi, pas un mot du courriel"
    ),
    ("app/seed/emails/en/vie_collective.py", "{% for a in affaires %}"): (
        "variable Jinja du contexte d'envoi, pas un mot du courriel"
    ),
    ("app/utils/suivi_affaires/format.py", '{"affaires":'): (
        'clé JSON que l\'analyseur lit (`lire_objet(…).get("affaires")`)'
    ),
    ("app/utils/suivi_affaires/pdf.py", 'class="affaires"'): "classe CSS du tableau du PDF",
}


def _docstrings(arbre: ast.AST) -> set[int]:
    """Les chaînes posées seules en instruction : docstrings et commentaires de doc."""
    return {
        id(n.value)
        for n in ast.walk(arbre)
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
    }


def chaines_du_code(racine: Path, chemins: list[str]) -> list[tuple[str, int, str]]:
    """(fichier, ligne, chaîne) de chaque littéral qui dit le mot."""
    trouvees = []
    for rel in chemins:
        arbre = ast.parse((racine / rel).read_text(encoding="utf-8"))
        exclues = _docstrings(arbre)
        for n in ast.walk(arbre):
            if (
                isinstance(n, ast.Constant)
                and isinstance(n.value, str)
                and id(n) not in exclues
                and MOT.search(n.value)
                and not IDENTIFIANT.match(n.value)
            ):
                trouvees.append((rel, n.lineno, n.value))
    return trouvees


def phrases_du_catalogue(catalogue: dict) -> list[str]:
    """Les phrases françaises du catalogue qui disent le mot."""
    phrases = [
        m["fr"]
        for section in catalogue.values()
        if isinstance(section, dict)
        for m in section.values()
        if isinstance(m, dict) and isinstance(m.get("fr"), str)
    ]
    phrases += list(catalogue.get("textes", {}))
    return [p for p in phrases if MOT.search(p)]


def _code_api() -> list[str]:
    return [
        str(Path(c).relative_to("api")) for c in fichiers_versionnes("api/app/*.py", relatifs=True)
    ]


def test_le_code_de_l_api_dit_dossier():
    trouvees = chaines_du_code(RACINE_API, _code_api())
    servies = set()
    fautives = []
    for rel, ligne, chaine in trouvees:
        cles = [c for c in EXCEPTIONS if c[0] == rel and c[1] in chaine]
        servies.update(cles)
        if not cles:
            fautives.append(f"{rel}:{ligne} : {chaine[:120]!r}")
    assert not fautives, (
        "L'API dit « dossier » depuis #3643 — ces chaînes disent encore « affaire » "
        "(ou déclarez l'exception dans EXCEPTIONS, avec sa raison) :\n  " + "\n  ".join(fautives)
    )
    mortes = sorted(set(EXCEPTIONS) - servies)
    assert not mortes, f"Exceptions qui ne servent plus, à retirer : {mortes}"


def test_le_catalogue_des_messages_dit_dossier():
    catalogue = json.loads(
        (RACINE_API / "app" / "utils" / "messages_api.json").read_text(encoding="utf-8")
    )
    fautives = phrases_du_catalogue(catalogue)
    assert not fautives, "Phrases du catalogue qui disent « affaire » :\n  " + "\n  ".join(
        f[:120] for f in fautives
    )


#: Les documents qu'un résident lit, et le texte qui y garde le mot exprès → raison.
DOCUMENTS = ("README.md", "docs/manuel-utilisateur.html")
LOCUTIONS: dict[str, str] = {
    "restent l'affaire de": "« c'est l'affaire de » : la locution, pas l'objet (README)",
}


def texte_lu(source: str) -> str:
    """Le texte qu'on lit : sans feuille de style, script, balise, code ni attribut."""
    source = re.sub(r"<(style|script)\b.*?</\1>", " ", source, flags=re.S)
    source = re.sub(r"<[^>]+>", " ", source)
    return re.sub(r"`[^`\n]*`", " ", source)


def test_le_manuel_et_le_readme_disent_dossier():
    servies = set()
    fautives = []
    for rel in DOCUMENTS:
        for ligne in texte_lu((RACINE_API.parent / rel).read_text(encoding="utf-8")).splitlines():
            if not MOT.search(ligne):
                continue
            cles = [c for c in LOCUTIONS if c in ligne]
            servies.update(cles)
            if not cles:
                fautives.append(f"{rel} : {ligne.strip()[:120]}")
    assert not fautives, "Le manuel et le README disent « dossier » (#3643) :\n  " + "\n  ".join(
        fautives
    )
    mortes = sorted(set(LOCUTIONS) - servies)
    assert not mortes, f"Locutions déclarées qui ne servent plus : {mortes}"


#: « dossier » est masculin : « de le » et « à les » se contractent. Le remplacement de
#: « l'affaire » a laissé « l'auteur de le dossier » à cheval sur deux littéraux, qu'un
#: `grep` ne voit pas et qu'`ast` recolle (#3643).
CONTRACTION = re.compile(r"\b(?:[Dd]e|[Àà]) les? dossiers?\b")
MIGRATION = "alembic/versions/0363_vocabulaire_dossier_textes_livres.py"


def contractions_du_code(racine: Path, chemins: list[str]) -> list[str]:
    """Chaque littéral (littéraux voisins recollés) qui ne contracte pas « de le »."""
    return [
        f"{rel}:{n.lineno} : {CONTRACTION.search(n.value).group()!r}"
        for rel in chemins
        for n in ast.walk(ast.parse((racine / rel).read_text(encoding="utf-8")))
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and CONTRACTION.search(n.value)
    ]


def test_le_dossier_se_contracte():
    catalogue = (RACINE_API / "app" / "utils" / "messages_api.json").read_text(encoding="utf-8")
    fautives = contractions_du_code(RACINE_API, [*_code_api(), MIGRATION])
    fautives += [f"messages_api.json : {m}" for m in CONTRACTION.findall(catalogue)]
    for rel in DOCUMENTS:
        lu = texte_lu((RACINE_API.parent / rel).read_text(encoding="utf-8"))
        fautives += [f"{rel} : {m}" for m in CONTRACTION.findall(lu)]
    assert not fautives, "« du dossier », « aux dossiers » :\n  " + "\n  ".join(fautives)


def test_le_garde_fou_voit_la_contraction_a_cheval_sur_deux_litteraux(tmp_path):
    (tmp_path / "x.py").write_text('X = ("l\'auteur de "\n     "le dossier")\n', encoding="utf-8")
    assert contractions_du_code(tmp_path, ["x.py"])
    assert all(
        CONTRACTION.search(v) for v in ["de le dossier", "À les dossiers", "de les dossiers"]
    )
    assert not any(CONTRACTION.search(v) for v in ["du dossier", "de le dire", "à le dossierX"])


def test_le_garde_fou_distingue_le_mot_d_un_identifiant():
    """Le contrôle lui-même : il voit le mot dans une phrase, pas dans un identifiant."""
    vus = ["Nouvelle affaire", "Affaire #TK-1", "des affaires closes", "l'affaire"]
    ignores = ["affaire@example.com", "/suivi-affaires", ".affaire-table", "affaires-a.zip"]
    assert all(MOT.search(v) for v in vus)
    assert not any(MOT.search(i) for i in ignores)
    assert IDENTIFIANT.match("affaires_liees") and not IDENTIFIANT.match("Affaire")
    assert phrases_du_catalogue({"messages": {"x": {"fr": "Une affaire", "en": "A case"}}})
    assert phrases_du_catalogue({"textes": {"Affaire": "Case"}})
    assert MOT.search(texte_lu("<p>Ouvrir une <strong>affaire</strong></p>"))
    assert not MOT.search(texte_lu('<a href="#affaire" data-geste="x">Dossier</a> `affaires`'))
