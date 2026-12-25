#!/usr/bin/env python3
"""Deux motifs qu'aucun fichier du dépôt ne doit porter, sortis de `ci.yml` (#4063).

Ils y étaient écrits en shell, avec leur histoire ; `ci.yml` est à son plafond de lignes, et
un contrôle s'éprouve mieux dans un script. Les expressions et les messages n'ont pas changé.

KANBAN — le rangement des cartes ne s'écrit qu'à un endroit (`#lib/kanban`). Signalé à l'écran
le 02/09/2026 : « Prestataire » affichait 1 au fil et 5 au calendrier. « Dans quelle colonne va
cette carte » était écrit deux fois, à l'identique ; le jour où `archivee` a changé de sens
(#515), un seul des deux a été corrigé. Étendu le 19/09/2026 (#1030) à la TABLE des colonnes :
`DASH_KANBAN_COLS` la recopiait, incomplète, et `lint:tables-statuts`, qui cherche deux tables
aux mêmes clés, ne la voyait pas. Un écart légitime se déclare (`labelCourt`, `masqueAccueil`).

GABARIT — aucune séquence regex avalée par un template literal (02/09/2026, quatrième fois).
Dans `new RegExp(`<${nom}\\b…`)`, JavaScript lit `\\b` comme le caractère de RECUL : le motif ne
correspond à rien, et le contrôle qui l'emploie est vert parce qu'il ne mesure rien
(`lint:titres`, depuis son écriture). Le fichier ne porte aucun octet suspect : ni
`scans_fichiers.py`, ni `no-control-regex` d'ESLint ne peuvent le voir. Écrire `\\\\b`.

    python scripts/ci/motifs_interdits.py kanban | gabarit
    🔒 `api/tests/test_motifs_interdits.py` (chaque motif, sur sa forme fautive et la juste)
Codes : 0 rien · 1 un motif trouvé · 2 aucun fichier lu, ou contrôle inconnu.
"""

from __future__ import annotations

import re
import sys

from scans_fichiers import fichiers_versionnes

#: contrôle → (fichiers lus, fichiers qui portent la règle, [(motif, message)])
CONTROLES: dict[str, tuple[list[str], set[str], list[tuple[str, str]]]] = {
    "kanban": (
        ["front/src/**/*.svelte", "front/src/**/*.ts"],
        {"front/src/lib/kanban.ts"},
        [
            (
                r"statut_kanban\s*===\s*col(\.id)?\b",
                "le rangement des cartes du kanban est recopié ici — employer "
                "`colonneDeLEvenement()` de #lib/kanban",
            ),
            #  Une entrée qui porte un `id` de colonne connue ET sa teinte : la forme que
            #  prenait la copie, et qui ne peut pas apparaître par hasard.
            (
                r"id: *'(ag|cs|syndic|fournisseur|termine|annule)'.*color:",
                "la table des colonnes du kanban est recopiée ici — dériver `KANBAN_COLS` (ou "
                "`KANBAN_COLS_ACCUEIL`) de #lib/kanban, et déclarer tout écart par "
                "`labelCourt` / `masqueAccueil`",
            ),
        ],
    ),
    "gabarit": (
        ["*.ts", "*.js", "*.mjs", "*.svelte"],
        set(),
        [
            (
                r"new RegExp\(`[^`]*[^\\]\\[bBsSwWdDnrtv0]",
                "séquence regex à UN antislash dans un template literal — le motif ne "
                "cherchera pas ce que vous croyez",
            )
        ],
    ),
}


def fautes(controle: str, texte: str) -> list[tuple[int, str]]:
    """PURE. (numéro de ligne, message) de chaque motif interdit de `texte`."""
    motifs = [(re.compile(m), message) for m, message in CONTROLES[controle][2]]
    return [
        (numero, message)
        for numero, ligne in enumerate(texte.splitlines(), 1)
        for motif, message in motifs
        if motif.search(ligne)
    ]


def main(arguments: list[str]) -> int:
    if len(arguments) != 1 or arguments[0] not in CONTROLES:
        print(__doc__)
        return 2
    lus, exemptes, _ = CONTROLES[arguments[0]]
    fichiers = [f for f in fichiers_versionnes(lus) if f not in exemptes]
    if not fichiers:
        print("::error::INCONNU — aucun fichier lu : rien n'a été contrôlé")
        return 2
    trouvees = 0
    for fichier in fichiers:
        with open(fichier, encoding="utf-8", errors="replace") as f:
            for numero, message in fautes(arguments[0], f.read()):
                print(f"::error file={fichier},line={numero}::{message}")
                trouvees += 1
    print(f"{len(fichiers)} fichier(s) lu(s), {trouvees} motif(s) interdit(s).")
    return 1 if trouvees else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
