"""Un paramètre et une valeur d'énumération qu'une app envoie au-dessus du plancher (#4310).

`PARAMETRES` et `VALEURS` de l'Android. Retiré du serveur, le paramètre serait ignoré : l'app
déposerait une demande au lieu d'effacer le compte. Retirée, la valeur serait refusée. L'inventaire
ne voit ni l'un ni l'autre (`inventaire.LIMITES`).
"""

from __future__ import annotations

import copy

import pytest

from app.contrat import circulation as circ
from app.contrat import depots_des_apps as da
from app.contrat import greffe as gr
from app.contrat import inventaire as inv
from tests.aides_remontees_bug import importer_script

LIRE, SUITE = "GET /demande", "POST /suite"


def _openapi(parametres=("immediat",), etats=("ouvert", "a_confirmer"), requis=False) -> dict:
    etat = {"anyOf": [{"$ref": "#/components/schemas/Etat"}, {"type": "null"}]}
    suite = {"schema": {"$ref": "#/components/schemas/Suite"}}
    return {
        "paths": {
            "/demande": {
                "get": {
                    "parameters": [
                        {"in": "query", "name": n, "required": requis} for n in parametres
                    ],
                    "responses": {},
                },
                "post": {"responses": {}},
            },
            "/suite": {
                "post": {"requestBody": {"content": {"application/json": suite}}, "responses": {}}
            },
            "/liste": {"get": {"parameters": [{"in": "query", "name": "etat", "schema": etat}]}},
            "/neuve": {"get": {"responses": {}}},
        },
        "components": {
            "schemas": {
                "Etat": {"type": "string", "enum": list(etats)},
                "Suite": {"type": "object", "properties": {"etat": etat, "texte": {}}},
                "Lu": {"type": "string", "enum": ["seul"]},
            }
        },
    }


HAUT = inv.inventaire(_openapi())
PLANCHER = {op: x for op, x in HAUT.items() if "/neuve" not in op}
GREFFE = gr.Greffe("v9.9.9", parametres=("/demande?immediat",), valeurs=("Etat.a_confirmer",))
FIGE = {
    "parametres": {LIRE: ["immediat"]},
    "valeurs": {
        "GET /liste": {"query:etat": ["a_confirmer"]},
        SUITE: {"corps.etat": ["a_confirmer"]},
    },
}


def _figer(greffe=GREFFE, openapi=None, plancher=PLANCHER):
    openapi = openapi or _openapi()
    return gr.extraire(greffe, plancher, inv.inventaire(openapi), openapi)


def test_le_retrait_d_un_parametre_ou_d_une_valeur_se_voit():
    fige, refus = _figer()
    assert (refus, {c: fige.get(c) for c in FIGE}) == ([], FIGE)
    assert gr.verifier(GREFFE, fige, PLANCHER, HAUT) == []
    assert gr.envois_perdus([fige], _openapi()) == []
    ampute = _openapi(parametres=(), etats=("ouvert",))
    assert inv.inventaire(ampute) == HAUT, "l'inventaire ne voit aucun des deux retraits"
    assert gr.envois_perdus([fige], ampute) == [
        "GET /demande ← query:immediat",
        "GET /liste ← query:etat = a_confirmer",
        "POST /suite ← corps.etat = a_confirmer",
    ]
    assert len(gr.envois_perdus([fige], {"paths": {}})) == 3, "routes retirées comprises"


def test_une_valeur_se_juge_a_l_endroit_ou_elle_s_envoie():
    """L'énumération garde sa valeur, mais le corps en prend une autre : refusé quand même."""
    fige = _figer()[0]
    autre = _openapi()
    autre["components"]["schemas"]["Suite"]["properties"]["etat"] = {
        "$ref": "#/components/schemas/Lu"
    }
    assert gr.envois_perdus([fige], autre) == ["POST /suite ← corps.etat = a_confirmer"]
    #  Un texte libre, ou un champ sans type, accepte toute valeur.
    for libre in ({"type": "string"}, {}):
        autre["components"]["schemas"]["Suite"]["properties"]["etat"] = libre
        assert gr.envois_perdus([fige], autre) == []
    autre["components"]["schemas"]["Suite"]["properties"]["etat"] = {"type": "integer"}
    assert gr.envois_perdus([fige], autre) == ["POST /suite ← corps.etat = a_confirmer"]


