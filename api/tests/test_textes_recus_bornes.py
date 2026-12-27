"""Aucun texte reçu par l'API n'est sans limite de longueur (26/12/2026).

## Pourquoi

Un champ `str` sans borne accepte tout ce que le proxy laisse passer (40 Mo) : une seule
requête d'un compte ordinaire écrivait en base un titre de plusieurs millions de
caractères, relu ensuite par chaque liste, chaque courriel et chaque PDF. 342 champs de
113 schémas étaient dans ce cas.

La borne par défaut vient de la base de tout schéma reçu (`schemas_communs.CorpsRecu`), et
ce qui tient sur une ligne porte `TexteCourt`.

## Ce qu'il tient

1. chaque texte de chaque corps des routes montées publie un `maxLength` (OpenAPI), listes,
   dictionnaires et schémas imbriqués compris ;
2. aucun schéma de LECTURE n'hérite de la borne : une ligne ancienne plus longue rendrait
   500 à qui la lit ;
3. le fait : un texte trop long est refusé, à la borne près, d'une phrase en français (ou en
   anglais) qui ne renvoie pas le texte ; un texte à la borne passe ;
4. une borne posée AU-DESSUS d'un `Optional` nettoyé (`BeforeValidator`) ne se refuse pas : elle
   lève sur un `null` explicite, que nos écrans envoient, et la route rend 500 (#4130).

Ce qu'il ne voit pas : les corps lus bruts (`request.body()`, le registre des installations,
qui borne la taille de l'envoi), et une valeur `Any` (la réponse d'une passkey).
"""

from __future__ import annotations

from typing import Annotated

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, BeforeValidator, Field, ValidationError

from app import erreurs_globales
from app.schemas_communs import TEXTE_COURT_MAX, TEXTE_MAX, CorpsLibre, CorpsRecu, TexteCourt
from tests.aides_sources import operations_montees

#: Un schéma de lecture qui hérite d'un schéma reçu, et pourquoi sa borne ne gêne pas.
LUS_ET_RECUS: dict[str, str] = {
    "Consigne": "ses deux textes portaient déjà leur borne (120 et 4 000)",
    "LotNomme": "la réponse du geste qui vient de les écrire",
    "PorteEnregistree": "la réponse du geste qui vient de les écrire",
    "PrestataireContactLu": "un nom, un téléphone, une adresse : cinq champs d'une ligne",
    "ZoneSaisie": "ce que l'atelier du plan vient d'écrire",
}


def _textes_sans_borne(schema: dict, defs: dict, chemin: str = "", vus: tuple = ()) -> set[str]:
    """Chaque texte de ce schéma d'entrée qui ne dit pas sa longueur maximale."""
    if "$ref" in schema:
        nom = schema["$ref"].rsplit("/", 1)[-1]
        return set() if nom in vus else _textes_sans_borne(defs[nom], defs, nom, (*vus, nom))
    trouves: set[str] = set()
    for cle in ("anyOf", "oneOf", "allOf"):
        for branche in schema.get(cle, []):
            trouves |= _textes_sans_borne(branche, defs, chemin, vus)
    for nom, champ in schema.get("properties", {}).items():
        trouves |= _textes_sans_borne(champ, defs, f"{chemin}.{nom}", vus)
    for cle in ("items", "additionalProperties"):
        if isinstance(schema.get(cle), dict):
            trouves |= _textes_sans_borne(schema[cle], defs, f"{chemin}[]", vus)
    ferme = {"maxLength", "enum", "const"} & set(schema)
    #  `binary` : un fichier, que `utils/fichiers` borne ; une date se lit dans son format.
    ferme = ferme or schema.get("format") in {"binary", "date", "date-time", "time"}
    if schema.get("type") == "string" and not ferme:
        trouves.add(chemin)
    return trouves


def _corps_des_routes() -> list[tuple[str, dict]]:
    from app.main import app

    return [
        (f"{methode.upper()} {chemin}", contenu["schema"])
        for chemin, operations in app.openapi()["paths"].items()
        for methode, operation in operations.items()
        for contenu in operation.get("requestBody", {}).get("content", {}).values()
    ]


def test_chaque_texte_recu_a_une_longueur_maximale():
    from app.main import app

    corps = _corps_des_routes()
    #  Cas zéro (`standards/04` §2) : aucun corps lu n'est pas « tout est borné ».
    assert len(corps) > 150, f"{len(corps)} corps lus : INCONNU"
    defs = app.openapi()["components"]["schemas"]
    fautes = sorted(
        {f"{route} → {champ}" for route, s in corps for champ in _textes_sans_borne(s, defs)}
    )
    assert not fautes, (
        "Textes reçus sans longueur maximale :\n  " + "\n  ".join(fautes) + "\nUn schéma reçu "
        "hérite de `schemas_communs.CorpsRecu` ; un champ de formulaire s'écrit "
        "`Form(…, max_length=TEXTE_COURT_MAX)` : FastAPI y ignore la borne d'une annotation."
    )


