"""Les constantes de l'API que les apps natives GÉNÈRENT, publiées avec la release (#2686).

## Pourquoi

Une note, un plafond, un défaut que l'écran doit connaître AVANT tout appel ne se
sert pas en champ : l'app le compile. Les apps les lisaient dans les SOURCES de l'API
(l'iOS par motif dans `api/app/utils/*.py`, l'Android en constantes recopiées) : un
remaniement d'un de ces modules cassait leur montée sans que la CI du serveur le dise.

Ce module en tient le registre et produit `api/app/contrat/constantes-clients.json`,
joint à la release à côté d'`openapi.json` et de `front/tables-clients.json`
(`scripts/ci/lib-contrat-version.sh`). C'est le pendant, côté API, de
`front/scripts/tables-clients.mjs` : front et API ne partagent aucun fichier (#335),
chaque côté publie le sien.

Chaque valeur est LUE dans son module — jamais recopiée ici.

- `python scripts/ci/exporter_openapi.py --ecrire-constantes` : écrit la référence
  (les modules lus importent les réglages, que l'exporteur pose sans base). Un retrait ou un changement de type non annoncé dans
  `RETRAITS_CONSTANTES` est refusé, et rien n'est écrit.
- 🔒 `tests/test_constantes_clients.py` : la référence est celle que le code produit,
  et chaque refus sur son cas.
"""

from __future__ import annotations

import dataclasses
import importlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

REFERENCE = Path(__file__).with_name("constantes-clients.json")
ECRIRE = "python scripts/ci/exporter_openapi.py --ecrire-constantes"
FORMAT = 1


@dataclass(frozen=True)
class Constante:
    module: str  #: `app.utils.<module>`
    nom: str  #: la constante du module, lue telle quelle
    quoi: str  #: ce qu'elle dit, en une ligne


#: Clé : le nom PUBLIÉ (stable : c'est lui que les apps lisent).
CONSTANTES: dict[str, Constante] = {
    "schemasDeLien": Constante(
        "app.utils.html_sur",
        "SCHEMAS_URL",
        "les schémas qu'un lien du texte riche peut porter (le relatif en plus) (#2757)",
    ),
    "defautsPreferences": Constante(
        "app.utils.preferences_mail",
        "DEFAUTS",
        "la valeur d'une préférence de notification jamais réglée, par clé (#2755)",
    ),
    "longueurMinMotDePasse": Constante(
        "app.utils.mots_de_passe",
        "LONGUEUR_MIN_MOT_DE_PASSE",
        "le nombre de caractères qu'un mot de passe doit atteindre (#2755)",
    ),
    "longueurMaxMotDePasse": Constante(
        "app.utils.mots_de_passe",
        "LONGUEUR_MAX_MOT_DE_PASSE",
        "le nombre de caractères qu'un nouveau mot de passe ne dépasse pas",
    ),
    "motifMotDePasseAChanger": Constante(
        "app.auth.mot_de_passe_a_changer",
        "MOTIF",
        "le `detail.code` du 403 qu'un compte au mot de passe temporaire reçoit partout "
        "sauf `GET /auth/me` et `POST /auth/change-password` : mener au changement (#3019)",
    ),
    "motifPasskeyAEnregistrer": Constante(
        "app.auth.passkey_admin",
        "MOTIF",
        "le `detail.code` du 403 qu'un administrateur inscrit après le lot 1b reçoit tant "
        "qu'il n'a pas enregistré sa passkey : la page web de l'installation l'enregistre (#3775)",
    ),
    "motifImage": Constante(
        "app.utils.fichiers",
        "_EXTENSIONS_IMAGE",
        "le motif d'un nom ou d'une URL de fichier qui s'affiche en vignette (#2764)",
    ),
    "prefixeStockage": Constante(
        "app.utils.fichiers",
        "_PREFIXE_UUID",
        "le préfixe technique d'un fichier stocké, à retirer pour afficher son nom (#2764)",
    ),
    "famillesFichiers": Constante(
        "app.utils.fichiers",
        "FAMILLES",
        "par famille de téléversement : types acceptés et leur extension, extensions, "
        "plafond en Mo (#2764)",
    ),
    "typesNotification": Constante(
        "app.utils.types_notification",
        "TYPES_NOTIFICATION",
        "par type de notification de la cloche : son pictogramme (catalogue icones-svg.json) "
        "et son libellé pour un lecteur d'écran (#2802)",
    ),
    "typeNotificationParDefaut": Constante(
        "app.utils.types_notification",
        "TYPE_PAR_DEFAUT",
        "le pictogramme et le libellé d'un type de notification inconnu de l'app (#2802)",
    ),
    "appareilsParCanal": Constante(
        "app.utils.canaux_audience",
        "APPAREILS_PAR_CANAL",
        "les classes d'appareil qu'un client peut déclarer à /telemetry/collect (`appareil`), "
        "par canal d'accès — jamais un modèle ni une version de système (#2774)",
    ),
    "modesSaisie": Constante(
        "app.utils.saisie_affaire",
        "MODES",
        "les modes de saisie d'un dossier que le serveur enregistre, dans l'ordre (#2686)",
    ),
    "sectionsDeBase": Constante(
        "app.utils.saisie_affaire",
        "SECTIONS_DE_BASE",
        "les sections que la saisie Essentielle montre toujours, quelle que soit la "
        "catégorie (#2686)",
    ),
    "sectionsEssentiellesParCategorie": Constante(
        "app.utils.saisie_affaire",
        "SECTIONS_ESSENTIELLES_PAR_CATEGORIE",
        "ce que chaque catégorie ajoute aux sections de base en saisie Essentielle ; une "
        "catégorie absente n'ajoute rien (#2686)",
    ),
    "noteMin": Constante("app.utils.avis", "NOTE_MIN", "la note la plus basse d'un avis"),
    "noteMax": Constante("app.utils.avis", "NOTE_MAX", "la note la plus haute d'un avis"),
    "noteRemarque": Constante(
        "app.utils.avis", "NOTE_REMARQUE", "sous cette note, l'avis dit ce qui a manqué"
    ),
    "notePubliable": Constante(
        "app.utils.avis",
        "NOTE_PUBLIABLE",
        "à partir de cette note, l'auteur dit s'il accepte que l'avis paraisse",
    ),
    "cheminsDuManuel": Constante(
        "app.utils.manuel_pdf",
        "CHEMINS_DU_MANUEL",
        "par langue d'interface, le chemin du manuel utilisateur en ligne, à joindre à "
        "l'adresse du site (#3355)",
    ),
}