def test_une_valeur_se_trouve_au_fond_d_un_corps_sans_boucler_sur_un_cycle():
    openapi = _openapi()
    schemas = openapi["components"]["schemas"]
    schemas["Suite"]["properties"] = {
        "lignes": {"type": "array", "items": {"$ref": "#/components/schemas/Ligne"}},
        "suite": {"$ref": "#/components/schemas/Suite"},
    }
    schemas["Ligne"] = {
        "properties": {"etat": {"allOf": [{"$ref": "#/components/schemas/Etat"}]}},
        "additionalProperties": {"$ref": "#/components/schemas/Etat"},
    }
    fige, refus = _figer(openapi=openapi)
    assert refus == []
    assert fige["valeurs"][SUITE] == {
        "corps.lignes[].etat": ["a_confirmer"],
        "corps.lignes[].{}": ["a_confirmer"],
    }


@pytest.mark.parametrize(
    ("greffe", "attendu"),
    [
        ({"parametres": ("/demande",)}, "paramètre /demande : ne s'écrit pas /route?parametre"),
        (
            {"parametres": ("/neuve?x",)},
            "paramètre /neuve?x : la route n'est pas au plancher — une route neuve se greffe",
        ),
        ({"parametres": ("/demande?x",)}, "paramètre /demande?x : absent de v9.9.9"),
        ({"valeurs": ("Etat",)}, "valeur Etat : ne s'écrit pas Schéma.valeur"),
        ({"valeurs": ("Etat.x",)}, "valeur Etat.x : absente de v9.9.9"),
        ({"valeurs": ("Autre.x",)}, "valeur Autre.x : absente de v9.9.9"),
        ({"valeurs": ("Lu.seul",)}, "valeur Lu.seul : aucune entrée de l'app ne la prend"),
    ],
)
def test_une_greffe_mal_declaree_est_refusee(greffe, attendu):
    assert _figer(gr.Greffe("v9.9.9", **greffe))[1] == [attendu]


def test_un_parametre_exige_n_est_pas_une_greffe():
    exige = _openapi(requis=True)
    seul = gr.Greffe("v9.9.9", parametres=("/demande?immediat",))
    assert _figer(seul, exige)[1] == [
        "paramètre /demande?immediat : requis à v9.9.9 — une greffe est facultative"
    ]
    #  La CI le relit sans la release.
    assert gr.verifier(seul, _figer(seul)[0], PLANCHER, inv.inventaire(exige)) != []


def test_un_fige_retouche_est_refuse_sans_la_release():
    fige = _figer()[0]

    def ecarts(**change):
        return gr.verifier(GREFFE, {**fige, **change}, PLANCHER, HAUT)

    assert ecarts(parametres={}) == ["paramètre /demande?immediat : figé nulle part"]
    assert ecarts(valeurs={}) == ["valeur Etat.a_confirmer : figée nulle part"]
    assert ecarts(parametres={**FIGE["parametres"], "GET /ailleurs": ["immediat"]}) == [
        "paramètre GET /ailleurs?immediat : opération inconnue de l'app, ou non déclaré"
    ]
    assert ecarts(valeurs={**FIGE["valeurs"], LIRE: {"query:x": ["autre"]}}) == [
        f"valeur {LIRE} ← query:x = autre : opération inconnue de l'app, ou non déclarée"
    ]
    muette = gr.Greffe("v9.9.9")
    assert len(gr.verifier(muette, fige, PLANCHER, HAUT)) == 3, "figés, non déclarés"


