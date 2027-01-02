"""Les phrases de l'historique d'un bail, dans la langue de qui le lit (#3974).

Composées ici et non dans un écran : le site et les apps disent le même geste du même mot.
Les phrases vivent au catalogue (`messages_api.json`, section `baux`).
"""

from __future__ import annotations

from datetime import date

from app.models.bailleur import MotifRetour, NatureGeste, TypeObjet
from app.utils.dates_fr import date_courte
from app.utils.historique_bail import Ligne
from app.utils.messages_api import formuler
from app.utils.types_acces import libelle_type_acces

#: Un geste qu'une version plus récente a écrit : après un retour arrière par image, sa ligne
#: garde son auteur et sa date (#4055).
GESTE_INCONNU = "Autre geste"

GESTES: dict[str, str] = {
    NatureGeste.cree.value: "Bail enregistré",
    NatureGeste.corrige.value: "Bail corrigé",
    NatureGeste.termine.value: "Bail terminé",
    NatureGeste.supprime.value: "Bail supprimé",
    NatureGeste.locataire_inscrit.value: "Compte du locataire rattaché au bail",
    NatureGeste.bailleur_inscrit.value: "Bail repris par le copropriétaire inscrit",
    NatureGeste.bailleur_retire.value: "Bailleur retiré : il n'est plus rattaché au lot",
    NatureGeste.objet_remis.value: "{objet} : remis au locataire",
    NatureGeste.objet_corrige.value: "{objet} : fiche corrigée",
    NatureGeste.objet_rendu.value: "{objet} : rendu",
    NatureGeste.objet_perdu.value: "{objet} : déclaré perdu",
    NatureGeste.objet_supprime.value: "{objet} : retiré de l'inventaire",
    NatureGeste.rendu_par_locataire.value: "Lot rendu par le locataire",
    NatureGeste.retire.value: "Lot retiré au locataire",
    NatureGeste.commente.value: "Commentaire",
    NatureGeste.vendu.value: "Lot vendu : le bail continue avec le nouveau copropriétaire",
    NatureGeste.vente_annulee.value: "Vente annulée : le bail revient au vendeur",
    NatureGeste.meme_foyer.value: "Second locataire reconnu comme membre du même foyer",
    NatureGeste.parti_sans_bail.value: "Départ d'un locataire sans bail enregistré",
    "badge_remis": "{type_acces} {objet} : remis au locataire",
    "badge_rendu": "{type_acces} {objet} : rendu",
}

#: Le même geste, sur un lot loué sans bail (#4485) : il n'y a pas de bail à nommer.
GESTES_SANS_BAIL: dict[str, str] = {
    NatureGeste.locataire_inscrit.value: "Compte du locataire rattaché au lot",
}

CHAMPS: dict[str, str] = {
    "date_entree": "Date d'entrée",
    "date_sortie_prevue": "Sortie prévue",
    "date_sortie_reelle": "Date de sortie",
    "locataire": "Locataire",
    "coordonnees": "Coordonnées du locataire",
    "notes": "Notes",
    "type": "Type",
    "libelle": "Libellé",
    "quantite": "Quantité",
    "reference": "Référence",
    "remis_le": "Remis le",
    "rendu_le": "Rendu le",
    "compte_bailleur": "Avec le compte du bailleur, supprimé",
}

MOTIFS: dict[str, str] = {
    MotifRetour.jamais_remis.value: "Motif : lot jamais remis au locataire",
    MotifRetour.rendu.value: "Motif : lot rendu au bailleur",
}

TYPES_OBJET: dict[str, str] = {
    TypeObjet.cle.value: "Clé",
    TypeObjet.telecommande.value: "Télécommande",
    TypeObjet.vigik.value: "Vigik",
    TypeObjet.autre.value: "Autre",
}


def _valeur(champ: str, brut: str | None, langue: str) -> str:
    if brut is None:
        return "—"
    if champ == "type":
        return formuler(TYPES_OBJET.get(brut, brut), langue, "baux")
    if champ.startswith("date_") or champ.endswith("_le"):
        return date_courte(date.fromisoformat(brut))
    return brut


def titre(ligne: Ligne, langue: str) -> str:
    """« Clé porte palière : déclaré perdu », « Bail corrigé »…"""
    phrases = GESTES | GESTES_SANS_BAIL if ligne.sans_bail else GESTES
    return formuler(
        phrases.get(ligne.geste, GESTE_INCONNU),
        langue,
        "baux",
        objet=ligne.objet or "—",
        type_acces=libelle_type_acces(ligne.type_acces, langue) if ligne.type_acces else "",
    )


def precisions(ligne: Ligne, langue: str) -> list[str]:
    """« Date d'entrée : 01/12/2026 → 15/12/2026 » ; le champ seul quand sa valeur se tait."""
    dites = [formuler(MOTIFS[ligne.motif], langue, "baux")] if ligne.motif else []
    for c in ligne.changements:
        if c["champ"] not in CHAMPS:
            continue  # écrit par une version plus récente
        nom = formuler(CHAMPS[c["champ"]], langue, "baux")
        if "apres" not in c:
            dites.append(nom)
            continue
        apres = _valeur(c["champ"], c["apres"], langue)
        if c.get("avant") is None and not ligne.geste.endswith("corrige"):
            dites.append(formuler("{champ} : {apres}", langue, "baux", champ=nom, apres=apres))
        else:
            avant = _valeur(c["champ"], c.get("avant"), langue)
            dites.append(
                formuler(
                    "{champ} : {avant} → {apres}",
                    langue,
                    "baux",
                    champ=nom,
                    avant=avant,
                    apres=apres,
                )
            )
    return dites


__all__ = ["precisions", "titre"]
