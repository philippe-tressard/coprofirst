"""La réponse d'une route du plancher, servie enrichie au-dessus, se fige et se confronte (#4397).

`REPONSES` de l'Android : `/route:methode`. La route et la méthode sont au plancher, donc
`GREFFES` et `METHODES` les refusent, et `CHAMPS` refuse un champ requis ; sans déclaration à
elle, le serveur pouvait retirer un champ que l'app publiée lit.
"""

from __future__ import annotations

import pytest

from app.contrat import circulation as circ
from app.contrat import ecartees as ec
from app.contrat import greffe as gr
from app.contrat import inventaire as inv
from tests.aides_depot_app import DepotDApp
from tests.aides_remontees_bug import importer_script

LIRE = "GET /demandes"
CITE = "/demandes:get"
TEXTE = {"type": "string"}
NEUFS = {
    "suivi": TEXTE,
    "codes": {"type": "array", "items": TEXTE},
    "remise": {"type": "object", "properties": {"le": TEXTE}, "required": ["le"]},
}


def _greffe(*cites, **autres):
    return gr.Greffe("v9.9.9", enrichies=cites or (CITE,), **autres)


def _openapi(neufs=NEUFS, requis=None, nom=TEXTE) -> dict:
    schema = {"type": "object", "properties": {"nom": nom, **neufs}}
    schema["required"] = ["nom", *(neufs if requis is None else requis)]
    liste = {"type": "array", "items": {"$ref": "#/components/schemas/Suivie"}}
    lire = {"responses": {"200": {"content": {"application/json": {"schema": liste}}}}}
    return {
        "paths": {"/demandes": {"get": lire, "post": {"responses": {}}}, "/neuve": {"get": lire}},
        "components": {"schemas": {"Suivie": schema}},
    }


HAUT = inv.inventaire(_openapi())
BAS = inv.inventaire(_openapi({}))
PLANCHER = {op: BAS[op] for op in (LIRE, "POST /demandes")}


def _extraire(greffe=None, reference=HAUT, plancher=PLANCHER):
    #  Sans `openapi.json` : la référence dit toute la réponse.
    return gr.extraire(greffe or _greffe(), plancher, reference, None)


def _version(app="app", **autres):
    return circ.VersionPubliee(app, "9", "v1.0.0", "p", "v9.0.0", "essai", **autres)


def _ruptures(monkeypatch, servi, fige):
    monkeypatch.setattr(circ, "contrat_fige", lambda v: {"operations": PLANCHER})
    monkeypatch.setattr(circ, "greffes_figees", lambda v: [fige])
    return circ.ruptures(servi, (_version(greffes=(_greffe(),)),), {})


def test_chaque_champ_ajoute_se_fige_au_type_de_la_reference():
    fige, refus = _extraire()
    assert refus == []
    assert fige["operations"] == {}, "la route reste celle du plancher"
    assert fige["reponses"] == {
        LIRE: {
            "$[].codes": "liste",
            "$[].codes[]": "string",
            "$[].remise": "objet",
            "$[].remise.le": "string",
            "$[].suivi": "string",
        }
    }
    assert gr.verifier(_greffe(), fige, PLANCHER, HAUT) == []


@pytest.mark.parametrize(
    ("servi", "perdus"),
    [
        (_openapi({c: s for c, s in NEUFS.items() if c != "suivi"}), ["$[].suivi"]),
        (_openapi({**NEUFS, "codes": TEXTE}), ["$[].codes", "$[].codes[]"]),
        (_openapi(requis=("codes", "remise")), ["$[].suivi"]),
    ],
    ids=["retire", "change de forme", "devient facultatif"],
)
def test_un_champ_lu_par_une_version_en_circulation_ne_se_retire_pas(monkeypatch, servi, perdus):
    fige = _extraire()[0]
    assert _ruptures(monkeypatch, HAUT, fige) == []
    assert _ruptures(monkeypatch, inv.inventaire(servi), fige) == [
        f"app 9 : {LIRE} → {c} — la version publiée s'en sert peut-être" for c in perdus
    ]


