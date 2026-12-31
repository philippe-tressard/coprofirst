"""Les greffes au-dessus du plancher se figent sans rien inventer (#3722).

`greffe.extraire` tire la greffe déclarée d'une release : ses routes entières, et les
chemins de réponse qu'un champ facultatif ajoute aux opérations de l'app. Il refuse ce
qui ne protégerait rien ou mentirait ; `depots_des_apps.ecarts_au_depot` refuse une déclaration
qui n'est pas celle du dépôt de l'app.
"""

from __future__ import annotations

from app.contrat import depots_des_apps as da
from app.contrat import greffe as gr
from app.contrat import inventaire as inv


def _openapi(avec_neuf: bool = True, neuf_requis: bool = False) -> dict:
    """Une release : `Fiche` (lue par GET /fiche et GET /fiches) gagne `neuf` ; `Bail`, lu
    par GET /bail, a lui aussi un champ `neuf`, qui n'est pas celui de `Fiche`."""
    proprietes = {"id": {"type": "integer"}}
    if avec_neuf:
        proprietes["neuf"] = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    fiche = {
        "type": "object",
        "properties": proprietes,
        "required": ["id"] + (["neuf"] if neuf_requis else []),
    }
    bail = {"type": "object", "properties": {"neuf": {"type": "string"}}, "required": ["neuf"]}

    def lecture(sch):
        return {"get": {"responses": {"200": {"content": {"application/json": {"schema": sch}}}}}}

    return {
        "paths": {
            "/fiche": lecture({"$ref": "#/components/schemas/Fiche"}),
            "/fiches": lecture({"type": "array", "items": {"$ref": "#/components/schemas/Fiche"}}),
            "/bail": lecture({"$ref": "#/components/schemas/Bail"}),
            "/greffee": lecture({"$ref": "#/components/schemas/Fiche"}),
        },
        "components": {"schemas": {"Fiche": fiche, "Bail": bail}},
    }


def _plancher() -> dict:
    """Le contrat figé de l'app : la release, sans `Fiche.neuf` ni la route greffée."""
    contrat = inv.inventaire(_openapi(avec_neuf=False))
    del contrat["GET /greffee"]
    return contrat


def test_la_greffe_figee_est_la_route_entiere_et_les_chemins_du_seul_champ_declare():
    openapi = _openapi()
    reference = inv.inventaire(openapi)
    greffe = gr.Greffe("v9.9.9", ("/greffee",), ("Fiche.neuf",))
    fige, refus = gr.extraire(greffe, _plancher(), reference, openapi)
    assert refus == []
    assert fige == {
        "au_dessus": "v9.9.9",
        "operations": {"GET /greffee": reference["GET /greffee"]},
        "reponses": {"GET /fiche": {"$.neuf": "string?"}, "GET /fiches": {"$[].neuf": "string?"}},
        "jetons": [],
    }
    #  `Bail.neuf` porte le même nom : il n'est pas `Fiche.neuf`, et il est déjà au plancher.
    assert "GET /bail" not in fige["reponses"]


def test_le_contrat_promis_augmente_le_plancher_sans_toucher_aux_entrees():
    openapi = _openapi()
    plancher = _plancher()
    plancher["GET /fiche"]["entree"] = ["query:x"]
    fige, _ = gr.extraire(
        gr.Greffe("v9.9.9", ("/greffee",), ("Fiche.neuf",)),
        plancher,
        inv.inventaire(openapi),
        openapi,
    )
    promis = gr.promis(plancher, [fige])
    assert promis["GET /fiche"]["entree"] == ["query:x"]
    assert promis["GET /fiche"]["reponse"]["$.neuf"] == "string?"
    assert "GET /greffee" in promis
    assert "$.neuf" not in plancher["GET /fiche"]["reponse"], "le plancher n'est pas modifié"


def _refus(greffe: gr.Greffe, openapi: dict | None = None, plancher: dict | None = None):
    openapi = openapi or _openapi()
    return gr.extraire(greffe, plancher or _plancher(), inv.inventaire(openapi), openapi)[1]


