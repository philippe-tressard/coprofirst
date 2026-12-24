"""Les versions des apps EN CIRCULATION, et le contrat que chacune a compilé (#2744).

## Pourquoi

Le serveur se déploie plusieurs fois par jour ; une app installée ne se met pas à
jour. L'iOS 1.0 restera des mois sur des iPhone : une route ou un champ qu'elle
emploie, retiré ou rendu incompatible, la casse chez les gens — et aucune nouvelle
version de l'app ne le rattrape à temps. `RETRAITS` (`retraits.py`) annonce un retrait
avant de le faire ; il ne sait pas qu'une app publiée s'en sert encore.

## La règle (arbitrée le 15/11/2026, socle `standards/09` §8 règle 4)

Rien de ce que le contrat d'une version publiée promettait ne disparaît ni ne change
de façon incompatible — opération, champ de réponse, entrée requise neuve —, tant
que cette version circule. Le jugement est celui du contrat lui-même
(`inventaire.comparer`), contre le contrat FIGÉ de chaque version :
`circulation/<app>-<version>.json`, la référence du serveur à son plancher, à l'octet
(`git show <plancher>:api/app/contrat/reference.json`), augmenté de ce que la version
GREFFE au-dessus de son plancher, figé à part (`<app>-<version>.au-dessus.json`,
`greffe.py`, #3722, #3748). Ce que ce juge ne voit pas est déclaré, et vérifié aveugle :
`inventaire.LIMITES` (#2970).

## Ce qui est « publié » (#2919, tranché le 23/11/2026)

Toute version qu'un magasin distribue hors du poste de développement : la production
(App Store, Google Play), et AUSSI une piste de test fermée — ses testeurs ont l'app
installée et ne la mettent pas à jour à volonté. Chaque version distribuée porte dans
le dépôt de son app une étiquette `vX.Y.Z` ; une étiquette sans entrée ici (ni dans
`SORTIES`) fait échouer la CI : `api/scripts/check_versions_en_circulation.py`, qui
vérifie aussi que chaque contrat figé est bien la référence de son plancher.

## Quand une version sort (#2970, #2994)

Une version ne sort que par une entrée de `SORTIES`, datée, avec sa preuve — comme
`preuve` à l'ajout —, et pour l'un des deux motifs de `versions_minimales.MOTIFS` :

- une version de TEST, quand sa piste ne la distribue plus (testeurs passés à la
  suivante) ;
- une version de PRODUCTION, quand elle est sous la version minimale que le serveur
  SERT à son app (`GET /config`, `versions_minimales`) depuis au moins
  `DELAI_SORTIE_JOURS`, et qu'elle lisait cette version minimale (elle invitait à la
  mise à jour). Tranché le 24/11/2026 par délégation, l'option la plus sûre : aucune
  donnée nouvelle n'est collectée (ni version d'app dans la télémétrie, ni chaîne
  User-Agent, `utils/canaux_audience`). Une version qui ne lit pas la version
  minimale — l'iOS 1.0 à 1.3, l'Android 0.8.173 — ne sort donc jamais.

Une dérogation se DÉCLARE, datée, avec sa raison et son échéance — jamais à la main
dans une PR. Une dérogation qui ne sert plus, ou échue, fait échouer le contrôle.
🔒 `tests/test_contrat_versions_en_circulation.py`, dans la suite pytest (requise).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from app.contrat import greffe as gr
from app.contrat import inventaire as inv
from app.contrat.greffe import Greffe
from app.utils import horloge

DOSSIER = Path(__file__).with_name("circulation")

#: Les dépôts des apps qui lisent le contrat — ceux dont les étiquettes se relisent.
APPS = ("coprofirst-ios", "coprofirst-android")

#: Une étiquette de version distribuée ; les autres (`archive/…`) ne disent rien.
ETIQUETTE_VERSION = re.compile(r"^v\d+\.\d+\.\d+$")


@dataclass(frozen=True)
class VersionPubliee:
    app: str  #: le dépôt de l'app
    version: str  #: sa version publiée
    plancher: str  #: la version du serveur sur laquelle elle s'est générée
    preuve: str  #: où se lit ce plancher
    etiquette: str  #: l'étiquette `vX.Y.Z` qui la marque dans le dépôt de l'app
    canal: str  #: le magasin et la piste qui la distribuent
    #: Elle lit `version_minimale_<app>` de `GET /config` et invite à la mise à jour.
    lit_version_minimale: bool = False
    #: Ce qu'elle greffe au-dessus de son plancher, recopié de son dépôt à l'étiquette
    #: (`greffe.py`) ; figé dans `fichier_greffes`.
    greffes: tuple[Greffe, ...] = ()

    @property
    def nom(self) -> str:
        return f"{self.app} {self.version}"

    @property
    def fichier(self) -> Path:
        return DOSSIER / f"{self.app}-{self.version}.json"

    @property
    def fichier_greffes(self) -> Path:
        return DOSSIER / f"{self.app}-{self.version}.au-dessus.json"


@dataclass(frozen=True)
class VersionSortie:
    app: str
    etiquette: str
    le: str  #: « JJ/MM/AAAA »
    preuve: str  #: ce qui montre qu'elle n'est plus distribuée ni employée
    motif: str  #: l'un de `versions_minimales.MOTIFS`
    lisait_version_minimale: bool = False  #: recopié de son entrée en circulation


EN_CIRCULATION: tuple[VersionPubliee, ...] = (
    VersionPubliee(
        "coprofirst-ios",
        "1.0",
        "v3.89.0",
        "`scripts/generateurs/_plancher.py` de coprofirst-ios au commit f8bba99, qui "
        "constate la publication de la 1.0 (App Store)",
        "v1.0.0",
        "App Store",
        #  Relues hors du client (`Relecture.auDessusDuPlancher`), relevées à l'étiquette
        #  v1.0.0 (#3748) : les prestataires d'une affaire (contrat 1.28.0, #181), le
        #  remplacement d'un contrat (1.29.0, #185), l'issue d'une correction (1.30.0, #187).
        greffes=(
            Greffe(
                "v3.90.0",
                reponses=tuple(
                    f"{op} → {racine}{c}"
                    for op, racine in (("GET /tickets", "$[]."), ("GET /tickets/{ticket_id}", "$."))
                    for c in (
                        "prestataires",
                        "prestataires[]",
                        "prestataires[].id",
                        "prestataires[].nom",
                        "peut_changer_prestataires",
                    )
                ),
            ),
            Greffe(
                "v3.91.0",
                reponses=tuple(
                    f"GET /prestataires/contrats → $[].{c}"
                    for c in ("resilie_le", "resilie", "remplace_par", "remplace", "remplace[]")
                )
                + tuple(
                    f"GET /prestataires/contrats → $[].{lien}.{c}"
                    for lien in ("remplace_par", "remplace[]")
                    for c in (
                        "id",
                        "libelle",
                        "prestataire_id",
                        "prestataire_nom",
                        "date_debut",
                        "resilie_le",
                    )
                ),
            ),
            Greffe(
                "v3.91.1",
                reponses=tuple(
                    f"PATCH /tickets/{{ticket_id}}/evolutions/{{evol_id}} → $.{c}"
                    for c in (
                        "affaire_suivie",
                        "affaire_suivie_libelle",
                        "etat_propose",
                        "etat_propose_libelle",
                    )
                ),
            ),
        ),
    ),
    VersionPubliee(
        "coprofirst-ios",
        "1.1",
        "v3.103.0",
        "`scripts/generateurs/_plancher.py` à l'étiquette v1.1.0 de coprofirst-ios "
        '(`VERSION = "v3.103.0"`, contrat 2.0.0) ; en ligne sur l\'App Store le '
        "18/11/2026 (coprofirst-ios#263)",
        "v1.1.0",
        "App Store",
    ),
    VersionPubliee(
        "coprofirst-ios",
        "1.2",
        "v3.126.5",
        "`scripts/generateurs/_plancher.py` à l'étiquette v1.2.0 de coprofirst-ios "
        '(`VERSION = "v3.126.5"`, contrat 2.14.0, commit 8d1121d) ; soumise à la '
        "revue de l'App Store le 28/11/2026, iPhone, iPad et Apple Watch, sans "
        "l'Apple TV (coprofirst-ios#427)",
        "v1.2.0",
        "App Store",
    ),
    VersionPubliee(
        "coprofirst-ios",
        "1.3",
        "v3.126.10",
        "`scripts/generateurs/_plancher.py` à l'étiquette v1.3.0 de coprofirst-ios "
        '(`VERSION = "v3.126.10"`, contrat 2.14.0, commit 0418e48) ; build 4 soumise '
        "à la revue de l'App Store le 30/11/2026, Apple TV seule (#3208)",
        "v1.3.0",
        "App Store",
        #  Ses portes (`AU_DESSUS_DU_PLANCHER` de `scripts/generateurs/contrat.py` à
        #  l'étiquette) et ce qu'elle relit hors du client (#3748) : la TV du compte lit le
        #  Fil, la cloche et la Communauté, et mesure l'audience, par son jeton (2.19.0).
        greffes=(
            Greffe(
                "v3.128.0",
                ("/tickets/{ticket_id}/agenda",),
                reponses=("GET /tickets/{ticket_id} → $.agenda_propose",),
            ),
            Greffe("v3.130.0", reponses=("GET /flux → $.items[].registre",)),
            Greffe(
                "v3.131.0",
                ("/televisions", "/televisions/{television_id}"),
                reponses=("POST /ecrans/appairage/jeton → $.portee",),
            ),
            Greffe(
                "v3.132.0",
                jetons=(
                    "GET /annonces",
                    "GET /flux",
                    "GET /idees",
                    "GET /notifications",
                    "GET /sondages",
                    "POST /telemetry/collect",
                ),
            ),
        ),
    ),
    VersionPubliee(
        "coprofirst-ios",
        "1.4",
        "v3.158.1",
        "`scripts/generateurs/_plancher.py` à l'étiquette v1.4.0 de coprofirst-ios "
        '(`VERSION = "v3.158.1"`, contrat 3.15.0, commit b21396a, sans greffe) ; '
        "build 7 soumise à la revue de l'App Store (#3728)",
        "v1.4.0",
        "App Store",
    ),
    VersionPubliee(
        "coprofirst-android",
        "0.8.173",
        "v3.109.0",
        "`contrat/plancher.env` à l'étiquette v0.8.173 de coprofirst-android "
        "(`PLANCHER=v3.109.0`, contrat 2.4.0), « soumise au Play Store »",
        "v0.8.173",
        "Google Play, test fermé",
    ),
    VersionPubliee(
        "coprofirst-android",
        "0.8.336",
        "v3.155.0",
        "`contrat/plancher.env` à l'étiquette v0.8.336 de coprofirst-android "
        "(`PLANCHER=v3.155.0`, contrat 3.11.0, commit 24efc4b) ; envoyée à l'examen "
        "de Google sur la piste Alpha (test fermé) le 18/12/2026 (#3717). Sa greffe "
        "(`AU_DESSUS`, `GREFFES`, `CHAMPS` du même fichier) est figée à part (#3722)",
        "v0.8.336",
        "Google Play, test fermé",
        greffes=(
            Greffe(
                "v3.158.1",
                ("/acces/admin/constats-telecommandes",),
                (
                    "AccesAdminOut.exception_cs",
                    "AccesAdminOut.commentaire",
                    "AccesAdminOut.prestataire_id",
                    "AccesAdminOut.modifie_le",
                    "Constat.objets",
                ),
            ),
        ),
    ),
    VersionPubliee(
        "coprofirst-android",
        "0.8.339",
        "v3.158.1",
        "`contrat/plancher.env` à l'étiquette v0.8.339 de coprofirst-android "
        "(`PLANCHER=v3.158.1`, contrat 3.15.0, sans greffe au-dessus du plancher, "
        "commit de0b768) ; envoyée sur la piste de test fermé du Play Store (#3727)",
        "v0.8.339",
        "Google Play, test fermé",
    ),
    VersionPubliee(
        "coprofirst-android",
        "0.8.352",
        "v4.5.0",
        "`contrat/plancher.env` à l'étiquette v0.8.352 de coprofirst-android "
        "(`PLANCHER=v4.5.0`, contrat 3.16.0, commit 88fb971) ; envoyée sur la piste de "
        "test fermé du Play Store le 21/12/2026 (#3838). Sa greffe (`AU_DESSUS`, `GREFFES`, "
        "`CHAMPS` du même fichier) est figée à part",
        "v0.8.352",
        "Google Play, test fermé",
        greffes=(
            Greffe(
                "v4.7.0",
                (
                    "/tickets/{ticket_id}/reclassement",
                    "/acces/{type_cle}/{objet_id}/personne-exterieure",
                ),
                (
                    "AccesPorteur.personne_exterieure",
                    "AccesPorteur.peut_confier",
                    "AccesAdminOut.personne_exterieure",
                    "AccesAdminOut.peut_confier",
                ),
            ),
        ),
    ),
    VersionPubliee(
        "coprofirst-android",
        "0.8.365",
        "v4.5.0",
        "`contrat/plancher.env` à l'étiquette v0.8.365 de coprofirst-android "
        "(`PLANCHER=v4.5.0`, contrat 3.16.0, commit 51857933) ; contrôlée pour la piste de "
        "test fermé du Play Store le 23/12/2026 (#3938). Sa greffe (`AU_DESSUS`, `GREFFES`, "
        "`CHAMPS` du même fichier) est figée à part",
        "v0.8.365",
        "Google Play, test fermé",
        greffes=(
            Greffe(
                "v4.18.0",
                (
                    "/tickets/{ticket_id}/reclassement",
                    "/acces/{type_cle}/{objet_id}/personne-exterieure",
                    "/bailleur/baux-du-conseil",
                    "/bailleur/arrivants",
                    "/bailleur/arrivants/{bail_id}",
                    "/bailleur/arrivants/{bail_id}/terminer",
                    "/auth/passkeys/connexion/defi",
                    "/auth/passkeys/connexion",
                ),
                (
                    "AccesPorteur.personne_exterieure",
                    "AccesPorteur.peut_confier",
                    "AccesAdminOut.personne_exterieure",
                    "AccesAdminOut.peut_confier",
                    "TicketRead.nombre_suites",
                    "AccesPorteur.note_occupant",
                    "AccesPorteur.modifie_le",
                    "AccesAdminOut.note_occupant",
                    "UserRead.passkey_a_enregistrer",
                    "UserRead.passkey_exigee",
                ),
            ),
        ),
    ),
    VersionPubliee(
        "coprofirst-android",
        "0.8.378",
        "v4.5.0",
        "`contrat/plancher.env` à l'étiquette v0.8.378 de coprofirst-android "
        "(`PLANCHER=v4.5.0`, contrat 3.16.0, commit 6e9641bf) ; contrôlée pour la piste de "
        "test fermé du Play Store le 24/12/2026 (#4007). Sa greffe (`AU_DESSUS`, `GREFFES`, "
        "`CHAMPS` du même fichier) est figée à part",
        "v0.8.378",
        "Google Play, test fermé",
        greffes=(
            Greffe(
                "v4.31.0",
                (
                    "/tickets/{ticket_id}/reclassement",
                    "/acces/{type_cle}/{objet_id}/personne-exterieure",
                    "/bailleur/baux-du-conseil",
                    "/bailleur/arrivants",
                    "/bailleur/arrivants/{bail_id}",
                    "/bailleur/arrivants/{bail_id}/terminer",
                    "/bailleur/arrivants/{bail_id}/acces",
                    "/bailleur/arrivants/{bail_id}/remettre-acces",
                    "/bailleur/arrivants/{bail_id}/rendre-acces",
                    "/bailleur/arrivants/{bail_id}/acces/historique",
                    "/bailleur/arrivants/{bail_id}/bienvenue",
                    "/auth/passkeys/connexion/defi",
                    "/auth/passkeys/connexion",
                    "/admin/fiches/recherche",
                    "/admin/fiches/personnes/{compte_id}",
                    "/admin/fiches/lots/{lot_id}",
                    "/admin/fiches/sans-compte/{reference}",
                    "/bailleur/acces-des-baux",
                    "/bailleur/acces-des-baux-du-conseil",
                    "/bailleur/baux/{bail_id}/acces/historique",
                    "/bailleur/baux/{bail_id}/historique",
                    "/bailleur/arrivants/{bail_id}/historique",
                    "/bailleur/mes-locations/{bail_id}/historique",
                    "/bailleur/baux-supprimes",
                    "/bailleur/baux-supprimes-du-conseil",
                    "/bailleur/mes-locations-supprimees",
                    "/bailleur/mes-locations",
                ),
                (
                    "AccesPorteur.personne_exterieure",
                    "AccesPorteur.peut_confier",
                    "AccesAdminOut.personne_exterieure",
                    "AccesAdminOut.peut_confier",
                    "TicketRead.nombre_suites",
                    "AccesPorteur.note_occupant",
                    "AccesPorteur.modifie_le",
                    "AccesAdminOut.note_occupant",
                    "UserRead.passkey_a_enregistrer",
                    "UserRead.passkey_exigee",
                    "BailOut.locataire_cle",
                    "BailUpdate.date_entree",
                    "BailOut.date_entree_connue",
                    "BailLocataireOut.date_entree_connue",
                    "AccesAdminOut.locataire_nom",
                    "LotRead.nom_courant",
                    "LotRead.designation_reglement",
                    "BailLocataireOut.lot_nom",
                ),
                facultatifs=(
                    "BailArrivantOut.locataire_cle",
                    "BailOut.locataire_cle",
                    "AffaireFiche.auteur",
                ),
            ),
        ),
    ),
)

#: Les versions qui ne circulent plus, et la preuve qui l'établit (voir « Quand une
#: version sort »). Son étiquette reste dans le dépôt de l'app : elle se lit ici.
SORTIES: tuple[VersionSortie, ...] = ()

#: (nom de la version, cible) → (date, raison, échéance « AAAA-MM-JJ »). Une cible :
#: `GET /x`, `GET /x → $.champ` ou `GET /x ← corps.champ` (`inventaire.comparer`).
DEROGATIONS: dict[tuple[str, str], tuple[str, str, str]] = {}


def contrat_fige(version: VersionPubliee) -> dict:
    return json.loads(version.fichier.read_text(encoding="utf-8"))


def greffes_figees(version: VersionPubliee) -> list[dict]:
    if not version.greffes:
        return []
    return json.loads(version.fichier_greffes.read_text(encoding="utf-8"))["greffes"]


def contrat_promis(version: VersionPubliee) -> dict[str, dict]:
    """Ce que la version compile : le figé de son plancher, augmenté de ses greffes."""
    return gr.promis(contrat_fige(version)["operations"], greffes_figees(version))


def ruptures(
    courant: dict[str, dict],
    versions: tuple[VersionPubliee, ...] = EN_CIRCULATION,
    derogations: dict[tuple[str, str], tuple[str, str, str]] | None = None,
    aujourd_hui: date | None = None,
) -> list[str]:
    """Ce que le contrat courant casse d'une version en circulation, sans dérogation
    valide ; et les dérogations qui ne servent plus ou sont échues. Vide = conforme."""
    derogations = DEROGATIONS if derogations is None else derogations
    aujourd_hui = aujourd_hui or horloge.aujourd_hui()
    messages, servies = [], set()
    for v in versions:
        ecarts = inv.comparer(contrat_promis(v), courant)
        for cible in ecarts.retraits + ecarts.exigences:
            cle = (v.nom, cible)
            if cle in derogations:
                servies.add(cle)
            else:
                messages.append(f"{v.nom} : {cible} — la version publiée s'en sert peut-être")
    for cle, (_, _, echeance) in derogations.items():
        if cle not in servies:
            messages.append(f"dérogation {cle} : ne sert plus — la retirer")
        elif date.fromisoformat(echeance) < aujourd_hui:
            messages.append(f"dérogation {cle} : échue le {echeance}")
    return messages


def etiquettes_non_declarees(
    etiquettes: dict[str, list[str]],
    versions: tuple[VersionPubliee, ...] | None = None,
    sorties: tuple[VersionSortie, ...] | None = None,
) -> list[str]:
    """PURE. `etiquettes` : les étiquettes lues dans le dépôt de chaque app de `APPS`.

    Rend les écarts : une étiquette de version sans entrée (ni en circulation, ni
    sortie) ; une entrée dont l'étiquette n'existe pas (déclaration inventée ou
    mal recopiée) ; une version déclarée deux fois. Vide = conforme.
    """
    versions = EN_CIRCULATION if versions is None else versions
    sorties = SORTIES if sorties is None else sorties
    declarees = [(v.app, v.etiquette) for v in versions] + [(s.app, s.etiquette) for s in sorties]
    messages = [
        f"{a} {e} : déclarée deux fois"
        for a, e in sorted(set(declarees))
        if declarees.count((a, e)) > 1
    ]
    for app in APPS:
        lues = {e for e in etiquettes.get(app, []) if ETIQUETTE_VERSION.match(e)}
        connues = {e for a, e in declarees if a == app}
        messages += [
            f"{app} {e} : étiquette d'une version distribuée, sans entrée dans "
            "EN_CIRCULATION ni SORTIES (app/contrat/circulation.py)"
            for e in sorted(lues - connues)
        ]
        messages += [
            f"{app} {e} : déclarée, mais aucune étiquette ne la porte"
            for e in sorted(connues - lues)
        ]
    return messages