def test_un_champ_du_plancher_resserre_se_fige_resserre(monkeypatch):
    """L'app compile le schéma neuf : revenir au type du plancher la casserait."""
    plancher = inv.inventaire(_openapi({}, nom={"anyOf": [TEXTE, {"type": "null"}]}))
    fige, refus = _extraire(plancher=plancher)
    assert (refus, fige["reponses"][LIRE]["$[].nom"]) == ([], "string")
    assert gr.verifier(_greffe(), fige, plancher, HAUT) == []
    promis = gr.promis(plancher, [fige])
    assert inv.comparer(promis, plancher).retraits[0] == f"{LIRE} → $[].nom"


@pytest.mark.parametrize(
    ("cite", "attendu"),
    [
        ("/demandes", "réponse enrichie /demandes : ne s'écrit pas /route:methode"),
        ("/demandes:GET", "réponse enrichie /demandes:GET : ne s'écrit pas /route:methode"),
        (
            "/neuve:get",
            "réponse enrichie /neuve:get : la route n'est pas au plancher — une route neuve se greffe",
        ),
        (
            "/demandes:delete",
            "réponse enrichie /demandes:delete : la méthode n'est pas au plancher — elle se greffe",
        ),
        (
            "/demandes:post",
            "réponse enrichie /demandes:post : déjà au plancher — retirer la greffe",
        ),
    ],
)
def test_une_reponse_mal_declaree_est_refusee(cite, attendu):
    fige, refus = _extraire(_greffe(cite))
    assert (refus, fige["reponses"]) == ([attendu], {})
    #  La CI le relit sans la release.
    assert gr.verifier(_greffe(cite), fige, PLANCHER, HAUT) == [attendu]


def test_un_champ_seulement_deprecie_n_enrichit_rien():
    deprecie = inv.inventaire(_openapi({}, nom={**TEXTE, "deprecated": True}))
    assert deprecie[LIRE] != PLANCHER[LIRE]
    assert _extraire(reference=deprecie)[1] == [
        f"réponse enrichie {CITE} : déjà au plancher — retirer la greffe"
    ]


def test_une_reponse_absente_de_la_release_est_refusee():
    reference = {op: x for op, x in HAUT.items() if op != LIRE}
    assert _extraire(reference=reference)[1] == [f"réponse enrichie {CITE} : absente de v9.9.9"]


def test_une_release_qui_ne_garde_pas_le_plancher_est_refusee():
    #  Le build de l'app l'exige aussi : le schéma neuf est celui du plancher, plus des champs.
    sans_nom = inv.inventaire(_openapi())
    del sans_nom[LIRE]["reponse"]["$[].nom"]
    assert _extraire(reference=sans_nom)[1] == [
        f"réponse enrichie {CITE} : v9.9.9 n'y garde pas le plancher ({LIRE} → $[].nom)"
    ]


def test_une_release_qui_exige_plus_que_le_plancher_est_refusee():
    #  L'app envoie la demande du plancher : elle serait refusée.
    exigeante = inv.inventaire(_openapi())
    exigeante[LIRE]["entree"] = ["query:annee"]
    assert _extraire(reference=exigeante)[1] == [
        f"réponse enrichie {CITE} : v9.9.9 n'y garde pas le plancher ({LIRE} ← query:annee)"
    ]


def test_un_fige_retouche_est_refuse_sans_la_release():
    fige = _extraire()[0]
    chemins = fige["reponses"][LIRE]
    sans = {c: t for c, t in chemins.items() if c != "$[].suivi"}
    assert gr.verifier(_greffe(), {**fige, "reponses": {LIRE: sans}}, PLANCHER, HAUT) == [
        f"réponse {LIRE} → $[].suivi : absente du figé"
    ]
    trop = {**chemins, "$[].invente": "string"}
    assert gr.verifier(_greffe(), {**fige, "reponses": {LIRE: trop}}, PLANCHER, HAUT) == [
        f"{LIRE} → $[].invente : type différent de la référence de v9.9.9"
    ]
    figee_non_declaree = gr.verifier(gr.Greffe("v9.9.9"), fige, PLANCHER, HAUT)
    assert len(figee_non_declaree) == len(chemins)