def test_une_greffe_absente_de_la_release_est_refusee():
    assert _refus(gr.Greffe("v9.9.9", ("/inconnue",))) == ["route /inconnue : absente de v9.9.9"]
    assert _refus(gr.Greffe("v9.9.9", (), ("Fiche.inconnu",))) == [
        "champ Fiche.inconnu : absent de v9.9.9"
    ]
    assert _refus(gr.Greffe("v9.9.9", (), ("Inconnu.neuf",))) == [
        "champ Inconnu.neuf : absent de v9.9.9"
    ]


def test_un_champ_greffe_requis_est_refuse():
    assert _refus(gr.Greffe("v9.9.9", (), ("Fiche.neuf",)), _openapi(neuf_requis=True)) == [
        "champ Fiche.neuf : requis à v9.9.9 — une greffe est facultative"
    ]


def test_une_greffe_deja_au_plancher_est_refusee():
    plancher = inv.inventaire(_openapi())
    assert _refus(gr.Greffe("v9.9.9", ("/greffee",)), plancher=plancher) == [
        "route GET /greffee : déjà au plancher — retirer la greffe"
    ]
    assert _refus(gr.Greffe("v9.9.9", (), ("Fiche.neuf",)), plancher=plancher) == [
        "champ Fiche.neuf : aucune réponse de l'app ne le lit, ou déjà au plancher"
    ]


# ── La déclaration est celle du dépôt de l'app (Android : contrat/plancher.env) ──

PLANCHER_ENV = """# PLANCHER=v0.0.0 dans un commentaire ne compte pas
PLANCHER=v3.155.0
RAISON="du texte, #471"
AU_DESSUS=v3.158.1
GREFFES="/greffee"
CHAMPS="Fiche.neuf Fiche.autre"
"""


def test_le_plancher_env_se_lit_sans_ses_commentaires():
    valeurs = da.lire_plancher_env(PLANCHER_ENV)
    assert valeurs["PLANCHER"] == "v3.155.0"
    assert valeurs["CHAMPS"] == "Fiche.neuf Fiche.autre"
    assert da.lire_plancher_env('AU_DESSUS=""\nGREFFES=""')["AU_DESSUS"] == ""


def test_une_autre_ligne_du_plancher_env_ne_rend_pas_le_controle_inconnu():
    """Seules les clés de la greffe se lisent : une RAISON mal citée n'y est pour rien."""
    valeurs = da.lire_plancher_env("RAISON=l'installation connue\n" + PLANCHER_ENV)
    assert valeurs["PLANCHER"] == "v3.155.0"
    assert "RAISON" not in valeurs


def test_une_declaration_conforme_au_depot_passe():
    greffe = gr.Greffe("v3.158.1", ("/greffee",), ("Fiche.neuf", "Fiche.autre"))
    valeurs = da.lire_plancher_env(PLANCHER_ENV)
    assert da.ecarts_au_depot("app 1", "v1", "v3.155.0", (greffe,), valeurs) == []


def test_une_greffe_oubliee_dans_la_declaration_est_refusee():
    valeurs = da.lire_plancher_env(PLANCHER_ENV)
    ecarts = da.ecarts_au_depot("app 1", "v1", "v3.155.0", (), valeurs)
    assert [e.split(" déclaré")[0] for e in ecarts] == [
        "app 1 : AU_DESSUS",
        "app 1 : GREFFES",
        "app 1 : CHAMPS",
    ]


def test_un_champ_greffe_manquant_ou_un_plancher_faux_est_refuse():
    valeurs = da.lire_plancher_env(PLANCHER_ENV)
    partielle = gr.Greffe("v3.158.1", ("/greffee",), ("Fiche.neuf",))
    assert da.ecarts_au_depot("app 1", "v1", "v3.155.0", (partielle,), valeurs) == [
        "app 1 : CHAMPS déclaré « Fiche.neuf », « Fiche.neuf Fiche.autre » à l'étiquette v1 "
        "(contrat/plancher.env)"
    ]
    complete = gr.Greffe("v3.158.1", ("/greffee",), ("Fiche.neuf", "Fiche.autre"))
    assert len(da.ecarts_au_depot("app 1", "v1", "v3.109.0", (complete,), valeurs)) == 1


def test_un_facultatif_different_du_depot_est_refuse():
    greffe = gr.Greffe("v3.158.1", ("/greffee",), ("Fiche.neuf", "Fiche.autre"))
    valeurs = da.lire_plancher_env(PLANCHER_ENV + 'FACULTATIFS="Fiche.neuf"\n')
    ecarts = da.ecarts_au_depot("app 1", "v1", "v3.155.0", (greffe,), valeurs)
    assert [e.split(" déclaré")[0] for e in ecarts] == ["app 1 : FACULTATIFS"]


