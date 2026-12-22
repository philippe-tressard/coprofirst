"""Rattraper ce que les comptes supprimés AVANT #3805 ont laissé (#3832).

Depuis v4.14.3, la suppression d'un compte délie les colonnes qui le désignent sans clé
étrangère (`suppression_compte.COMPTES_SANS_CLE`) et efface ses fichiers. Elle ne
touche pas ce que les suppressions d'avant ont laissé :

- un **identifiant orphelin** dans une colonne `DELIEE` — une valeur qui ne désigne
  plus aucun compte, et qu'une sauvegarde restaurée relierait à nouveau à la personne ;
- un **fichier sans porteur** — une photo de profil (`avatars/`), une photo de petite
  annonce (`annonces/`) qu'aucune ligne ne cite plus (`photos.citations`) ;
- une **clé sans fichier** — la ligne `fichier_recu` d'un fichier effacé avant #3888, qui
  garde sa clé en clair, souvent le nom du fichier envoyé (`cles_sans_fichier`).

## Une commande, pas une migration

Une migration s'appliquerait au déploiement, sans mode à blanc ni accord, et ne
touche pas au disque. La commande est **à blanc par défaut** : elle compte, et ne
change rien. `--appliquer` vide les identifiants et efface les fichiers — sur
l'accord écrit de l'administrateur de la copropriété. Elle se relance sans effet :
ce qu'elle a rattrapé n'est plus orphelin.

```bash
docker compose exec -T -u app api python -m app.utils.restes_comptes_supprimes
docker compose exec -T -u app api python -m app.utils.restes_comptes_supprimes --appliquer
```

## Ce qui n'est jamais effacé

- un fichier **récent** (moins de `AGE_MINIMUM_HEURES`) : une photo s'écrit avant
  la ligne qui la cite, un envoi en cours paraîtrait orphelin ;
- **aucun fichier** dès qu'une valeur en base est illisible (`photos.citations`) :
  ce qu'elle cite, on ne le sait pas — la passe le dit, et n'efface que les
  identifiants.

Chaque passage, à blanc ou non, laisse une ligne au journal de sécurité : des
nombres, jamais un nom ni une clé de fichier (celle d'une photo de profil porte
souvent le nom de la personne). 🔒 `test_restes_comptes_supprimes.py`.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta

from sqlalchemy import delete, exists, func, select, update
from sqlmodel import Session, SQLModel

from app.models.fichiers_recus import FichierRecu
from app.utils import horloge
from app.utils.fichiers_sans_porteur import dossier, fichiers_du_volume
from app.utils.journal_securite import journaliser_securite
from app.utils.photos import citations
from app.utils.stockage import stockage
from app.utils.suppression_compte import COMPTES_SANS_CLE, DELIEE

#: Les dossiers dont un fichier n'a de sens que cité — et ce qui le cite.
DOSSIERS = {
    "avatars": "une photo de profil, citée par `utilisateur.photo_url`",
    "annonces": "une photo de petite annonce, citée par `petite_annonce.photos_json`",
}

#: Un fichier plus jeune est épargné : son envoi est peut-être en cours.
AGE_MINIMUM_HEURES = 24


def _orphelins(table: str, colonne: str):
    t, u = SQLModel.metadata.tables[table], SQLModel.metadata.tables["utilisateur"]
    return t, t.c[colonne].isnot(None) & ~exists().where(u.c.id == t.c[colonne])


def _fichiers(cles_citees: set[str], maintenant: datetime) -> tuple[list[str], int]:
    """Les clés sans porteur des `DOSSIERS`, et le nombre de fichiers récents épargnés."""
    sans_porteur, recents = [], 0
    for cle, _chemin, ecrit in fichiers_du_volume(stockage().racine, DOSSIERS):
        if cle in cles_citees:
            continue
        if maintenant - ecrit < timedelta(hours=AGE_MINIMUM_HEURES):
            recents += 1
        else:
            sans_porteur.append(cle)
    return sans_porteur, recents


def _cles_sans_fichier(session: Session, maintenant: datetime) -> list[int]:
    """Les lignes `fichier_recu` dont le fichier n'est plus sur ce volume — sauf les récentes :
    un envoi en cours note son auteur avant d'écrire."""
    st, limite = stockage(), maintenant - timedelta(hours=AGE_MINIMUM_HEURES)
    lignes = session.execute(select(FichierRecu.id, FichierRecu.cle, FichierRecu.cree_le))
    return [i for i, cle, cree_le in lignes if cree_le < limite and not st.existe(cle)]


