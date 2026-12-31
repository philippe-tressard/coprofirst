#!/usr/bin/env python3
"""Clones de code — un PLAFOND décroissant par dossier, mesuré par jscpd (#1564 pour
`api/app`, #3462 pour `api/tests` et `front/src`, #3450 pour `front/scripts` et `front/e2e`).

## Pourquoi

Aucune mesure de duplication Python n'existait en CI : l'audit du 02/10/2026 a
compté 29 clones à la main (`npx jscpd`), dont sept duplications réelles, et rien
n'empêchait d'en écrire de nouvelles. Ce contrôle est le garde-fou
(`standards/05` §2) : il échoue dès qu'un clone s'AJOUTE, et aussi quand l'un
DISPARAÎT sans que le plafond baisse — sinon la marge libérée servirait à en
réintroduire un autre.

## Ce qui reste (3 au 26/12/2026) — des jumeaux légitimes, pas de la dette

Rien de ce qui reste n'est une règle écrite deux fois : ce sont des **déclarations**
que le langage force à répéter — le bloc d'imports d'un routeur voisin
(`calendrier` ↔ `publications`) et deux signatures de fonctions qui doivent rester identiques
(`utils/whatsapp.py`, `utils/llm_fournisseurs.py`). Les factoriser ferait une
indirection de plus pour rien (`standards/02` §4 quater).

## `api/tests` (#3462) — une dette, à faire baisser

Sans plafond jusqu'au 13/12/2026 : 48 clones. Les paires entre fichiers ont été
résorbées par des aides de domaine (`aides_reglages`, `aides_profil`, `aides_groupe`,
`aides_base.deleguer`…). Restent des blocs d'imports jumeaux et des mises en place
recopiées dans un même fichier : le plafond ne fait que baisser.

## `front/scripts` et `front/e2e` (#3450) — une dette, à faire baisser

Sans plafond jusqu'au 13/12/2026 : 150 clones dans les contrôles du front (parcours
de fichiers, harnais d'autotest recopiés — `lib-autotest.mjs` les remplace), 62 dans
les specs Playwright (aides et réponses simulées recopiées d'un lot à l'autre). Un
dossier de plus est une ligne de `PLAFONDS`.

## `front/src` (#3462) — une dette, à faire baisser

Sans plafond jusqu'au 15/12/2026 : 67 clones. Lus en trois langages, parce qu'un
`.svelte` se découpe par bloc (script, balisage, style). Six copies sont parties dans
`basculerDans`, `remplacerParId` (`#lib/utils`), `clicHors` (`#lib/bulle-ancree`),
`plusRecenteDabord` (`#lib/kanban`), la `.liste-bordee` et sa `.ligne-cliquable`
(`styles/lignes.css`) : 63. Les deux `ChoixAffaire*` gardent chacun leur police, et
c'est voulu : l'aligner changerait le rendu du choix de l'avis.
Le compte garde des artefacts qui ne sont pas de la duplication, et qu'il ne faut pas
« corriger » : le squelette d'un écran à onglets (`routes/(app)/admin/+page.svelte`
face à six autres pages, lignes 1 à 281), `CadreFormulaire` face à lui-même (deux
branches d'un même `{#if}`), et l'en-tête de licence des feuilles `styles/*.css`.

## Ce que mesure l'outil — et ce qu'il ne mesure pas

`jscpd <dossier> --min-tokens 50 --format <langage>` (`LANGAGES`) : les clones EXACTS d'au moins 50
tokens. Il ne voit pas une logique réécrite avec d'autres noms — c'est ce que la
relecture et les contrôles « une notion, une source » (`test_*_source_unique.py`)
tiennent. La version de l'outil est épinglée : le compte dépend d'elle.

Usage : python scripts/ci/clones_python.py   (chaque dossier de PLAFONDS)
    0 = chaque compte égale son plafond
    1 = plus de clones que le plafond (en ajouter un), ou moins (baisser le plafond)
    2 = INCONNU (ni jscpd épinglé ni npx, jscpd injoignable, rapport illisible)
"""

from __future__ import annotations

import json
import re
import pathlib
import shutil
import subprocess
import sys
import tempfile

#: 🔴 Ce nombre ne monte JAMAIS. Il descend quand un clone disparaît.
#: Déclarations permanentes : le compte ne baisse que si l'une cesse de servir
#: (relevé de clôture de la carte #1571, 30/10/2026 — aucune dette à solder).
#: 6 → 5 le 05/11/2026 (#2522) : le bloc d'imports `admin/annuaire` ↔ `admin/profils`
#: a cessé d'être identique quand l'annuaire a pris ses règles de saisie.
#: 4 → 3 le 26/12/2026 (#4090) : l'en-tête d'`import_vigiks` a cessé d'être identique à
#: celui d'`import_telecommandes` quand il a pris la note d'un numéro ambigu.
PLAFOND_CLONES = 3