def test_un_fige_neuf_ne_lit_pas_la_release():
    def purgee():
        raise AssertionError("la release est purgée")

    fige, refus = gr.refiger(_greffe(), [], PLANCHER, HAUT, purgee)
    assert (refus, list(fige["reponses"])) == ([], [LIRE])


def test_une_route_dont_l_app_lit_la_reponse_enrichie_ne_s_ecarte_pas():
    ancien = {op: {**x, "deprecie": True} for op, x in PLANCHER.items()}
    assert ec.mal_declarees("app 9", ("/demandes",), ancien, ()) == []
    assert ec.mal_declarees("app 9", ("/demandes",), ancien, (_greffe(),)) == [
        "app 9 : route écartée /demandes, dont une greffe dit que l'app se sert"
    ]


# ── La déclaration est celle du dépôt de l'app ─────────────────────────────────


def _au_depot(monkeypatch, version, **fichiers):
    controle = importer_script(monkeypatch, "check_versions_en_circulation")
    return controle._greffes_au_depot(version, "v9.0.0", DepotDApp(**fichiers))


def test_l_android_declare_la_reponse_de_son_depot(monkeypatch):
    def ecarts(env, *cites):
        version = _version("coprofirst-android", greffes=(gr.Greffe("v9.9.9", enrichies=cites),))
        return _au_depot(monkeypatch, version, plancher=env)

    env = f'PLANCHER=v1.0.0\nAU_DESSUS=v9.9.9\nREPONSES="{CITE}"\n'
    fin = "à l'étiquette v9.0.0 (contrat/plancher.env)"
    assert ecarts(env, CITE) == []
    assert ecarts(env) == [f"coprofirst-android 9 : REPONSES déclaré «  », « {CITE} » {fin}"]
    assert ecarts(env.replace("REPONSES", "# REPONSES"), CITE) == [
        f"coprofirst-android 9 : REPONSES déclaré « {CITE} », «  » {fin}"
    ]


def test_l_ios_ne_declare_pas_ce_que_son_depot_ne_dit_pas(monkeypatch):
    """Rien ne la confronterait : elle se déclare par ses chemins (`reponses`)."""
    ecarts = _au_depot(
        monkeypatch,
        _version("coprofirst-ios", greffes=(_greffe(jetons=("GET /x",)),)),
        _plancher='VERSION = "v1.0.0"\n',
        contrat="AU_DESSUS_DU_PLANCHER = {}\n",
    )
    assert ecarts == [
        f"coprofirst-ios 9 : réponse enrichie {CITE} (v9.9.9) déclarée, que le dépôt de l'iOS ne "
        "dit pas — la déclarer par ses chemins (`reponses`)"
    ]


def test_sur_la_vraie_route_des_demandes():
    """La première déclarée (coprofirst-android#812), sur le vrai serveur. Le plancher est ce
    qu'il sert, sans les champs neufs : un vrai plancher finit par quitter la circulation."""
    from app.main import app

    op, neufs = "GET /acces/mes-commandes", {"$[].suivi", "$[].codes", "$[].codes[]"}
    servi = inv.inventaire(app.openapi())
    lus = {c: t for c, t in servi[op]["reponse"].items() if c not in neufs}
    greffe = gr.Greffe("v4.82.2", enrichies=("/acces/mes-commandes:get",))
    fige, refus = _extraire(greffe, servi, {op: {**servi[op], "reponse": lus}})
    assert (refus, set(fige["reponses"][op])) == ([], neufs)
