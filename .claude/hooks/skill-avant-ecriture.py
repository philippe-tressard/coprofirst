#!/usr/bin/env python3
"""skill-avant-ecriture.py — Hook PreToolUse : la skill d'un domaine se charge avant d'y écrire (#3191).

POURQUOI (mesuré le 29/11/2026, relu à la main le 30/11). Le pré-flight demande
« écrire dans `api/**` → `api-scaffold` », « écrire dans `front/src/**` →
`ux-patterns` + `svelte-patterns` ». C'était une consigne, pas un mécanisme : sur
19 sessions qui ont écrit sous `api/app`, 6 n'avaient pas chargé `api-scaffold`,
et dans 3 d'entre elles la skill manquait vraiment — un 404 écrit à la main au
lieu de `ou_404`, un routeur qu'aucun test ne nomme, un segment de route en
anglais : une à plusieurs passes de pytest ou de rejeu perdues, sur des règles
écrites dans la skill. La mesure sous-estimait (worktrees, grosses sessions).
`standards/13` §3 : un hook pour ce qui doit être déterministe.

CE QU'IL FAIT. Avant un `Edit`, `MultiEdit`, `Write` ou `NotebookEdit` dont le
chemin est sous un domaine de `REGLES`, il relit la transcription de la session :
la skill est chargée si la session a appelé l'outil `Skill` avec son nom, ou lu
un fichier de son dossier (`.claude/skills/<nom>/`, par Read ou par Bash). Sinon
il REFUSE l'écriture, en disant quoi charger. Il lit, il n'approuve rien : une
écriture permise suit les permissions ordinaires.

ÉCHAPPATOIRE DÉCLARÉE. Une retouche triviale (une ligne, un commentaire) ne
justifie pas la skill — 2 cas sur 6 dans la relecture. La session l'écrit alors
dans sa réponse, en clair, ce qui se relit après coup :
    écriture sans skill api-scaffold : <raison>
Sans raison, l'échappatoire ne vaut pas.

PANNE. Transcription absente ou illisible : le hook laisse passer, sans
prétendre avoir vérifié — il est un rappel, les 🔒 de la CI restent le garde-fou.
Autotest : `python3 .claude/hooks/skill-avant-ecriture.py --selftest` (job CI
`test-scripts`).
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile

#  Le domaine (un segment de chemin) → les skills à charger avant d'y écrire.
#  Source : le tableau « AVANT CETTE ACTION » de `.claude/5hostachy-preflight.md`.
#  Les deux chaînes de migrations, `alembic/` et `alembic_plateforme/` (pas
#  `alembic.ini`, qui n'est pas une migration) : leurs règles vivent dans `api-scaffold` §3 depuis que
#  `CLAUDE.md` les y a rangées (#3191).
REGLES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("api/app/", ("api-scaffold",)),
    ("api/alembic/", ("api-scaffold",)),
    ("api/alembic_plateforme/", ("api-scaffold",)),
    ("front/src/", ("ux-patterns", "svelte-patterns")),
)
OUTILS_ECRITURE = frozenset({"Edit", "MultiEdit", "Write", "NotebookEdit"})
_ECHAPPATOIRE = re.compile(r"écriture sans skill ([a-z0-9-]+)\s*:\s*\S")
_DOSSIER = re.compile(r"\.claude/skills/([a-z0-9-]+)/")
_LECTURE_BASH = re.compile(r"\b(?:cat|sed|head|tail|less|grep|awk|bat)\b[^|;&]*?\.claude/skills/([a-z0-9-]+)/")
#  Une skill lancée par l'utilisateur (`/api-scaffold`) arrive en message, pas en outil.
_LANCEE = re.compile(r"Base directory for this skill: \S*?/skills/([a-z0-9-]+)")


def skills_exigees(chemin: str, projet: str = "") -> tuple[str, ...]:
    """Les skills qu'exige une écriture sous `chemin` (vide : aucune), dans `projet` s'il est connu."""
    chemin = chemin.replace("\\", "/")
    if projet and chemin.startswith("/"):
        racine = projet.replace("\\", "/").rstrip("/") + "/"
        if not chemin.startswith(racine):
            return ()  # hors du dépôt : ses règles ne s'appliquent pas
        chemin = chemin[len(racine):]
    for domaine, skills in REGLES:
        if f"/{domaine}" in chemin or chemin.startswith(domaine):
            return skills
    return ()


def _nom_court(skill: str) -> str:
    #  `plugin:skill` ou `dossier:skill` → `skill`.
    return skill.rsplit(":", 1)[-1]


def skills_chargees(lignes) -> tuple[set[str], set[str]]:
    """(skills chargées, skills écartées par l'échappatoire), lues dans une transcription JSONL."""
    chargees: set[str] = set()
    ecartees: set[str] = set()
    for ligne in lignes:
        #  Filtre grossier avant le décodage : une transcription pèse jusqu'à 40 Mo.
        if "Skill" not in ligne and "skills/" not in ligne and "sans skill" not in ligne \
                and "this skill" not in ligne:
            continue
        try:
            entree = json.loads(ligne)
        except ValueError:
            continue
        message = entree.get("message") if isinstance(entree, dict) else None
        contenu = message.get("content") if isinstance(message, dict) else None
        if isinstance(contenu, str):
            contenu = [{"type": "text", "text": contenu}]
        if not isinstance(contenu, list):
            continue
        for bloc in contenu:
            if not isinstance(bloc, dict):
                continue
            if bloc.get("type") == "tool_use":
                entrees = bloc.get("input") or {}
                if bloc.get("name") == "Skill" and isinstance(entrees.get("skill"), str):
                    chargees.add(_nom_court(entrees["skill"]))
                #  Une LECTURE seulement : le chemin cité dans le brief d'un
                #  sous-agent ou dans un message ne charge rien.
                if bloc.get("name") == "Read" and isinstance(entrees.get("file_path"), str):
                    chargees.update(_DOSSIER.findall(entrees["file_path"]))
                elif bloc.get("name") == "Bash" and isinstance(entrees.get("command"), str):
                    #  La PREMIÈRE ligne, et un verbe de lecture : un heredoc qui cite le
                    #  chemin (une édition, un test) ne lit rien.
                    tete = entrees["command"].splitlines()[0] if entrees["command"] else ""
                    chargees.update(_LECTURE_BASH.findall(tete))
            elif bloc.get("type") == "text" and entree.get("type") == "assistant":
                #  Déclarative : elle vaut pour la suite de la session, et se relit après coup.
                ecartees.update(_ECHAPPATOIRE.findall(bloc.get("text") or ""))
            elif bloc.get("type") == "text" and entree.get("type") == "user":
                chargees.update(_LANCEE.findall(bloc.get("text") or ""))
    return chargees, ecartees


def decider(evenement: dict) -> str | None:
    """Le motif du refus, ou None pour laisser passer."""
    if evenement.get("tool_name") not in OUTILS_ECRITURE:
        return None
    entrees = evenement.get("tool_input") or {}
    chemin = entrees.get("file_path") or entrees.get("notebook_path") or ""
    exigees = skills_exigees(chemin, os.environ.get("CLAUDE_PROJECT_DIR", ""))
    if not exigees:
        return None
    transcription = evenement.get("transcript_path") or ""
    try:
        with open(transcription, encoding="utf-8", errors="replace") as f:
            chargees, ecartees = skills_chargees(f)
    except OSError:
        return None  # panne : rappel seulement, voir l'en-tête
    manquantes = [s for s in exigees if s not in chargees and s not in ecartees]
    if not manquantes:
        return None
    noms = ", ".join(f"`{s}`" for s in manquantes)
    return (
        f"Écriture refusée sous {chemin} : charger d'abord la skill {noms} "
        f"(outil Skill), comme le demande le pré-flight 5Hostachy (#3191). "
        f"Pour une retouche triviale, écrire dans la réponse « écriture sans skill "
        f"{manquantes[0]} : <raison> », puis réessayer."
    )


def _autotest() -> int:
    fautes = 0

    def v(libelle: str, obtenu, attendu) -> None:
        nonlocal fautes
        ok = obtenu == attendu
        fautes += not ok
        print(("PASS  " if ok else "FAIL  ") + libelle + ("" if ok else f" → {obtenu!r}, attendu {attendu!r}"))

    def outil(nom: str, entrees: dict) -> str:
        return json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": nom, "input": entrees}]}})

    def texte(t: str) -> str:
        return json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": t}]}})

    def cas(lignes: list[str], chemin: str, nom_outil: str = "Edit") -> str | None:
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        try:
            return decider({"tool_name": nom_outil, "tool_input": {"file_path": chemin}, "transcript_path": f.name})
        finally:
            os.unlink(f.name)

    api = "/Volumes/Data/Dev/5hostachy/.claude/worktrees/x/api/app/routers/affaires.py"
    front = "/Volumes/Data/Dev/5hostachy/front/src/routes/+page.svelte"
    v("domaine api/app", skills_exigees(api), ("api-scaffold",))
    v("domaine front/src", skills_exigees(front), ("ux-patterns", "svelte-patterns"))
    v("domaine api/alembic (migrations d'une copropriété)", skills_exigees("/x/api/alembic/versions/0300_a.py"), ("api-scaffold",))
    v("domaine api/alembic_plateforme", skills_exigees("/x/api/alembic_plateforme/versions/0006_a.py"), ("api-scaffold",))
    v("hors domaine : api/alembic.ini", skills_exigees("/x/api/alembic.ini"), ())
    v("hors domaine : api/tests", skills_exigees("/x/api/tests/test_a.py"), ())
    v("hors domaine : front/e2e", skills_exigees("/x/front/e2e/a.spec.ts"), ())
    v("chemin relatif", skills_exigees("api/app/main.py"), ("api-scaffold",))
    v("hors du dépôt → aucune", skills_exigees("/autre/api/app/x.py", "/Volumes/Data/Dev/5hostachy"), ())
    v("dans le dépôt → exigée", skills_exigees("/Volumes/Data/Dev/5hostachy/api/app/x.py", "/Volumes/Data/Dev/5hostachy/"), ("api-scaffold",))
    lancee = json.dumps({"type": "user", "message": {"role": "user", "content":
                         "Base directory for this skill: /r/.claude/skills/api-scaffold\n\n# API"}})
    v("skill lancée par l'utilisateur (/api-scaffold) → permis", cas([lancee], api), None)
    v("session vide → refus", cas([], api) is not None, True)
    v("le refus nomme la skill", "`api-scaffold`" in (cas([], api) or ""), True)
    v("Skill appelée → permis", cas([outil("Skill", {"skill": "api-scaffold"})], api), None)
    v("skill préfixée d'un dossier → permis", cas([outil("Skill", {"skill": "x:api-scaffold"})], api), None)
    v("SKILL.md lu → permis", cas([outil("Read", {"file_path": "/r/.claude/skills/api-scaffold/SKILL.md"})], api), None)
    v("annexe lue par Bash → permis", cas([outil("Bash", {"command": "sed -n 1,40p .claude/skills/api-scaffold/TESTS.md"})], api), None)
    v("chemin cité dans le brief d'un sous-agent → ne vaut pas",
      cas([outil("Agent", {"prompt": "lis .claude/skills/api-scaffold/SKILL.md"})], api) is not None, True)
    v("heredoc qui cite le chemin → ne vaut pas",
      cas([outil("Bash", {"command": "python3 - <<'X'\nt = 'sed -n 1p .claude/skills/api-scaffold/A.md'\nX"})], api) is not None, True)
    v("une autre skill ne vaut pas", cas([outil("Skill", {"skill": "security-audit"})], api) is not None, True)
    v("front : une des deux seulement → refus", cas([outil("Skill", {"skill": "ux-patterns"})], front) is not None, True)
    v("front : la refus nomme celle qui manque", "`svelte-patterns`" in (cas([outil("Skill", {"skill": "ux-patterns"})], front) or ""), True)
    v("front : les deux → permis", cas([outil("Skill", {"skill": "ux-patterns"}), outil("Skill", {"skill": "svelte-patterns"})], front), None)
    v("échappatoire avec raison → permis", cas([texte("écriture sans skill api-scaffold : une ligne de commentaire")], api), None)
    v("échappatoire sans raison → refus", cas([texte("écriture sans skill api-scaffold :")], api) is not None, True)
    v("échappatoire dite par l'utilisateur → ne vaut pas",
      cas([json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": "écriture sans skill api-scaffold : x"}]}})], api) is not None, True)
    v("Bash n'est pas jugé", decider({"tool_name": "Bash", "tool_input": {"command": "x"}, "transcript_path": ""}), None)
    v("transcription absente → laisse passer", decider({"tool_name": "Write", "tool_input": {"file_path": api}, "transcript_path": "/nulle/part.jsonl"}), None)
    v("ligne illisible ignorée", cas(["{pas du json Skill", outil("Skill", {"skill": "api-scaffold"})], api), None)
    #  REGLES et le tableau du pré-flight disent la même chose : chaque skill
    #  exigée ici y figure, sur la ligne de son domaine ou la suivante.
    preflight = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "5hostachy-preflight.md")
    with open(preflight, encoding="utf-8") as f:
        lignes_pf = f.read().splitlines()
    for domaine, skills in REGLES:
        racine = domaine.split("/")[0]
        idx = [i for i, l in enumerate(lignes_pf) if f"écrire dans {racine}/" in l]
        bloc = " ".join(lignes_pf[i] + " " + lignes_pf[i + 1] for i in idx if i + 1 < len(lignes_pf))
        v(f"pré-flight : la ligne {domaine} nomme {', '.join(skills)}",
          bool(idx) and all(s in bloc for s in skills), True)
    print("skill-avant-ecriture : tous les cas passent." if not fautes else f"skill-avant-ecriture : {fautes} cas en échec.")
    return 1 if fautes else 0


def main() -> int:
    if sys.argv[1:] == ["--selftest"]:
        return _autotest()
    try:
        evenement = json.load(sys.stdin)
    except ValueError:
        return 0
    motif = decider(evenement)
    if motif:
        json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                          "permissionDecisionReason": motif}}, sys.stdout, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
