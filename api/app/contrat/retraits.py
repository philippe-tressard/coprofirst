"""Les retraits ANNONCÉS du contrat de l'API (#2456) — sur le modèle de `CONTRACTIONS`.

Un client généré (l'app iOS) décode ce que le serveur rend ; une installation de la
vague Fixe garde longtemps l'ancienne version. Retirer une opération ou un champ de
réponse se fait donc en DEUX temps, jamais dans la même version :

1. **Annoncer** (version V) : la route prend `deprecated=True`, le champ
   `Field(json_schema_extra={"deprecated": True})`, et la cible s'écrit ici avec V,
   la version qui LIVRERA l'annonce — au-delà de `front/package.json`, puisque la
   version se pose à la MEP (#2631). Le contrat publié le dit : le générateur Swift
   l'avertit.
2. **Retirer**, une fois V livrée (`front/package.json` ≥ V) : le lot partira dans
   une version ULTÉRIEURE. `--ecrire-reference` l'accepte, et la version du contrat
   prend une majeure.

Une cible : `"GET /chemin"` (l'opération) ou `"GET /chemin → $.champ"` (un champ de
réponse et tout ce qu'il porte). L'entrée reste après le retrait : c'est sa trace.
🔒 `test_contrat_api.py` refuse un retrait absent d'ici, ou retiré dans la version
qui l'annonce, et une annonce dont la cible servie n'est pas dépréciée.
"""

from __future__ import annotations

#: cible → (version de l'application qui l'annonce, pourquoi)
#: L'écran de hall cède la place à la TV d'un compte (#3182, décision du 28/11/2026) :
#: l'appairage par le conseil et la lecture `/ecrans/moi/*` se retirent quand l'app TV
#: qui lit la portée « tv » est publiée (coprofirst-ios#443) et que le plancher des
#: apps a quitté la 1.2 (`circulation.EN_CIRCULATION`).
_ECRAN_DE_HALL = (
    "remplacé par la TV d'un compte, appairée depuis son profil (POST /televisions), qui "
    "lit les routes de lecture du compte (portée « tv », #3182)"
)

RETRAITS: dict[str, tuple[str, str]] = {
    "GET /prestataires/{p_id}/affaires": (
        "3.100.0",
        "remplacée par GET /prestataires/affaires-a-noter, qui propose toutes les affaires "
        "(noter une affaire où le prestataire n'intervient pas encore)",
    ),
    "GET /auth/verifier-email": (
        "4.63.0",
        "remplacée par POST /auth/verifier-email : le lien se sert par un geste de la page",
    ),
    "GET /ecrans": ("3.131.0", _ECRAN_DE_HALL),
    "POST /ecrans": ("3.131.0", _ECRAN_DE_HALL),
    "DELETE /ecrans/{ecran_id}": ("3.131.0", _ECRAN_DE_HALL),
    "GET /ecrans/moi/affiches": ("3.131.0", _ECRAN_DE_HALL),
    "GET /ecrans/moi/affiches/{affiche_id}/images/{rang}": ("3.131.0", _ECRAN_DE_HALL),
    "GET /ecrans/moi/fil": ("3.131.0", _ECRAN_DE_HALL),
    "GET /ecrans/moi/fil/{element_id}/photos/{rang}": ("3.131.0", _ECRAN_DE_HALL),
    "GET /ecrans/moi/communaute": ("3.131.0", _ECRAN_DE_HALL),
    "GET /ecrans/moi/communaute/annonces/{annonce_id}/photos/{rang}": ("3.131.0", _ECRAN_DE_HALL),
    "GET /admin/fiches/personnes/{compte_id} → $.lots[].occupant": (
        "4.25.0",
        "remplacé par `occupants` : un bail ne porte qu'un nom, un logement loué a parfois "
        "deux occupants",
    ),
}