#: Une constante retirée, ou dont le type change, s'ANNONCE ici : nom → (ticket, raison).
#: Une annonce qui ne sert plus (la constante est toujours publiée sous ce type) échoue.
RETRAITS_CONSTANTES: dict[str, tuple[str, str]] = {}


def en_json(valeur):
    """Un ensemble devient une liste TRIÉE (l'ordre d'un `frozenset` n'en est pas un) ;
    un motif, son texte et sa casse (Swift et Kotlin le compilent tels quels) ; une
    dataclasse, ses champs."""
    if isinstance(valeur, re.Pattern):
        return {"motif": valeur.pattern, "ignorerCasse": bool(valeur.flags & re.IGNORECASE)}
    if dataclasses.is_dataclass(valeur) and not isinstance(valeur, type):
        return {f.name: en_json(getattr(valeur, f.name)) for f in dataclasses.fields(valeur)}
    if isinstance(valeur, (set, frozenset)):
        return sorted(valeur)
    if isinstance(valeur, dict):
        return {k: en_json(v) for k, v in valeur.items()}
    if isinstance(valeur, (list, tuple)):
        return [en_json(v) for v in valeur]
    if isinstance(valeur, (str, int, float, bool)) or valeur is None:
        return valeur
    raise TypeError(f"{type(valeur).__name__} ne se publie pas")


def lire(constantes: dict[str, Constante] = CONSTANTES) -> dict:
    """Chaque constante, lue dans son module. Une constante absente lève en la nommant."""
    sortie = {}
    for nom in sorted(constantes):
        c = constantes[nom]
        module = importlib.import_module(c.module)
        if not hasattr(module, c.nom):
            raise LookupError(f"{nom} : {c.module}.{c.nom} n'existe plus")
        sortie[nom] = {
            "source": f"api/{c.module.replace('.', '/')}.py#{c.nom}",
            "quoi": c.quoi,
            "valeur": en_json(getattr(module, c.nom)),
        }
    return sortie