def rattraper(
    session: Session, *, appliquer: bool = False, maintenant: datetime | None = None
) -> dict:
    """Mesure — et, si `appliquer`, rattrape — ce que les comptes supprimés ont laissé.

    Rend le compte rendu : des nombres par colonne et par dossier, jamais une clé.
    """
    maintenant = maintenant or horloge.maintenant()
    identifiants: dict[str, int] = {}
    for (table, colonne), traitement in COMPTES_SANS_CLE.items():
        if traitement != DELIEE:
            continue
        t, orphelin = _orphelins(table, colonne)
        if appliquer:
            n = session.execute(update(t).where(orphelin).values({colonne: None})).rowcount
        else:
            n = session.execute(select(func.count()).select_from(t).where(orphelin)).scalar_one()
        identifiants[f"{table}.{colonne}"] = n
    sans_fichier = _cles_sans_fichier(session, maintenant)
    identifiants_fichier_recu = len(sans_fichier)
    if appliquer:
        if sans_fichier:
            session.execute(delete(FichierRecu.__table__).where(FichierRecu.id.in_(sans_fichier)))
        session.commit()

    cles_citees, illisibles = citations(session)
    sans_porteur, recents = _fichiers(cles_citees, maintenant)
    rendu = {
        "mode": "appliqué" if appliquer else "à blanc",
        "identifiants": identifiants,
        "fichiers": {nom: sum(dossier(c) == nom for c in sans_porteur) for nom in DOSSIERS},
        "fichiers_recents_epargnes": recents,
        "cles_sans_fichier": identifiants_fichier_recu,
        "valeurs_illisibles": illisibles,
        "fichiers_effaces": 0,
        "fichiers_en_echec": 0,
    }
    try:
        if appliquer and not illisibles:
            st = stockage()
            for cle in sans_porteur:
                try:
                    st.supprimer(cle)
                    rendu["fichiers_effaces"] += 1
                except OSError:
                    rendu["fichiers_en_echec"] += 1
    finally:
        #  Toujours écrit : les identifiants sont déjà vidés, la ligne date ce qui l'a été.
        journaliser_securite(
            "restes_comptes_rattrapes",
            detail=(
                f"{rendu['mode']} : {sum(identifiants.values())} identifiant(s), "
                f"{identifiants_fichier_recu} clé(s) sans fichier, "
                f"{len(sans_porteur)} fichier(s) sans porteur, {rendu['fichiers_effaces']} "
                f"effacé(s), {rendu['fichiers_en_echec']} en échec, {recents} récent(s), "
                f"{illisibles} illisible(s)"
            ),
        )
    return rendu


def _principal(arguments: list[str]) -> int:
    inconnus = [a for a in arguments if a != "--appliquer"]
    if inconnus:
        print(f"usage : python -m {__spec__.name} [--appliquer]", file=sys.stderr)
        return 2
    from app import contexte

    with contexte.nouvelle_session() as session:
        rendu = rattraper(session, appliquer="--appliquer" in arguments)
    print(json.dumps(rendu, ensure_ascii=False, indent=1))
    if rendu["valeurs_illisibles"] or rendu["fichiers_en_echec"]:
        print("Fichiers NON effacés : valeurs illisibles ou échecs (INCONNU).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    from app.utils import commande

    sys.exit(commande.lancer(_principal))