#: Le plafond de chaque dossier, mesuré séparément, chemin depuis la racine du dépôt.
#: `api/tests` : 37, `front/scripts` : 150, `front/e2e` : 62, le 13/12/2026 ; `front/scripts` : 149
#: le 14/12/2026, l'échappement des motifs passé par `echapperMotif` (#3516) ; `front/src` :
#: 63 le 15/12/2026 (#3462) ; `front/scripts` : 79 le 16/12/2026, cinquante contrôles passés sur
#: `fichiersSources` (#3450) ; 78 le même jour, la confrontation de `check-audit` et le relevé de
#: `check-perimetres` sortis en fonctions éprouvées (#3452) ; `front/e2e` : 61 le même jour, les
#: sections et les affaires liées des specs mises en commun (#3450) ; `front/scripts` : 77 le même
#: jour, l'autotest du vocabulaire sorti dans son fichier (#3643) ; 76 le 17/12/2026, la fin de
#: balise de `check-libelles-soumission` lue par `balisesOuvrantes` (#3452) ; 72 le même jour,
#: les six règles de `check-geste-edition` et les décisions de `check-etats` sorties en fonctions
#: (#3452) ; `api/tests` : 35, `front/scripts` : 42 et `front/e2e` : 59 le 21/12/2026 (#3820) —
#: les ~30 parcours de dossiers recopiés des contrôles passés sur `fichiersSources`, le
#: relevé INCONNU et le lancement direct mis en commun, les mises en place des tests de
#: l'API et les relevés d'envois des specs (`e2e/releves.ts`) écrits une fois ; `front/src` :
#: 62 le même jour, le retrait du corps d'une carte et la marge d'un titre de section
#: remontés dans `styles/composants.css`. Le 23/12/2026, la montée à jscpd 5.4.4 (#3915)
#: recale `front/e2e` à 58 et `front/src` à 64 : sur `front/src`, aucun clone neuf, seulement
#: les deux faux positifs que 5.4.4 est seul à voir (#3820, ci-dessous). `front/src` : 63 le
#: 26/12/2026, la demande de validation d'un compte réunie en un objet (#4130). `front/e2e` :
#: 54 le 29/12/2026, les envois retenus par `retenirLesEnvois` (`e2e/affaire-neuve.ts`, #4344).
#:
#: 🔴 **La version de jscpd change le compte** (#3820) : 5.4.4 en voit plus que 5.4.3 sur le
#: MÊME arbre — des blocs de cinq lignes, juste au-dessus du seuil de 50 tokens. Mesuré le
#: 21/12/2026 sur cet arbre : 5.4.3 → 35 / 42 / 59 / 62 ; 5.4.4 → 35 / 42 / 58 / 64
#: (`api/tests`, `front/scripts`, `front/e2e`, `front/src`). Le plafond est celui de la version
#: ÉPINGLÉE ; la montée (#3825) le recale dans son lot. `front/src` garde deux clones que
#: 5.4.4 est seul à voir, et qui n'en sont pas : le début de deux en-têtes de documentation
#: qui se ressemblent (`palettes.css`, `palette-sombre.css`) et un bloc de survol / focus avec
#: son commentaire (`FilAriane`, `ImageUpload`). Les quatre autres que 5.4.4 ajoutait ont
#: été factorisés (`.carte-corps-aligne`, `.section-title-nu`, `ChampsRubriqueConsigne`, un
#: seul `<svelte:element>` dans `RaccourcisRapides`).
PLAFONDS = {
    "api/app": PLAFOND_CLONES,
    "api/tests": 35,
    "front/scripts": 39,
    "front/e2e": 53,
    "front/src": 63,
}

#: Le langage que jscpd lit, par dossier de premier niveau ou par chemin complet.
LANGAGES = {
    "api": "python",
    "front/scripts": "javascript",
    "front/e2e": "typescript",
    "front/src": "svelte,typescript,css",
}

RACINE = pathlib.Path(__file__).resolve().parents[2]


def jscpd_epingle(
    manifeste: pathlib.Path = RACINE / "front" / "package.json",
) -> str | None:
    """`jscpd@X.Y.Z`, lu dans les `devDependencies` du front (#2962), ou `None`.

    ÉPINGLÉ en version EXACTE : le compte change d'une version à l'autre de l'outil.
    La version vit dans le manifeste que Dependabot (npm) et l'audit lisent, jamais
    ici ; une montée est un lot dédié, qui relit le plafond. Une plage (`^5.4.0`) ou
    un manifeste illisible rendent `None` : la mesure est alors INCONNUE.
    """
    try:
        version = json.loads(manifeste.read_text("utf-8"))["devDependencies"]["jscpd"]
    except (OSError, KeyError, ValueError, TypeError):
        return None
    return f"jscpd@{version}" if re.fullmatch(r"\d+\.\d+\.\d+", str(version)) else None