def type_de(valeur) -> str:
    """La FORME d'une valeur publiée : son type, et celui des valeurs d'un objet."""
    if isinstance(valeur, dict):
        return "objet{" + ",".join(f"{k}:{type_de(v)}" for k, v in sorted(valeur.items())) + "}"
    if isinstance(valeur, list):
        return "liste"
    return type(valeur).__name__


def compatible(ancienne, nouvelle) -> bool:
    """PURE. Une app générée sur `ancienne` lit-elle encore `nouvelle` ?

    Même forme, ou un objet qui garde chacune de ses clés, chacune lisible : une
    clé AJOUTÉE est un ajout (un type de notification neuf, que l'app connaît par
    son défaut, #2789), jamais un changement de forme.
    """
    if isinstance(ancienne, dict) and isinstance(nouvelle, dict):
        return all(k in nouvelle and compatible(v, nouvelle[k]) for k, v in ancienne.items())
    return type_de(ancienne) == type_de(nouvelle)


def _rompues(ancien: dict, nouveau: dict) -> set[str]:
    """Les entrées retirées, ou qu'une app générée avant ne lirait plus.

    L'entrée ENTIÈRE se compare : une constante (`source`, `quoi`, `valeur`) comme un
    terme du glossaire (`fr`, `en`, `quoi`, `contrat/glossaire`, #3296) — un texte qui
    reste un texte est lisible, seule la forme compte.
    """
    return {
        nom for nom, t in ancien.items() if nom not in nouveau or not compatible(t, nouveau[nom])
    }


def refus(ancien: dict, nouveau: dict, annonces: dict = RETRAITS_CONSTANTES) -> list[str]:
    """Les retraits et changements de forme NON annoncés, et les annonces qui ne servent plus."""
    ecarts = _rompues(ancien, nouveau)
    messages = [
        f"{n} : retirée ou de forme changée, sans annonce" for n in sorted(ecarts - set(annonces))
    ]
    messages += [f"{n} : annoncée, mais rien n'est retiré" for n in sorted(set(annonces) - ecarts)]
    return messages


def version_suivante(version: str, ancien: dict, nouveau: dict) -> str:
    """Majeure sur un retrait (annoncé), mineure sur tout autre écart, sinon la même."""
    majeure, mineure, _ = (int(x) for x in version.split("."))
    if _rompues(ancien, nouveau):
        return f"{majeure + 1}.0.0"
    if ancien != nouveau:
        return f"{majeure}.{mineure + 1}.0"
    return version


def texte(version: str, entrees: dict, cle: str = "constantes", format_: int = FORMAT) -> str:
    return (
        json.dumps(
            {"format": format_, "version": version, cle: entrees},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )


def juger_reference(
    reference: Path,
    courant: dict,
    *,
    cle: str,
    annonces: dict,
    commande: str,
    format_: int,
    ecrire: bool = False,
) -> list[str]:
    """Le contrôle et l'écriture d'une référence publiée aux apps : rend les messages
    d'échec (vide = conforme). Une pour les constantes, une pour le glossaire (#3296)."""
    lue = json.loads(reference.read_text(encoding="utf-8")) if reference.exists() else None
    if lue is None and not ecrire:
        return [f"{reference.name} absente : {commande}"]
    ancien = (lue or {}).get(cle, {})
    messages = refus(ancien, courant, annonces)
    if messages:
        return messages
    version = version_suivante(lue["version"], ancien, courant) if lue else "1.0.0"
    attendu = texte(version, courant, cle, format_)
    if ecrire:
        reference.write_text(attendu, encoding="utf-8")
        return []
    if reference.read_text(encoding="utf-8") != attendu:
        return [f"{reference.name} n'est pas ce que le code produit : {commande}"]
    return []


def juger(ecrire: bool = False) -> list[str]:
    """Les constantes : le contrôle et l'écriture de `constantes-clients.json`."""
    return juger_reference(
        REFERENCE,
        lire(),
        cle="constantes",
        annonces=RETRAITS_CONSTANTES,
        commande=ECRIRE,
        format_=FORMAT,
        ecrire=ecrire,
    )