def test_le_releve_voit_un_texte_sans_borne():
    """La faute injectée, à chaque place qu'un champ peut prendre."""

    class Imbrique(BaseModel):
        note: str

    class Fautif(BaseModel):
        titre: str
        motif: str | None = None
        codes: list[str] = []
        libelles: dict[str, str] = {}
        dedans: Imbrique | None = None

    schema = Fautif.model_json_schema()
    assert _textes_sans_borne(schema, schema["$defs"]) == {
        ".titre",
        ".motif",
        ".codes[]",
        ".libelles[]",
        "Imbrique.note",
    }

    class Juste(CorpsRecu):
        titre: TexteCourt
        motif: str | None = None
        codes: list[str] = []
        libelles: dict[str, str] = {}

    assert _textes_sans_borne(Juste.model_json_schema(), {}) == set()


def _modeles(annotation, vus: set) -> set:
    from typing import get_args

    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        if annotation not in vus:
            vus.add(annotation)
            for champ in annotation.model_fields.values():
                _modeles(champ.annotation, vus)
    for morceau in get_args(annotation):
        _modeles(morceau, vus)
    return vus


def test_aucun_schema_de_lecture_n_herite_de_la_borne():
    from app.main import app

    servis: set = set()
    for _, _, route in operations_montees(app):
        _modeles(getattr(route, "response_model", None), servis)
    assert len(servis) > 200, f"{len(servis)} schémas servis lus : INCONNU"
    bornes = {s.__name__ for s in servis if issubclass(s, CorpsRecu)}
    assert bornes == set(LUS_ET_RECUS), (
        "Un schéma de lecture hérite de `CorpsRecu` : une ligne plus longue rendrait 500. Le "
        "détacher, ou le déclarer dans LUS_ET_RECUS avec sa raison (et retirer ce qui ne sert plus)."
    )


class _Corps(CorpsRecu):
    titre: TexteCourt = ""
    description: str = ""
    codes: list[str] = []


def _client(langue: str = "fr") -> TestClient:
    application = FastAPI()
    erreurs_globales.installer(application)

    @application.post("/schema")
    def schema(corps: _Corps):
        return {"recu": len(corps.titre) + len(corps.description)}

    @application.post("/libre")
    def libre(corps: CorpsLibre):
        return {"recu": len(corps)}

    @application.middleware("http")
    async def langue_du_compte(request, appel_suivant):
        request.state.langue_du_compte = langue
        return await appel_suivant(request)

    return TestClient(application)


@pytest.mark.parametrize(
    ("chemin", "champ", "borne"),
    [
        ("/schema", "titre", TEXTE_COURT_MAX),
        ("/schema", "description", TEXTE_MAX),
        ("/libre", "corps_html", TEXTE_MAX),
    ],
)
def test_un_texte_passe_a_la_borne_et_se_refuse_au_dela(chemin, champ, borne):
    http = _client()
    assert http.post(chemin, json={champ: "x" * borne}).status_code == 200
    reponse = http.post(chemin, json={champ: "x" * (borne + 1)})
    assert reponse.status_code == 422
    (erreur,) = reponse.json()["detail"]
    assert erreur["msg"] == f"Texte trop long : {borne} caractères au maximum."
    #  Le texte refusé ne revient pas à l'appelant : il ferait la réponse aussi lourde.
    assert len(reponse.content) < 1_000


def test_une_liste_de_textes_est_bornee_element_par_element():
    reponse = _client().post("/schema", json={"codes": ["x", "x" * (TEXTE_MAX + 1)]})
    assert reponse.status_code == 422
    assert reponse.json()["detail"][0]["loc"] == ["body", "codes", 1]


def test_le_refus_se_dit_en_anglais():
    reponse = _client("en").post("/schema", json={"titre": "x" * (TEXTE_COURT_MAX + 1)})
    assert reponse.json()["detail"][0]["msg"] == "Text too long: 500 characters at most."


def _corps_recus(base: type[BaseModel] = CorpsRecu) -> set[type[BaseModel]]:
    directs = {c for c in base.__subclasses__() if c.__module__.startswith("app.")}
    return directs.union(*(_corps_recus(c) for c in directs))


def _leve_sur_null(schema: type[BaseModel]) -> str | None:
    try:
        schema.model_validate(dict.fromkeys(schema.model_fields))
    except ValidationError:
        return None
    except TypeError as defaut:
        return f"{schema.__name__} : {defaut}"
    return None


def test_un_null_explicite_ne_leve_jamais():
    assert _corps_des_routes()  # les routes montées : leurs schémas sont chargés
    schemas = _corps_recus()
    assert len(schemas) > 100, f"{len(schemas)} corps lus : INCONNU"
    fautes = sorted(filter(None, map(_leve_sur_null, schemas)))
    assert not fautes, "La borne se pose sur le texte, sous l'Optional :\n  " + "\n  ".join(fautes)


def test_le_releve_voit_une_borne_au_dessus_de_l_optional():
    propre = BeforeValidator(lambda v: v or None)

    class Fautif(BaseModel):
        nom: Annotated[str | None, propre, Field(max_length=20)] = None

    class Juste(BaseModel):
        nom: Annotated[Annotated[str, Field(max_length=20)] | None, propre] = None

    assert _leve_sur_null(Fautif) and _leve_sur_null(Juste) is None