def langage(cible: str) -> str | None:
    """Le langage de `cible` : son chemin déclaré, sinon son dossier de premier niveau.

    `None` pour un dossier que `LANGAGES` ne déclare pas : la mesure est alors INCONNUE.
    """
    return LANGAGES.get(cible) or LANGAGES.get(cible.split("/")[0])


def verdict(
    compte: int | None, plafond: int = PLAFOND_CLONES, cible: str = "api/app"
) -> tuple[int, str]:
    """Le code de sortie et le message, sans rien lire ni lancer (testable seul)."""
    if compte is None:
        return (
            2,
            f"INCONNU : le nombre de clones de `{cible}` n'a pas pu être mesuré.",
        )
    if compte > plafond:
        return 1, (
            f"`{cible}` : {compte} clones pour un plafond de {plafond} : une duplication a "
            "été AJOUTÉE. Factoriser (`standards/02`), jamais relever le plafond."
        )
    if compte < plafond:
        return 1, (
            f"`{cible}` : {compte} clones pour un plafond de {plafond} : baisser "
            f"PLAFONDS[{cible!r}] à {compte} dans `scripts/ci/clones_python.py` — la marge "
            "libérée servirait à en écrire un autre."
        )
    return 0, f"OK : `{cible}`, {compte} clones, égal au plafond."


def commande_jscpd(jscpd: str | None = None) -> list[str] | None:
    """Ce qui lance jscpd : le binaire `jscpd` du PATH s'il est à la version épinglée —
    installé une fois par job (`.github/actions/jscpd-epingle`, #3581) —, sinon
    `npx --yes jscpd@X.Y.Z`, qui le télécharge à chaque mesure ; `None` sans l'un ni l'autre.

    Un hoquet du registre npm rendait la mesure INCONNUE et arrêtait la PR `dev → main`.
    """
    jscpd = jscpd or jscpd_epingle()
    if jscpd is None:
        return None
    local = shutil.which("jscpd")
    if local:
        try:
            lu = subprocess.run(
                [local, "--version"], check=False, capture_output=True, text=True, timeout=60
            )
            if lu.stdout.split()[-1:] == [jscpd.split("@", 1)[1]]:
                return [local]
        except (OSError, subprocess.SubprocessError):
            pass
    npx = shutil.which("npx")
    return [npx, "--yes", jscpd] if npx else None


def _pourquoi(erreur: Exception) -> str:
    """La raison d'une mesure INCONNUE, en une ligne : `None` ne disait pas pourquoi (#3581)."""
    if isinstance(erreur, subprocess.TimeoutExpired):
        return f"délai de {erreur.timeout:.0f} s dépassé"
    if isinstance(erreur, subprocess.CalledProcessError):
        flux = (erreur.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        return f"code {erreur.returncode} : {flux[-1] if flux else 'sans message'}"
    return f"{type(erreur).__name__} : {erreur}"


def mesurer(
    cible: str = "api/app", dans: pathlib.Path = RACINE, format: str | None = None
) -> int | None:
    """Lance jscpd sur `cible`, lu depuis `dans`, et rend le nombre de clones, ou `None`.

    Le langage est `format`, sinon celui que `LANGAGES` déclare pour `cible`. Un `None`
    venu de l'outil dit sa raison sur la sortie d'erreur.
    """
    lance, lu_en = commande_jscpd(), format or langage(cible)
    if lance is None or lu_en is None:
        return None
    with tempfile.TemporaryDirectory() as sortie:
        commande = [
            *lance, cible, "--min-tokens", "50",
            "--format", lu_en,
            "--reporters", "json", "--output", sortie, "--silent",
        ]  # fmt: skip
        try:
            subprocess.run(commande, cwd=dans, check=True, capture_output=True, timeout=600)
            rapport = json.loads((pathlib.Path(sortie) / "jscpd-report.json").read_text("utf-8"))
            return int(rapport["statistics"]["total"]["clones"])
        except (OSError, subprocess.SubprocessError, KeyError, ValueError) as erreur:
            print(f"jscpd sur `{cible}` : {_pourquoi(erreur)}", file=sys.stderr)
            return None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    codes = []
    for cible, plafond in PLAFONDS.items():
        code, message = verdict(mesurer(cible), plafond, cible)
        print(message)
        codes.append(code)
    #  INCONNU (2) l'emporte : un dossier non mesuré n'est jamais couvert par un vert voisin.
    sys.exit(2 if 2 in codes else max(codes))