# ── Un champ requis lu facultatif, un champ écrit (#4007) ─────────────────────


def test_un_champ_requis_que_l_app_lit_facultatif_se_fige_au_type_de_la_reference():
    openapi = _openapi(neuf_requis=True)
    openapi["components"]["schemas"]["Fiche"]["properties"]["neuf"] = {"type": "string"}
    reference = inv.inventaire(openapi)
    greffe = gr.Greffe("v9.9.9", (), ("Fiche.neuf",), facultatifs=("Fiche.neuf",))
    fige, refus = gr.extraire(greffe, _plancher(), reference, openapi)
    assert refus == []
    assert fige["reponses"]["GET /fiche"] == {"$.neuf": "string"}
    assert gr.verifier(greffe, fige, _plancher(), reference) == []
    sans = gr.Greffe("v9.9.9", (), ("Fiche.neuf",))
    assert gr.verifier(sans, fige, _plancher(), reference)[0].endswith("une greffe est facultative")
    assert _refus(gr.Greffe("v9.9.9", facultatifs=("Fiche.neuf",), champs=("Fiche.neuf",))) == [
        "facultatif Fiche.neuf : n'est pas requis à v9.9.9"
    ]


def _avec_envoi(champs=("nom", "neuf")) -> dict:
    """La release, et `PATCH /fiche`, dont le corps `FicheUpdate` gagne `neuf`."""
    openapi = _openapi()
    openapi["components"]["schemas"]["FicheUpdate"] = {
        "type": "object",
        "properties": {c: {"type": "string"} for c in champs},
    }
    corps = {"schema": {"$ref": "#/components/schemas/FicheUpdate"}}
    openapi["paths"]["/fiche"]["patch"] = {
        "requestBody": {"content": {"application/json": corps}},
        "responses": {},
    }
    return openapi


def test_un_champ_que_l_app_ecrit_se_fige_et_son_retrait_se_voit():
    openapi = _avec_envoi()
    reference = inv.inventaire(openapi)
    plancher = {**_plancher(), "PATCH /fiche": reference["PATCH /fiche"]}
    greffe = gr.Greffe("v9.9.9", (), ("FicheUpdate.neuf",))
    fige, refus = gr.extraire(greffe, plancher, reference, openapi)
    assert (refus, fige["envois"]) == ([], {"PATCH /fiche": ["neuf"]})
    assert gr.verifier(greffe, fige, plancher, reference) == []
    assert gr.envois_perdus([fige], openapi) == []
    #  L'inventaire ne voit pas ce retrait ; `envois_perdus`, si — route retirée comprise.
    ampute = _avec_envoi(("nom",))
    assert inv.inventaire(ampute) == reference
    assert gr.envois_perdus([fige], ampute) == ["PATCH /fiche ← corps.neuf"]
    assert gr.envois_perdus([fige], _openapi()) == ["PATCH /fiche ← corps.neuf"]
    #  Un figé retouché : opération que l'app n'a pas, champ oublié.
    ailleurs = {**fige, "envois": {"PATCH /autre": ["neuf"]}}
    assert "opération inconnue" in gr.verifier(greffe, ailleurs, plancher, reference)[0]
    assert gr.verifier(greffe, {**fige, "envois": {}}, plancher, reference) == [
        "champ FicheUpdate.neuf : figé nulle part"
    ]


# ── Réponses relues et jetons (l'iOS, #3748) ──────────────────────────────────


def _avec_jeton(contrat: dict, op: str) -> dict:
    return {**contrat, op: {**contrat[op], "jeton_appareil": True}}


def test_une_reponse_et_un_jeton_se_figent_par_la_seule_reference():
    reference = _avec_jeton(inv.inventaire(_openapi()), "GET /fiche")
    greffe = gr.Greffe("v9.9.9", reponses=("GET /fiches → $[].neuf",), jetons=("GET /fiche",))
    fige, refus = gr.extraire(greffe, _plancher(), reference, None)
    assert refus == []
    assert fige["reponses"] == {"GET /fiches": {"$[].neuf": "string?"}}
    assert fige["jetons"] == ["GET /fiche"]
    promis = gr.promis(_plancher(), [fige])
    assert promis["GET /fiche"]["jeton_appareil"] is True
    assert promis["GET /fiches"]["reponse"]["$[].neuf"] == "string?"


