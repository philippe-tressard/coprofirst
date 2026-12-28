"""Le corps qu'une app greffe à une route du plancher se fige et se confronte (#4281).

`CORPS` de l'Android : la route est au plancher, son corps prend au-dessus un schéma neuf —
celui du plancher plus des champs facultatifs. Un champ facultatif retiré du serveur serait
ignoré sans un mot, et l'inventaire ne le voit pas (`inventaire.LIMITES`).
"""

from __future__ import annotations

from app.contrat import circulation as circ
from app.contrat import depots_des_apps as da
from app.contrat import greffe as gr
from app.contrat import inventaire as inv

ROLE = "POST /role"


def _openapi(champs=("role", "preuve"), requis=("role",)) -> dict:
    corps = {"type": "object", "properties": {c: {"type": "string"} for c in champs}}
    corps["required"] = list(requis)
    contenu = {"application/json": {"schema": {"$ref": "#/components/schemas/RoleDonne"}}}
    return {
        "paths": {
            "/role": {
                "post": {"requestBody": {"required": True, "content": contenu}, "responses": {}},
                "get": {"responses": {}},
            },
            "/neuve": {"post": {"responses": {}}},
        },
        "components": {"schemas": {"RoleDonne": corps}},
    }


HAUT = inv.inventaire(_openapi())
PLANCHER = {op: x for op, x in inv.inventaire(_openapi(("role",))).items() if "/neuve" not in op}
GREFFE = gr.Greffe("v9.9.9", corps=("/role",))


def _refus(greffe=GREFFE, openapi=None, plancher=None):
    openapi = openapi or _openapi()
    return gr.extraire(greffe, plancher or PLANCHER, inv.inventaire(openapi), openapi)[1]


def test_le_corps_se_fige_entier_et_le_retrait_d_un_facultatif_se_voit():
    assert PLANCHER[ROLE] == HAUT[ROLE], "la référence ne distingue pas les deux corps"
    fige, refus = gr.extraire(GREFFE, PLANCHER, HAUT, _openapi())
    assert (refus, fige["envois"]) == ([], {ROLE: ["preuve", "role"]})
    assert gr.verifier(GREFFE, fige, PLANCHER, HAUT) == []
    assert gr.envois_perdus([fige], _openapi()) == []
    assert gr.envois_perdus([fige], _openapi(("role",))) == [f"{ROLE} ← corps.preuve"]


def test_un_corps_que_le_plancher_ne_supporterait_pas_est_refuse():
    assert _refus(gr.Greffe("v9.9.9", corps=("/neuve",))) == [
        "corps /neuve : la route n'est pas au plancher — une route neuve se greffe",
        "corps /neuve : aucun champ lu à v9.9.9",
    ]
    assert _refus(openapi=_openapi(requis=("role", "preuve"))) == [
        f"corps {ROLE} : preuve requis à v9.9.9, pas au plancher"
    ]
    ote = _openapi()
    del ote["paths"]["/role"]["post"]
    assert _refus(openapi=ote)[0] == f"corps {ROLE} : absente de v9.9.9"
    assert gr.extraire(GREFFE, PLANCHER, HAUT, None)[1] == [
        "champs /role : l'openapi.json de v9.9.9 manque"
    ]


def test_un_fige_retouche_est_refuse_sans_la_release():
    fige = gr.extraire(GREFFE, PLANCHER, HAUT, _openapi())[0]

    def ecarts(envois, greffe=GREFFE):
        return gr.verifier(greffe, {**fige, "envois": envois}, PLANCHER, HAUT)

    vide = "corps /role : aucun champ au-dessus du plancher n'est figé"
    assert ecarts({}) == [vide]
    assert ecarts({ROLE: ["role"]}) == [vide]
    assert ecarts({ROLE: ["preuve"]}) == [f"corps {ROLE} : role requis, absent du figé"]
    assert len(ecarts(fige["envois"], gr.Greffe("v9.9.9"))) == 2, "un corps figé, non déclaré"
    exigeant = inv.inventaire(_openapi(requis=("role", "preuve")))
    assert gr.verifier(GREFFE, fige, PLANCHER, exigeant) != []


def test_un_fige_conforme_se_garde_et_un_neuf_lit_la_release():
    fige = gr.extraire(GREFFE, PLANCHER, HAUT, _openapi())[0]

    def purgee():
        raise AssertionError("la release est purgée")

    assert gr.refiger(GREFFE, [fige], PLANCHER, HAUT, purgee) == (fige, [])
    assert gr.refiger(GREFFE, [], PLANCHER, HAUT, _openapi) == (fige, [])


def test_un_corps_non_declare_ou_different_du_depot_est_refuse():
    valeurs = da.lire_plancher_env('PLANCHER=v1.0.0\nAU_DESSUS=v9.9.9\nCORPS="/role"\n')

    def cles(greffe):
        ecarts = da.ecarts_au_depot("app 1", "v1", "v1.0.0", (greffe,), valeurs)
        return [e.split(" déclaré")[0] for e in ecarts]

    assert cles(GREFFE) == []
    assert cles(gr.Greffe("v9.9.9")) == ["app 1 : CORPS"]
    assert cles(gr.Greffe("v9.9.9", corps=("/role", "/autre"))) == ["app 1 : CORPS"]


def test_sur_la_vraie_route_du_role_donne():
    """La première déclarée (coprofirst-android#758), sur un plancher publié et le vrai serveur."""
    from app.main import app

    openapi = app.openapi()
    route = "/admin/utilisateurs/{user_id}/ajouter-role"
    version = next(v for v in circ.EN_CIRCULATION if v.nom == "coprofirst-android 0.8.400")
    fige, refus = gr.extraire(
        gr.Greffe("v4.62.0", corps=(route,)),
        circ.contrat_fige(version)["operations"],
        inv.inventaire(openapi),
        openapi,
    )
    assert refus == []
    assert fige["envois"] == {f"POST {route}": ["mot_de_passe_actuel", "role"]}


def test_une_porte_ios_qui_greffe_un_corps_se_declare():
    portes = {"preuve": ("v9.9.9", "raison", ())}
    assert da.ecarts_au_depot_ios("ios 1", "v1.0.0", (GREFFE,), "v1.0.0", portes) == []