def test_un_fige_conforme_se_garde_et_un_neuf_lit_la_release():
    fige = _figer()[0]

    def purgee():
        raise AssertionError("la release est purgée")

    assert gr.refiger(GREFFE, [fige], PLANCHER, HAUT, purgee) == (fige, [])
    for seule in ({"parametres": GREFFE.parametres}, {"valeurs": GREFFE.valeurs}):
        greffe = gr.Greffe("v9.9.9", **seule)
        assert gr.refiger(greffe, [], PLANCHER, HAUT, _openapi)[1] == []
        assert gr.extraire(greffe, PLANCHER, HAUT, None)[1][0].endswith("de v9.9.9 manque")


def test_une_route_ecartee_emporte_ses_envois(monkeypatch):
    monkeypatch.setattr(circ, "greffes_figees", lambda v: [_figer()[0]])
    v = circ.VersionPubliee("app", "1", "v1", "p", "v1.0.0", "essai", ecartees=("/suite", "/liste"))
    assert circ.envois_perdus(v, {"paths": {}}) == ["GET /demande ← query:immediat"]


# ── La déclaration est celle du dépôt de l'app ─────────────────────────────────

ENV = 'PLANCHER=v1.0.0\nAU_DESSUS=v9.9.9\nPARAMETRES="/demande?immediat"\nVALEURS="Etat.a_confirmer"\n'


def test_une_greffe_oubliee_dans_la_declaration_est_un_ecart():
    lu = da.lire_plancher_env(ENV)
    assert da.ecarts_au_depot("app 1", "v1", "v1.0.0", (GREFFE,), lu) == []
    fin = "à l'étiquette v1 (contrat/plancher.env)"
    assert da.ecarts_au_depot("app 1", "v1", "v1.0.0", (gr.Greffe("v9.9.9"),), lu) == [
        f"app 1 : PARAMETRES déclaré «  », « /demande?immediat » {fin}",
        f"app 1 : VALEURS déclaré «  », « Etat.a_confirmer » {fin}",
    ]


def test_une_cle_que_le_serveur_ne_connait_pas_est_un_ecart():
    """`CORPS`, puis `PARAMETRES`, puis `VALEURS` sont arrivées sans que rien ne les réclame."""
    assert da.cles_inconnues("app 1", "v1", ENV + "RAISON=l'usage\nLOGO=v1\n# ENTETES=x\n") == []
    assert da.cles_inconnues("app 1", "v1", ENV + 'ENTETES="X-Neuf"\n') == [
        "app 1 : clé ENTETES inconnue à l'étiquette v1 (contrat/plancher.env) — une greffe que rien "
        "ne protège, ou à ranger dans `depots_des_apps.CLES_SANS_GREFFE`"
    ]


CONTRAT_PY = """AU_DESSUS_DU_PLANCHER = {"immediat": ("v9.9.9", "raison", ())}
ROUTES_COMPLETEES: dict[str, tuple[str, ...]] = {"immediat": ("/demande",)}
SCHEMAS_COMPLETES: dict[str, str] = {"Suite": "ce que l'app envoie"}
"""


def test_une_route_completee_de_l_ios_se_declare():
    """L'iOS nomme la route, pas le paramètre : elle veut une greffe qui la nomme."""
    completees = da.lire_routes_completees(CONTRAT_PY)
    assert completees == {("v9.9.9", "/demande")}
    assert da.lire_routes_completees("X = 1\n") == set()
    assert da.routes_completees_oubliees("ios 1", (GREFFE,), completees) == []
    corps = gr.Greffe("v9.9.9", corps=("/demande",))
    assert da.routes_completees_oubliees("ios 1", (corps,), completees) == []
    for ailleurs in (gr.Greffe("v9.9.9"), gr.Greffe("v9.9.8", parametres=("/demande?immediat",))):
        assert da.routes_completees_oubliees("ios 1", (ailleurs,), completees) == [
            "ios 1 : route /demande (v9.9.9) complétée au dépôt (`ROUTES_COMPLETEES`), sans "
            "paramètre ni corps déclaré à cette étiquette"
        ]