def test_une_reponse_ou_un_jeton_faux_est_refuse():
    reference = inv.inventaire(_openapi())
    greffe = gr.Greffe(
        "v9.9.9",
        reponses=("GET /fiche → $.inconnu", "GET /fiche → $.id", "GET /greffee → $.neuf"),
        jetons=("GET /fiche",),
    )
    assert gr.extraire(greffe, _plancher(), reference, None)[1] == [
        "réponse GET /fiche → $.inconnu : absente de v9.9.9",
        "réponse GET /fiche → $.id : déjà au plancher — retirer la greffe",
        "réponse GET /greffee → $.neuf : l'opération n'est pas au plancher",
        "jeton GET /fiche : v9.9.9 n'y admet pas le jeton d'un appareil",
    ]


def test_une_greffe_se_juge_sur_le_plancher_augmente_des_precedentes():
    """L'iOS greffe une route à une release, et relit plus tard un champ que la suivante y
    ajoute : sans la première, la seconde serait refusée, et le champ protégé par rien."""
    avant, apres = _openapi(avec_neuf=False), _openapi()
    route, _ = gr.extraire(
        gr.Greffe("v9.9.8", ("/greffee",)), _plancher(), inv.inventaire(avant), None
    )
    socle, reference = gr.promis(_plancher(), [route]), inv.inventaire(apres)
    relu = gr.Greffe("v9.9.9", reponses=("GET /greffee → $.neuf",))
    fige, refus = gr.extraire(relu, socle, reference, None)
    assert (refus, fige["reponses"]) == ([], {"GET /greffee": {"$.neuf": "string?"}})
    assert gr.verifier(relu, fige, socle, reference) == []
    assert gr.verifier(relu, fige, _plancher(), reference) == [
        "réponse GET /greffee → $.neuf : l'opération n'est pas au plancher"
    ]
    promis = gr.promis(_plancher(), [route, fige])
    assert promis["GET /greffee"]["reponse"]["$.neuf"] == "string?"


# ── La CI relit le figé sans l'openapi.json de la release (purgée) ────────────


def _fige_android():
    openapi = _openapi()
    reference = inv.inventaire(openapi)
    greffe = gr.Greffe("v9.9.9", ("/greffee",), ("Fiche.neuf",))
    return greffe, gr.extraire(greffe, _plancher(), reference, openapi)[0], reference


def test_la_greffe_figee_se_verifie_par_la_seule_reference():
    greffe, fige, reference = _fige_android()
    assert gr.verifier(greffe, fige, _plancher(), reference) == []


def test_un_fige_retouche_est_refuse_sans_la_release():
    greffe, fige, reference = _fige_android()
    retype = {**fige, "reponses": {"GET /fiche": {"$.neuf": "integer?"}}}
    assert gr.verifier(greffe, retype, _plancher(), reference)[0].endswith(
        "type différent de la référence de v9.9.9"
    )
    deja = {**fige, "reponses": {**fige["reponses"], "GET /bail": {"$.neuf": "string"}}}
    assert gr.verifier(greffe, deja, _plancher(), reference) == [
        "GET /bail → $.neuf : pas au-dessus du plancher"
    ]
    sans_route = {**fige, "operations": {}}
    assert gr.verifier(greffe, sans_route, _plancher(), reference) == [
        "operations : figé différent de ce que v9.9.9 en donne"
    ]
    vide = {**fige, "reponses": {}}
    assert gr.verifier(greffe, vide, _plancher(), reference) == []  # lu par la route greffée
    sans_rien = {**fige, "operations": {}, "reponses": {}}
    assert "champ Fiche.neuf : figé nulle part" in gr.verifier(
        gr.Greffe("v9.9.9", (), ("Fiche.neuf",)), sans_rien, _plancher(), reference
    )


def _release_purgee():
    raise AssertionError("release lue alors que le figé existant est conforme")


