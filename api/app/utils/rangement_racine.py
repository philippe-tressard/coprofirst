"""Retirer les copies restées à la racine du volume des fichiers (#4142) — à blanc par défaut.

La racine garde des doubles de fichiers rangés au privé, que plus rien ne désigne — sans doute
une copie du passage au dossier privé, sans retrait de l'original. La règle d'accès la refuse à tous (`visibility/fichiers`), et
aucune tâche ne l'efface.

```bash
docker compose exec -T -u app api python -m app.utils.rangement_racine
docker compose exec -T -u app api python -m app.utils.rangement_racine --appliquer
```

Installation commune : ajouter `--copropriete <identifiant>`. `--appliquer` ne se lance que sur
l'accord écrit de l'administrateur de la copropriété : ce qui part ne revient que d'une sauvegarde.

## Ce qui protège un fichier — au moindre doute, il reste

- **Un jumeau identique dans le dossier privé** : même taille et même empreinte SHA-256, lues juste
  avant le retrait. Sans jumeau, le fichier de la racine est peut-être le seul.
- **Rien ne le désigne** : ni `photos.citations`, ni son adresse dans une valeur quelconque de la
  base (textes riches et réglages compris), ni son nom dans une colonne de clé — la trace de
  l'envoi (`fichier_recu.cle`) comprise. Les tables sont relues dans la base elle-même.
- **Une valeur illisible en base garde tout** : ce qu'elle cite, on ne le sait pas.
- **Une sauvegarde réussie** depuis moins de `SAUVEGARDE_MAX_HEURES` — elle porte le volume
  entier —, sans quoi `--appliquer` refuse avant d'avoir rien lu.

Seuls les fichiers posés DIRECTEMENT à la racine sont jugés ; un lien symbolique est sauté.

## Deux nœuds

Le retrait n'est PAS noté pour le pair (`utils/effacements`) : son rejeu efface sur la clé, sans
vérifier le jumeau sur SON volume. La copie de bascule n'efface rien et AJOUTE : un nœud nettoyé
seul se regarnit du pair. Appliquer sur le nœud actif, puis sur l'autre **pendant sa période
active suivante, avant qu'il recopie vers le premier** ; recompter jusqu'à zéro.

Les sauvegardes déjà faites gardent ces fichiers jusqu'à leur rotation.

Sortie et journal de sécurité : des nombres et des noms de colonnes, jamais un nom de fichier.
Code de sortie : 0 quand rien ne reste à la racine, ou que tout y est retirable à blanc ;
1 quand un fichier est gardé ou résiste ; 2 pour un usage refusé. 🔒 `test_rangement_racine.py`.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    Text,
    Time,
    cast,
    or_,
    select,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.utils.backup import REFUS_SANS_SAUVEGARDE, sauvegarde_recente
from app.utils.conservation_archive import empreinte_de
from app.utils.fichiers_sans_porteur import fichiers_du_volume
from app.utils.journal_securite import journaliser_securite
from app.utils.photos import citations
from app.utils.stockage import DOSSIER_PRIVE, CleInvalide, StockageDisque, stockage


#: Les types qui ne portent aucune adresse ; tout autre, inconnu compris, se relit.
_SANS_TEXTE = (Integer, Numeric, Boolean, Date, DateTime, Time, LargeBinary)


def _ecrits_en_base(session: Session, noms: set[str]) -> dict[str, str]:
    """Ceux des `noms` qu'une valeur de la base désigne, et la première « table.colonne » qui le
    fait. Une ADRESSE compte dans toute colonne ; le nom nu, dans une colonne de clé seulement
    (ailleurs, c'est un libellé). Les tables se relisent dans la base : un modèle non importé, ou
    une table sans modèle, ferait passer pour « non cité ».

    La base trie elle-même — seules les valeurs candidates remontent, par paquets : un grand
    journal ne tient pas dans la mémoire d'un Raspberry."""
    adresses = {n: (f"uploads/{n}", f"uploads/{quote(n)}") for n in noms}
    tables = MetaData()
    tables.reflect(bind=session.connection())
    trouves: dict[str, str] = {}
    for table in tables.tables.values():
        for colonne in table.columns:
            if isinstance(colonne.type, _SANS_TEXTE):
                continue
            de_cle = colonne.name == "cle" or colonne.name.endswith("_cle")
            texte = cast(colonne, Text)
            candidate = texte.contains("uploads")
            if de_cle:
                candidate = or_(candidate, texte.in_(noms))
            requete = select(colonne).where(candidate).execution_options(yield_per=200)
            for valeur in session.execute(requete).scalars():
                if isinstance(valeur, (dict, list)):
                    valeur = json.dumps(valeur, ensure_ascii=False)
                for nom, formes in adresses.items():
                    if (de_cle and valeur == nom) or any(f in str(valeur) for f in formes):
                        trouves.setdefault(nom, f"{table.name}.{colonne.name}")
    return trouves


def _prives_par_taille(racine: Path) -> dict[int, list[Path]]:
    """Les fichiers du dossier privé, rangés par taille — aucun si le dossier est un lien."""
    prives: dict[int, list[Path]] = collections.defaultdict(list)
    if not (racine / DOSSIER_PRIVE).is_symlink():
        for _cle, chemin, _ecrit in fichiers_du_volume(racine, (DOSSIER_PRIVE,)):
            prives[chemin.stat().st_size].append(chemin)
    return prives


def _a_un_jumeau(fichier: Path, prives: dict[int, list[Path]]) -> bool:
    memes = [p for p in prives.get(fichier.stat().st_size, ()) if not p.samefile(fichier)]
    if not memes:
        return False
    empreinte = empreinte_de(fichier)
    return any(empreinte_de(p) == empreinte for p in memes)


def ranger_la_racine(session: Session, *, appliquer: bool = False) -> dict:
    """Juge — et, si `appliquer`, retire — les fichiers de la racine. Rend des nombres."""
    racine = stockage().racine
    fichiers = [f for f in sorted(racine.iterdir()) if f.is_file() and not f.is_symlink()]
    citees, illisibles = citations(session)
    ecrits = _ecrits_en_base(session, {f.name for f in fichiers}) if fichiers else {}
    prives = _prives_par_taille(racine)
    rendu = {
        "mode": "appliqué" if appliquer else "à blanc",
        "fichiers": len(fichiers),
        "retirables": 0,
        "retires": 0,
        "sans_jumeau": 0,
        "cites": collections.Counter(),
        "en_echec": 0,
        "valeurs_illisibles": illisibles,
    }
    volume = StockageDisque(racine)  # sans note pour le pair : « Deux nœuds », plus haut
    try:
        for fichier in [] if illisibles else fichiers:
            if fichier.name in ecrits or fichier.name in citees:
                rendu["cites"][ecrits.get(fichier.name, "citations")] += 1
                continue
            try:
                if not _a_un_jumeau(fichier, prives):
                    rendu["sans_jumeau"] += 1
                    continue
                rendu["retirables"] += 1
                if appliquer:
                    volume.supprimer(fichier.name)
                    rendu["retires"] += 1
            except (OSError, CleInvalide):
                rendu["en_echec"] += 1
    finally:
        #  Toujours écrit, même interrompu : la ligne date ce qui a été retiré.
        journaliser_securite("racine_rangee", detail=_en_clair(rendu))
    return rendu


def _en_clair(r: dict) -> str:
    ou = ", ".join(f"{colonne} : {n}" for colonne, n in sorted(r["cites"].items()))
    return (
        f"{r['mode']} : {r['fichiers']} fichier(s) à la racine, {r['retirables']} retirable(s), "
        f"{r['retires']} retiré(s), {r['sans_jumeau']} sans jumeau, "
        f"{sum(r['cites'].values())} cité(s){f' ({ou})' if ou else ''}, "
        f"{r['en_echec']} en échec, {r['valeurs_illisibles']} valeur(s) illisible(s)"
    )


def _principal(arguments: list[str]) -> int:
    if any(a != "--appliquer" for a in arguments):
        print(f"usage : python -m {__spec__.name} [--appliquer]", file=sys.stderr)
        return 2
    appliquer = bool(arguments)
    from app import contexte

    with contexte.nouvelle_session() as session:
        if appliquer and not sauvegarde_recente(session):
            print(REFUS_SANS_SAUVEGARDE, file=sys.stderr)
            return 2
        try:
            rendu = ranger_la_racine(session, appliquer=appliquer)
        except (OSError, SQLAlchemyError) as exc:  # le message porte un chemin : son type suffit
            print(f"INTERROMPU ({type(exc).__name__}) : à relancer.", file=sys.stderr)
            return 1
    print("Appliqué." if appliquer else "À blanc : rien n'est effacé.")
    print(_en_clair(rendu))
    restent = rendu["fichiers"] - rendu["retires" if appliquer else "retirables"]
    if restent:
        print(f"PARTIEL : {restent} fichier(s) restent à la racine.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    from app.utils import commande

    sys.exit(commande.lancer(_principal))