def test_un_schema_complete_de_l_ios_se_declare():
    champs = gr.Greffe("v9.9.9", champs=("Suite.texte",))
    assert da.schemas_completes_oublies("ios 1", (champs,), CONTRAT_PY) == []
    assert da.schemas_completes_oublies("ios 1", (GREFFE,), "X = 1\n") == []
    assert da.schemas_completes_oublies("ios 1", (GREFFE,), CONTRAT_PY) == [
        "ios 1 : schéma Suite complété au dépôt (`SCHEMAS_COMPLETES`), sans champ déclaré"
    ]


class _Depot:
    """Les fichiers d'une app, comme `SourcesDeLApp` les rend."""

    def __init__(self, **fichiers: str) -> None:
        self.fichiers = fichiers

    def lire(self, _revision: str, chemin: str) -> str:
        return self.fichiers[chemin.rsplit("/", 1)[-1].partition(".")[0]]


def test_la_ci_pose_les_deux_questions_a_chaque_version(monkeypatch):
    controle = importer_script(monkeypatch, "check_versions_en_circulation")

    def version(app):
        return circ.VersionPubliee(app, "9", "v1.0.0", "p", "v9.0.0", "essai", greffes=(GREFFE,))

    android = _Depot(plancher=ENV + "ENTETES=x\n")
    ecarts = controle._greffes_au_depot(version("coprofirst-android"), "v9.0.0", android)
    assert [e.split(" inconnue")[0] for e in ecarts] == ["coprofirst-android 9 : clé ENTETES"]
    ailleurs = CONTRAT_PY.replace('"/demande"', '"/autre"')
    ios = _Depot(_plancher='VERSION = "v1.0.0"\n', contrat=ailleurs)
    ecarts = controle._greffes_au_depot(version("coprofirst-ios"), "v9.0.0", ios)
    assert [e.split(" complété")[0] for e in ecarts] == [
        "coprofirst-ios 9 : route /autre (v9.9.9)",
        "coprofirst-ios 9 : schéma Suite",
    ]


def test_une_completion_sans_porte_se_voit():
    with pytest.raises(ValueError, match="sans porte"):
        da.lire_routes_completees('ROUTES_COMPLETEES = {"x": ("/demande",)}\n')


@pytest.mark.parametrize("champ", ["parametres", "valeurs", "champs"])
def test_une_porte_ios_sans_route_admet_un_envoi_declare(champ):
    portes = {"p": ("v9.9.9", "raison", ())}
    greffe = gr.Greffe("v9.9.9", **{champ: ("x",)})
    assert da.ecarts_au_depot_ios("ios 1", "v1.0.0", (greffe,), "v1.0.0", portes) == []


def test_sur_les_vraies_routes():
    """Les deux premières déclarées (coprofirst-android#772 et #779), sur le vrai serveur."""
    from app.main import app

    openapi = app.openapi()
    version = next(v for v in circ.EN_CIRCULATION if v.nom == "coprofirst-android 0.8.400")
    greffe = gr.Greffe(
        "v4.69.0",
        parametres=("/auth/demande-suppression?effacement_immediat",),
        valeurs=("StatutTicket.a_confirmer",),
    )
    fige, refus = _figer(greffe, openapi, circ.contrat_fige(version)["operations"])
    assert refus == []
    assert gr.envois_perdus([fige], openapi) == []
    suite = "POST /tickets/{ticket_id}/evolutions"
    assert fige["valeurs"][suite] == {"corps.nouveau_statut": ["a_confirmer"]}
    ampute = copy.deepcopy(openapi)
    lire = ampute["paths"]["/auth/demande-suppression"]["get"]
    lire["parameters"] = [p for p in lire["parameters"] if p["name"] != "effacement_immediat"]
    ampute["components"]["schemas"]["StatutTicket"]["enum"].remove("a_confirmer")
    perdus = gr.envois_perdus([fige], ampute)
    assert "GET /auth/demande-suppression ← query:effacement_immediat" in perdus
    assert f"{suite} ← corps.nouveau_statut = a_confirmer" in perdus