def test_refiger_garde_un_fige_conforme_sans_lire_la_release():
    """La release purgée (vers 8 jours) ne bloque pas `--figer-greffes` : un figé que la
    référence confirme se garde, la release n'est lue que pour une greffe neuve (#3748)."""
    greffe, fige, reference = _fige_android()
    assert gr.refiger(greffe, [fige], _plancher(), reference, _release_purgee) == (fige, [])
    retouche = {**fige, "operations": {}}
    neuf, refus = gr.refiger(greffe, [retouche], _plancher(), reference, lambda: _openapi())
    assert (neuf, refus) == (fige, [])
    sans_champs = gr.Greffe("v9.9.9", ("/greffee",))
    assert gr.refiger(sans_champs, [], _plancher(), reference, _release_purgee)[1] == []


def test_une_reponse_declaree_absente_du_fige_est_refusee():
    reference = inv.inventaire(_openapi())
    greffe = gr.Greffe("v9.9.9", reponses=("GET /fiches → $[].neuf",))
    fige = {"au_dessus": "v9.9.9", "operations": {}, "reponses": {}, "jetons": []}
    assert gr.verifier(greffe, fige, _plancher(), reference) == [
        "réponse GET /fiches → $[].neuf : absente du figé"
    ]


def test_l_android_ne_declare_ni_reponses_ni_jetons():
    greffe = gr.Greffe("v3.158.1", jetons=("GET /flux",))
    valeurs = da.lire_plancher_env(PLANCHER_ENV)
    assert da.ecarts_au_depot("app 1", "v1", "v3.155.0", (greffe,), valeurs) == [
        "app 1 : `plancher.env` ne porte ni chemins relus ni jetons — greffe à revoir"
    ]


# ── La déclaration iOS est celle de son dépôt (routes par porte) ──────────────

PLANCHER_PY = 'VERSION = "v3.126.10"\nRAISON = "x"\n'
CONTRAT_PY = """
AU_DESSUS_DU_PLANCHER: dict[str, tuple[str, str, tuple[str, ...]]] = {
    # « moderation » retirée
    "agenda": ("v3.128.0", "raison", ("/tickets/{ticket_id}/agenda",)),
    "mesureParJeton": ("v3.132.0", "raison", ()),
}
"""


def test_le_depot_ios_se_lit_sans_l_importer():
    plancher, portes = da.lire_depot_ios(PLANCHER_PY, CONTRAT_PY)
    assert plancher == "v3.126.10"
    assert portes["agenda"] == ("v3.128.0", "raison", ("/tickets/{ticket_id}/agenda",))
    assert da.lire_depot_ios(PLANCHER_PY, "X = 1\n")[1] == {}


def test_une_declaration_ios_conforme_passe_et_un_oubli_est_refuse():
    plancher, portes = da.lire_depot_ios(PLANCHER_PY, CONTRAT_PY)
    complete = (
        gr.Greffe("v3.128.0", ("/tickets/{ticket_id}/agenda",)),
        gr.Greffe("v3.132.0", jetons=("GET /flux",)),
    )
    assert da.ecarts_au_depot_ios("ios 1", "v3.126.10", complete, plancher, portes) == []
    assert da.ecarts_au_depot_ios("ios 1", "v3.126.10", (), plancher, portes) == [
        "ios 1 : route /tickets/{ticket_id}/agenda (v3.128.0) greffée au dépôt, non déclarée",
        "ios 1 : porte mesureParJeton (v3.132.0) sans route, sans greffe déclarée à son étiquette",
    ]
    inventee = complete + (gr.Greffe("v3.131.0", ("/televisions",)),)
    assert da.ecarts_au_depot_ios("ios 1", "v3.109.0", inventee, plancher, portes) == [
        "ios 1 : plancher déclaré « v3.109.0 », « v3.126.10 » au dépôt",
        "ios 1 : route /televisions (v3.131.0) déclarée, absente du dépôt",
    ]


def test_une_porte_ios_qui_n_ouvre_qu_une_page_du_site_se_declare():
    """« Départs » (1.5) : l'app n'appelle aucune route, elle renvoie à une page du site."""
    portes = {"departs": ("v4.56.0", "raison", ())}
    page = (gr.Greffe("v4.56.0", pages=("/espace-cs",)),)
    assert da.ecarts_au_depot_ios("ios 1", "v4.44.0", page, "v4.44.0", portes) == []
    muette = (gr.Greffe("v4.56.0"),)
    assert len(da.ecarts_au_depot_ios("ios 1", "v4.44.0", muette, "v4.44.0", portes)) == 1
