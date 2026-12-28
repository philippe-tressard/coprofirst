"""Les versions des apps EN CIRCULATION : la déclaration (#2744, #4007).

Une entrée par version distribuée, recopiée du dépôt de l'app à son étiquette. La règle —
ce qui est « publié », quand une version sort, ce qui la casse — vit dans `circulation`,
qui lit cette liste ; ce qu'une version greffe au-dessus de son plancher, dans `greffe` ;
les routes dépréciées qu'elle ne compile pas, dans `ecartees`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.contrat.greffe import Greffe

DOSSIER = Path(__file__).with_name("circulation")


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
    #: Les chemins dépréciés de son plancher qu'elle ne compile pas, recopiés de son dépôt à
    #: l'étiquette (`ECARTEES`, `ecartees.py`) : le contrat promis ne les porte plus.
    ecartees: tuple[str, ...] = ()

    @property
    def nom(self) -> str:
        return f"{self.app} {self.version}"

    @property
    def fichier(self) -> Path:
        return DOSSIER / f"{self.app}-{self.version}.json"

    @property
    def fichier_greffes(self) -> Path:
        return DOSSIER / f"{self.app}-{self.version}.au-dessus.json"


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
        "coprofirst-ios",
        "1.5",
        "v4.44.0",
        "`scripts/generateurs/_plancher.py` au commit que l'étiquette v1.5.0 de coprofirst-ios "
        'désignera (`VERSION = "v4.44.0"`, contrat 4.19.0) ; build 11, iPhone, iPad et Apple '
        "Watch, sans l'Apple TV ; déclarée avant sa soumission à l'App Store "
        "(coprofirst-ios#829, `annonces.py`)",
        "v1.5.0",
        "App Store",
        # Ses portes (`AU_DESSUS_DU_PLANCHER` de `scripts/generateurs/contrat.py`), et en `reponses`
        # ce qu'elle relit hors du client (`Relecture.auDessusDuPlancher`), sans porte.
        greffes=(
            Greffe("v4.45.0", ("/auth/app/session",)),
            Greffe("v4.46.2", reponses=("GET /auth/me → $.regle_autres_batiments_mail",)),
            Greffe(
                "v4.47.0",
                (
                    "/bailleur/baux/{bail_id}/annuler-sortie",
                    "/bailleur/arrivants/{bail_id}/annuler-sortie",
                ),
                reponses=("GET /reglement → $.avertissement_question",),
            ),
            Greffe(
                "v4.52.0",
                (
                    "/auth/mon-arrivee",
                    "/admin/utilisateurs/{utilisateur_id}/arrivee",
                    "/admin/utilisateurs/{utilisateur_id}/arrivee/traiter",
                    "/admin/utilisateurs/{utilisateur_id}/societe/confirmer",
                ),
            ),
            Greffe(
                "v4.55.0",
                reponses=(
                    "GET /acces/mes-vigiks → $[].personne_exterieure.masquee",
                    "GET /acces/mes-telecommandes → $[].personne_exterieure.masquee",
                    "GET /acces/admin/vigiks → $[].personne_exterieure.masquee",
                    "GET /acces/admin/telecommandes → $[].personne_exterieure.masquee",
                ),
            ),
            Greffe("v4.56.0", pages=("/espace-cs",)),
        ),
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
    VersionPubliee(
        "coprofirst-android",
        "0.8.400",
        "v4.38.0",
        "`contrat/plancher.env` au commit 4ecf4b40 de coprofirst-android, que l'étiquette "
        "v0.8.400 désignera (`PLANCHER=v4.38.0`, contrat 4.14.0) ; déclarée avant sa "
        "construction pour la piste de test fermé du Play Store (#4125, `annonces.py`). Sa "
        "greffe (`AU_DESSUS`, `GREFFES`, `CHAMPS` du même fichier) est figée à part",
        "v0.8.400",
        "Google Play, test fermé",
        greffes=(
            Greffe(
                "v4.45.0",
                (
                    "/appareils/{abonnement}/jeton-lecture",
                    "/appareils/avertissement",
                    "/bailleur/mes-lots-a-rendre",
                    "/bailleur/mes-lots-loues/{lot_id}/rendre",
                    "/bailleur/locataires-sans-bail",
                    "/bailleur/lots/{lot_id}/locataires/{locataire_id}/retirer",
                    "/bailleur/baux/{bail_id}/commentaires",
                    "/bailleur/arrivants/{bail_id}/commentaires",
                    "/bailleur/mes-locations/{bail_id}/commentaires",
                    "/bailleur/lots-rendus",
                    "/bailleur/lots-rendus-du-conseil",
                    "/bailleur/mes-lots-rendus",
                    "/auth/app/session",
                ),
                (
                    "NotificationRead.etiquettes",
                    "TicketRead.a_la_main",
                    "TicketRead.prestataires_en_main",
                    "GesteBailOut.commentaire",
                    "UserRead.sans_mot_de_passe",
                ),
                facultatifs=("TicketRead.a_la_main",),
            ),
        ),
    ),
)
