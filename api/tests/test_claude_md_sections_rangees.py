"""Une section de `CLAUDE.md` rangée dans une skill n'y revient pas (#3191).

## 🔴 Pourquoi

`CLAUDE.md` est lu à chaque session ; il ne porte que ce qui doit y être vrai
partout. Le 02/12/2026, ses sections « Front », « Backend », « Migrations
Alembic », « Dépendances d'auth » et la part « code de l'API » de « Sécurité » ont
rejoint `ux-patterns` et `api-scaffold` : le hook `skill-avant-ecriture.py` charge
ces skills avant toute écriture sous `front/src/`, `api/app/` et `api/alembic*/`.
Rien n'empêchait une session de recopier une règle « par sûreté » dans
`CLAUDE.md` : deux copies, dont une diverge à la première PR (`standards/13` §1,
zéro redite), et un fichier lu à chaque session qui regrossit.

## Ce que ce contrôle refuse

1. une suite de `FENETRE` mots d'une section d'arrivée écrite aussi dans
   `CLAUDE.md` — la règle recopiée telle quelle, sous n'importe quel titre ;
2. une souche qui regrandit : sous chaque titre resté dans `CLAUDE.md` (des
   migrations appliquées citent « Migrations Alembic », des commentaires « règle
   4 »), au plus `RANGEES[titre].plafond` mots — un plafond qui ne fait que
   baisser. Une règle reformulée ne trompe pas ce point-là.

Une règle qui doit vraiment être vraie à chaque session reste dans `CLAUDE.md` :
on retire alors sa copie de la skill, et on relève le plafond en le disant.

## Fiabilité (`standards/04` §2)

Cas zéro : une section d'arrivée introuvable, ou de moins de `MOTS_MINIMUM` mots,
ou une souche absente de `CLAUDE.md`, échoue — un contrôle qui ne lit rien ne
conclut pas. L'auto-test prouve que les deux refus mordent.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from tests.conftest import fichiers_versionnes, racine_depot


class Rangee(NamedTuple):
    fichier: str  # le fichier d'arrivée, relatif à la racine du dépôt
    titre: str  # la ligne de titre de la section d'arrivée
    plafond: int  # mots permis sous la souche de `CLAUDE.md`


#: Le titre de la souche dans `CLAUDE.md` → où la section vit désormais.
RANGEES: dict[str, Rangee] = {
    "## Front — les quatre règles": Rangee(
        ".claude/skills/ux-patterns/SKILL.md", "## Les quatre règles du front", 54
    ),
    "## Backend — les portes uniques": Rangee(
        ".claude/skills/api-scaffold/SKILL.md", "### 0.1 Backend", 53
    ),
    "### Migrations Alembic": Rangee(
        ".claude/skills/api-scaffold/SKILL.md",
        "### 3. Migration Alembic — `api/alembic/versions/NNNN_slug.py`",
        5,
    ),
    "### Dépendances d'auth": Rangee(
        ".claude/skills/api-scaffold/SKILL.md",
        "### 0.2 Dépendances d'auth, prédicats, appartenance",
        12,
    ),
    #  La souche garde trois puces qui valent hors du code de l'API : conteneurs
    #  durcis, dépôt public, hôtes fictifs.
    "## Sécurité — les portes uniques": Rangee(
        ".claude/skills/api-scaffold/SKILL.md", "### 0.3 Sécurité — les portes du code", 158
    ),
}
FENETRE = 10
MOTS_MINIMUM = 60


def _niveau(ligne: str) -> int:
    m = re.match(r"(#+) ", ligne)
    return len(m.group(1)) if m else 0


def section(texte: str, titre: str, *, jusqu_au_premier_titre: bool = False) -> str | None:
    """Le corps sous `titre`, jusqu'au titre de niveau égal ou supérieur (ou au premier
    titre, pour une souche), sans le titre. None si le titre n'y est pas."""
    lignes = texte.split("\n")
    if titre not in lignes:
        return None
    debut = lignes.index(titre) + 1
    niveau = _niveau(titre)
    corps = []
    for ligne in lignes[debut:]:
        n = _niveau(ligne)
        if n and (jusqu_au_premier_titre or n <= niveau):
            break
        corps.append(ligne)
    return "\n".join(corps)


