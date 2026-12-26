"""Les greffes au-dessus du plancher des versions de l'iOS, quand elles sont longues.

`versions_publiees.EN_CIRCULATION` les porte par version ; la règle vit dans `greffe`.
"""

from __future__ import annotations

from app.contrat.greffe import Greffe


def _relus(operations: tuple[str, ...], champs: tuple[str, ...], racine="$[].") -> tuple[str, ...]:
    """Les mêmes champs relus sur chaque opération."""
    return tuple(f"{op} → {racine}{c}" for op in operations for c in champs)


_MES_ACCES = ("GET /acces/mes-vigiks", "GET /acces/mes-telecommandes")
_PARC = ("GET /acces/admin/vigiks", "GET /acces/admin/telecommandes")
_BAUX = ("GET /bailleur/mes-baux", "GET /bailleur/tous-les-baux", "GET /bailleur/baux-du-conseil")

#: Ses portes (`AU_DESSUS_DU_PLANCHER` de `scripts/generateurs/contrat.py`), les schémas du
#: plancher que ses types générés complètent (`SCHEMAS_COMPLETES`, en `champs`), et ce qu'elle
#: relit hors du client (`Relecture.auDessusDuPlancher`, en `reponses`), au commit 880d1b06. Tout
#: champ DÉCODÉ y est, même sans écran : un type qui change rendrait la liste entière illisible.
IOS_1_5 = (
    Greffe("v4.6.0", ("/tickets/{ticket_id}/reclassement",)),
    Greffe(
        "v4.7.0",
        ("/acces/{type_cle}/{objet_id}/personne-exterieure",),
        reponses=_relus(
            _MES_ACCES + _PARC,
            ("peut_confier", "personne_exterieure")
            + tuple(
                f"personne_exterieure.{c}"
                for c in ("id", "fonction", "nom", "telephone", "courriel")
            ),
        ),
    ),
    Greffe(
        "v4.9.0",
        (
            "/bailleur/baux-du-conseil",
            "/bailleur/arrivants",
            "/bailleur/arrivants/{bail_id}",
            "/bailleur/arrivants/{bail_id}/terminer",
        ),
    ),
    Greffe("v4.10.0", ("/auth/passkeys/connexion/defi", "/auth/passkeys/connexion")),
    Greffe("v4.15.0", reponses=("GET /tickets → $[].nombre_suites",)),
    Greffe(
        "v4.18.0",
        reponses=_relus(_MES_ACCES, ("note_occupant", "modifie_le"))
        + _relus(_PARC, ("note_occupant",)),
    ),
    Greffe(
        "v4.25.0",
        (
            "/bailleur/arrivants/{bail_id}/acces",
            "/bailleur/arrivants/{bail_id}/remettre-acces",
            "/bailleur/arrivants/{bail_id}/rendre-acces",
            "/bailleur/arrivants/{bail_id}/acces/historique",
            "/bailleur/baux/{bail_id}/acces/historique",
        ),
        reponses=_relus(_BAUX, ("locataire_cle",))
        + ("GET /bailleur/baux-du-conseil → $[].acces_par_le_conseil",),
    ),
    Greffe(
        "v4.27.0",
        ("/bailleur/arrivants/{bail_id}/bienvenue",),
        reponses=("GET /bailleur/baux-du-conseil → $[].bienvenue_publiee",),
    ),
    Greffe(
        "v4.28.0",
        ("/bailleur/acces-des-baux", "/bailleur/acces-des-baux-du-conseil"),
        ("BailUpdate.date_entree",),
        reponses=_relus(_BAUX, ("date_entree_connue",))
        + _relus(_PARC, ("locataire_nom",))
        + ("GET /bailleur/mon-bail → $.date_entree_connue",),
    ),
    Greffe(
        "v4.30.0",
        (
            "/admin/fiches/recherche",
            "/admin/fiches/personnes/{compte_id}",
            "/admin/fiches/lots/{lot_id}",
            "/admin/fiches/sans-compte/{reference}",
        ),
        ("LotRead.nom_courant", "LotRead.designation_reglement"),
        reponses=(
            "GET /bailleur/baux-du-conseil → $[].arrivee_ancienne",
            "GET /bailleur/mon-bail → $.lot_nom",
        ),
    ),
    Greffe(
        "v4.31.0",
        (
            "/bailleur/baux/{bail_id}/historique",
            "/bailleur/arrivants/{bail_id}/historique",
            "/bailleur/mes-locations/{bail_id}/historique",
            "/bailleur/mes-locations",
            "/bailleur/baux-supprimes",
            "/bailleur/baux-supprimes-du-conseil",
            "/bailleur/mes-locations-supprimees",
        ),
    ),
    Greffe(
        "v4.37.0",
        (
            "/plan/mes-niveaux",
            "/plan",
            "/plan/niveaux",
            "/plan/niveaux/{niveau_id}",
            "/lots/schema-coupe",
        ),
    ),
    Greffe("v4.38.0", ("/ma-fiche", "/ma-fiche/pdf")),
    Greffe(
        "v4.42.0",
        ("/appareils/{abonnement}/jeton-lecture", "/appareils/avertissement"),
        reponses=_relus(("GET /tickets",), ("a_la_main", "prestataires_en_main"))
        + _relus(
            ("GET /notifications",),
            ("etiquettes", "etiquettes[]", "etiquettes[].texte", "etiquettes[].teinte"),
        ),
    ),
    Greffe(
        "v4.43.0",
        (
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
        ),
        ("GesteBailOut.commentaire",),
    ),
    Greffe(
        "v4.45.0",
        ("/auth/app/session",),
        (
            "UserRead.passkey_a_enregistrer",
            "UserRead.passkey_exigee",
            "UserRead.sans_mot_de_passe",
        ),
    ),
)
