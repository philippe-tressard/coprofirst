"""Un type du site ne déclare que ce que l'API sert (#4370).

La fiche d'une personne attendait `etape` sur ses demandes de badge ; le schéma de l'API ne servait
que le rang et le total. « Étape 2 sur 5 » et « Traiter » ne se sont donc jamais affichés, sans une
erreur : TypeScript croit le type écrit à la main, et le test de navigateur sert ce qu'il invente.

Portée : une `interface` de `front/src/lib/api` qui porte le NOM d'un schéma de l'API. Une autre
n'est pas jugée ici — celle qui n'a pas d'homonyme, et les champs qu'elle hérite (`extends`), jugés
chez leur propriétaire.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.main import app

_CLIENTS = Path(__file__).resolve().parents[2] / "front" / "src" / "lib" / "api"
_COMMENTAIRE = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
_INTERFACE = re.compile(r"export interface (\w+)(?:<[^>]*>)?(?: extends [^{]+)?\s*\{")

#: Le même mot pour deux objets : le type du site n'est pas ce schéma-là.
HOMONYMES = {
    "Bail": "le bail d'un logement ; côté API, la licence d'une installation (`registre/contrat`)",
    "DemandeSuppression": "la demande de supprimer son compte ; côté API, celle d'une installation",
    "PropositionReclassement": "le reclassement d'un dossier ; côté API, celui d'une remontée de bug",
}

#: 180 le 30/12/2026. En dessous, c'est que la lecture des types ne prend plus rien.
_PLANCHER = 150


def champs_declares(source: str) -> dict[str, list[str]]:
    """`{interface: ses champs}`, au premier niveau : un objet imbriqué a son propre type."""
    source = _COMMENTAIRE.sub("", source)
    sortie: dict[str, list[str]] = {}
    for debut in _INTERFACE.finditer(source):
        champs, profondeur = [], 0
        for ligne in source[debut.end() :].split("\n"):
            if profondeur == 0 and (champ := re.match(r"\s*(\w+)\??:", ligne)):
                champs.append(champ[1])
            profondeur += sum(ligne.count(c) for c in "{(") - sum(ligne.count(c) for c in "})")
            if profondeur < 0:
                break
        sortie[debut[1]] = champs
    return sortie


def non_servis(declares: dict[str, list[str]], schemas: dict[str, dict]) -> dict[str, list[str]]:
    """Les champs attendus que le schéma du même nom ne sert pas."""
    ecarts = {
        nom: [c for c in champs if c not in schemas[nom].get("properties", {})]
        for nom, champs in declares.items()
        if nom in schemas
    }
    return {nom: champs for nom, champs in ecarts.items() if champs}


def test_aucun_type_du_site_n_attend_un_champ_que_l_api_ne_sert_pas():
    schemas = app.openapi()["components"]["schemas"]
    declares: dict[str, list[str]] = {}
    for fichier in sorted(_CLIENTS.rglob("*.ts")):
        declares |= champs_declares(fichier.read_text(encoding="utf-8"))
    juges = [nom for nom in declares if nom in schemas]
    assert len(juges) >= _PLANCHER, f"{len(juges)} types comparés : la lecture ne prend plus rien"
    ecarts = non_servis(declares, schemas)
    assert set(HOMONYMES) <= set(ecarts), "Un homonyme déclaré ne sert plus : le retirer."
    fautes = {nom: champs for nom, champs in ecarts.items() if nom not in HOMONYMES}
    assert not fautes, f"Le site attend des champs que l'API ne sert pas : {fautes}"


def test_le_controle_voit_un_champ_de_trop():
    source = """
    export interface Fiche {
        id: number; // etape: commentée
        /** rang: dans un commentaire */
        detail: { interne: string };
        etape?: string | null;
    }
    export interface Autre { x: number }
    """
    declares = champs_declares(source)
    assert declares["Fiche"] == ["id", "detail", "etape"]
    schemas = {"Fiche": {"properties": {"id": {}, "detail": {}}}}
    assert non_servis(declares, schemas) == {"Fiche": ["etape"]}