def mots(texte: str) -> list[str]:
    #  Le balisage ne fait pas la différence entre deux copies.
    texte = re.sub(r"^\s*---\s*$", " ", texte, flags=re.MULTILINE)
    return re.sub(r"[`*|]", " ", texte).lower().split()


def fautes(claude: str, arrivees: dict[str, str]) -> list[str]:
    """Les refus, pour un `CLAUDE.md` et les textes des fichiers d'arrivée. PURE."""
    sortie = []
    texte_claude = " " + " ".join(mots(claude)) + " "
    for souche, r in RANGEES.items():
        corps_souche = section(claude, souche, jusqu_au_premier_titre=True)
        if corps_souche is None:
            sortie.append(f"souche « {souche} » absente de CLAUDE.md (des renvois la citent)")
        elif len(mots(corps_souche)) > r.plafond:
            sortie.append(
                f"souche « {souche} » : {len(mots(corps_souche))} mots pour {r.plafond} permis — "
                f"la section vit dans {r.fichier}, « {r.titre} »"
            )
        arrivee = section(arrivees.get(r.fichier, ""), r.titre)
        if arrivee is None or len(mots(arrivee)) < MOTS_MINIMUM:
            sortie.append(f"cas zéro : « {r.titre} » introuvable ou vide dans {r.fichier}")
            continue
        m = mots(arrivee)
        for i in range(len(m) - FENETRE + 1):
            suite = " ".join(m[i : i + FENETRE])
            if f" {suite} " in texte_claude:
                sortie.append(f"CLAUDE.md recopie {r.fichier}, « {r.titre} » : « {suite} »")
                break
    return sortie


def _arrivees() -> dict[str, str]:
    lus = {}
    for fichier in {r.fichier for r in RANGEES.values()}:
        for chemin in fichiers_versionnes(fichier):
            lus[fichier] = chemin.read_text(encoding="utf-8")
    return lus


def test_aucune_section_rangee_ne_revient_dans_claude_md():
    claude = (racine_depot() / "CLAUDE.md").read_text(encoding="utf-8")
    refus = fautes(claude, _arrivees())
    assert not refus, (
        "Une section rangée dans une skill revient dans CLAUDE.md (#3191) — l'écrire dans la "
        "skill, que le hook charge avant d'écrire ; ou, si elle doit être vraie à chaque "
        "session, retirer sa copie de la skill et relever le plafond en le disant :\n"
        + "\n".join(f"  {f}" for f in refus)
    )


def test_le_controle_sait_refuser():
    arrivees = _arrivees()
    claude = (racine_depot() / "CLAUDE.md").read_text(encoding="utf-8")
    assert fautes(claude, arrivees) == []
    r = RANGEES["### Dépendances d'auth"]
    regle = section(arrivees[r.fichier], r.titre).strip().split("\n\n")[1]
    #  1. Une règle recopiée sous un autre titre est vue.
    recopie = claude.replace("## Versioning", "## Rappel\n\n" + regle + "\n\n## Versioning")
    assert recopie != claude, "le point d'injection a disparu : l'auto-test ne prouverait rien"
    assert any("recopie" in f for f in fautes(recopie, arrivees))
    #  2. Une souche qui regrandit, même reformulée, est vue.
    grossie = claude.replace("### Dépendances d'auth\n", "### Dépendances d'auth\n\n" + "mot " * 40)
    assert grossie != claude, "la souche a disparu : l'auto-test ne prouverait rien"
    assert any("mots pour" in f for f in fautes(grossie, arrivees))
    #  3. Cas zéro : une arrivée introuvable n'est pas un succès.
    assert any("cas zéro" in f for f in fautes(claude, {}))
    #  4. Une souche disparue est vue.
    assert any(
        "absente" in f for f in fautes(claude.replace("### Migrations Alembic\n", ""), arrivees)
    )
