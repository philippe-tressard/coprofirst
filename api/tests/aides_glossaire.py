"""Juger un texte anglais contre le glossaire publié (#3291, glossaire v2 #3344).

Une seule lecture du glossaire pour les contrôles du serveur — les courriels anglais
(`test_courriels_anglais.py`), le catalogue des refus et des libellés
(`test_messages_api.py`) — ; le front a la sienne, en JavaScript
(`front/scripts/lib-catalogue.mjs`) : le front et l'API ne partagent aucun fichier.

Deux contrôles, qui se complètent :

1. **positif** — un terme français employé se traduit par l'une des formes admises : sa
   traduction `en` ou sa forme courte `court`, et, quand le même mot français porte deux
   notions (« mandataire », « compte rendu »), celles de chacune ;
2. **négatif** — aucune traduction RETIRÉE (`retirees`) ne reste, même quand le français ne
   dit pas le terme (« conseil » seul, « Diagnostic » au singulier) : les formes admises
   qui la contiennent sont masquées d'abord : « co-owners' council » ne lit pas « council ».
"""

from __future__ import annotations

import re

from app.contrat import glossaire


def _apostrophes(texte: str) -> str:
    return texte.replace("’", "'").replace("ʼ", "'")


def occurrences(terme: str) -> re.Pattern:
    """Un terme, au pluriel de chacun de ses mots ; un sigle à la casse près."""
    drapeaux = 0 if terme.isupper() else re.IGNORECASE
    mots = r"\s+".join(re.escape(mot) + "[sx]?" for mot in _apostrophes(terme).split())
    return re.compile(rf"(?<![\w-]){mots}(?![\w-])", drapeaux)


def forme_employee(texte: str, forme: str) -> bool:
    """`texte` emploie-t-il `forme` ? Chaque mot au singulier ou au pluriel : « calls for
    funds » dit « call for funds » (#3376). Une sous-chaîne, comme avant : « subtitle » dit
    « title ». Le pendant JavaScript est `front/scripts/lib-catalogue.formeEmployee`."""
    mots = []
    for mot in _apostrophes(forme).lower().split():
        base = mot[:-1] if re.search(r"[^s]s$", mot) else mot
        mots.append(re.escape(base) + "(?:s|es)?")
    return re.search(r"\s+".join(mots), _apostrophes(texte).lower()) is not None


def _termes() -> list[dict]:
    return list(glossaire.SERVI["termes"].values())


def formes_admises(terme: dict) -> list[str]:
    return [terme["en"], *([terme["court"]] if terme.get("court") else [])]


def _par_francais() -> list[tuple[str, list[str]]]:
    """Chaque mot français et les traductions qu'il admet, le plus long d'abord."""
    groupes: dict[str, list[str]] = {}
    for terme in _termes():
        groupes.setdefault(terme["fr"], []).extend(formes_admises(terme))
    return sorted(groupes.items(), key=lambda g: -len(g[0]))


#: Une variable `{nom}` porte une valeur, pas un mot : « {titre} introuvable » ne dit pas
#: « titre » (#3368).
_VARIABLE = re.compile(r"\{\w+\}")


def fautes_de_terme(francais: str, anglais: str) -> list[str]:
    """Les termes du glossaire que `francais` emploie et que `anglais` ne traduit pas."""
    reste = _VARIABLE.sub(" ", _apostrophes(francais))
    lu = _apostrophes(anglais).lower()
    fautes = []
    for fr, admises in _par_francais():
        motif = occurrences(fr)
        if not motif.search(reste):
            continue
        reste = motif.sub(" ", reste)
        if not any(forme_employee(lu, a) for a in admises):
            fautes.append(f"{fr} se dit « {' » ou « '.join(admises)} »")
    return fautes


def _forme_anglaise(forme: str) -> re.Pattern:
    drapeaux = 0 if forme.isupper() else re.IGNORECASE
    corps = r"\s+".join(re.escape(mot) for mot in _apostrophes(forme).split())
    return re.compile(rf"(?<![\w-]){corps}(?:s|es)?(?![\w-])", drapeaux)


def formes_retirees(anglais: str) -> list[str]:
    """Les traductions retirées que `anglais` emploie encore. Une forme admise qui CONTIENT
    la forme retirée (« co-owners' council » pour « council ») est masquée d'abord."""
    admises = {a for t in _termes() for a in formes_admises(t)}
    trouvees = set()
    for terme in _termes():
        for forme in terme.get("retirees", ()):
            motif = _forme_anglaise(forme)
            texte = _apostrophes(anglais)
            for admise in sorted(admises, key=lambda a: -len(a)):
                if admise.lower() != forme.lower() and motif.search(_apostrophes(admise)):
                    texte = _forme_anglaise(admise).sub(" ", texte)
            if motif.search(texte):
                trouvees.add(forme)
    return sorted(trouvees)
