"""Une méthode qu'une route du plancher gagne au-dessus se fige et se confronte (#4357).

`METHODES` de l'Android, `METHODES_AJOUTEES` de l'iOS : `/route:methode`. La route est au
plancher, donc `GREFFES` la refuse ; sans déclaration à elle, la méthode pouvait partir du
serveur sous une app publiée qui l'appelle.
"""

from __future__ import annotations

import pytest

from app.contrat import circulation as circ
from app.contrat import depots_des_apps as da
from app.contrat import ecartees as ec
from app.contrat import greffe as gr
from app.contrat import inventaire as inv
from tests.aides_depot_app import DepotDApp
from tests.aides_remontees_bug import importer_script

OTER = "DELETE /photo/{id}"
CITE = "/photo/{id}:delete"
GREFFE = gr.Greffe("v9.9.9", methodes=(CITE,))
CHAMPS = {"image": {"type": "string"}}


def _openapi(methodes=("post", "delete")) -> dict:
    corps = {"schema": {"$ref": "#/components/schemas/Photo"}}
    operation = {"requestBody": {"content": {"application/json": corps}}, "responses": {}}
    return {
        "paths": {
            "/photo/{id}": dict.fromkeys(methodes, operation),
            "/neuve": {"get": {"responses": {}}},
        },
        "components": {
            "schemas": {"Photo": {"type": "object", "properties": CHAMPS, "required": ["image"]}}
        },
    }


HAUT = inv.inventaire(_openapi())
PLANCHER = {"POST /photo/{id}": HAUT["POST /photo/{id}"]}


def _extraire(greffe=GREFFE, reference=None, plancher=None):
    #  Sans `openapi.json` : la référence dit tout d'une méthode, comme d'une route.
    return gr.extraire(greffe, plancher or PLANCHER, reference or HAUT, None)


def _version(app="app", **autres):
    return circ.VersionPubliee(app, "9", "v1.0.0", "p", "v9.0.0", "essai", **autres)


def test_la_methode_se_fige_entiere_et_son_retrait_est_refuse(monkeypatch):
    fige, refus = _extraire()
    assert (refus, fige["operations"]) == ([], {OTER: HAUT[OTER]})
    assert HAUT[OTER]["entree"] == ["corps.image"], "le témoin ne dirait rien d'une entrée neuve"
    assert gr.verifier(GREFFE, fige, PLANCHER, HAUT) == []

    monkeypatch.setattr(circ, "contrat_fige", lambda v: {"operations": PLANCHER})
    monkeypatch.setattr(circ, "greffes_figees", lambda v: [fige])
    version = (_version(greffes=(GREFFE,)),)
    assert circ.ruptures(HAUT, version, {}) == []
    assert circ.ruptures(PLANCHER, version, {}) == [
        f"app 9 : {OTER} — la version publiée s'en sert peut-être"
    ]


@pytest.mark.parametrize(
    ("cite", "attendu"),
    [
        ("/photo/{id}", "méthode /photo/{id} : ne s'écrit pas /route:methode"),
        (":delete", "méthode :delete : ne s'écrit pas /route:methode"),
        ("/photo/{id}:DELETE", "méthode /photo/{id}:DELETE : ne s'écrit pas /route:methode"),
        ("/photo/{id}:oter", "méthode /photo/{id}:oter : ne s'écrit pas /route:methode"),
        ("/photo/{id}:deleted", "méthode /photo/{id}:deleted : ne s'écrit pas /route:methode"),
        ("/photo/{id}:put", "méthode /photo/{id}:put : absente de v9.9.9"),
        ("/photo/{id}:post", "méthode /photo/{id}:post : déjà au plancher — retirer la greffe"),
        (
            "/neuve:get",
            "méthode /neuve:get : la route n'est pas au plancher — une route neuve se greffe",
        ),
        (
            "/inconnue:get",
            "méthode /inconnue:get : la route n'est pas au plancher — une route neuve se greffe",
        ),
    ],
)
def test_une_methode_mal_declaree_est_refusee(cite, attendu):
    mauvaise = gr.Greffe("v9.9.9", methodes=(cite,))
    fige, refus = _extraire(mauvaise)
    assert (refus, fige["operations"]) == ([attendu], {})
    #  La CI le relit sans la release.
    assert gr.verifier(mauvaise, fige, PLANCHER, HAUT) == [attendu]


def test_un_fige_retouche_est_refuse_sans_la_release():
    fige = _extraire()[0]
    ecart = ["operations : figé différent de ce que v9.9.9 en donne"]
    for operations in ({}, {OTER: {**HAUT[OTER], "entree": []}}):
        assert gr.verifier(GREFFE, {**fige, "operations": operations}, PLANCHER, HAUT) == ecart
    assert gr.verifier(gr.Greffe("v9.9.9"), fige, PLANCHER, HAUT) == ecart, "figée, non déclarée"


def test_une_route_peut_gagner_un_corps_et_une_methode():
    """La méthode écrit le champ neuf du corps, sans être au plancher : elle se juge à part."""
    release = _openapi()
    photo = release["components"]["schemas"]["Photo"]
    photo["properties"] = {**CHAMPS, "legende": {"type": "string"}}
    haut = inv.inventaire(release)
    greffe = gr.Greffe(
        "v9.9.9", champs=("Photo.legende",), corps=("/photo/{id}",), methodes=(CITE,)
    )
    fige, refus = gr.extraire(greffe, PLANCHER, haut, release)
    assert refus == []
    assert fige["envois"][OTER] == ["legende"], "le témoin ne combinerait rien"
    assert gr.verifier(greffe, fige, PLANCHER, haut) == []


def test_un_fige_neuf_ne_lit_pas_la_release():
    def purgee():
        raise AssertionError("la release est purgée")

    fige, refus = gr.refiger(GREFFE, [], PLANCHER, HAUT, purgee)
    assert (refus, list(fige["operations"])) == ([], [OTER])


def test_une_route_ne_s_ecarte_pas_si_l_app_en_appelle_une_methode():
    """`ECARTEES` ôte toutes les méthodes d'un chemin : la greffe cesserait d'être protégée."""
    ancien = {op: {**x, "deprecie": True} for op, x in PLANCHER.items()}
    assert ec.mal_declarees("app 9", ("/photo/{id}",), ancien, ()) == []
    assert ec.mal_declarees("app 9", ("/photo/{id}",), ancien, (GREFFE,)) == [
        "app 9 : route écartée /photo/{id}, dont une greffe dit que l'app se sert"
    ]


# ── La déclaration est celle du dépôt de l'app ─────────────────────────────────

ENV = f'PLANCHER=v1.0.0\nAU_DESSUS=v9.9.9\nMETHODES="{CITE}"\n'
CONTRAT_PY = f"""AU_DESSUS_DU_PLANCHER = {{"retrait": ("v9.9.9", "raison", ())}}
METHODES_AJOUTEES: dict[str, tuple[str, ...]] = {{"retrait": ("{CITE}",)}}
"""


def _au_depot(monkeypatch, version, **fichiers):
    controle = importer_script(monkeypatch, "check_versions_en_circulation")
    return controle._greffes_au_depot(version, "v9.0.0", DepotDApp(**fichiers))


def test_l_android_declare_la_methode_de_son_depot(monkeypatch):
    def ecarts(env, *methodes):
        version = _version("coprofirst-android", greffes=(gr.Greffe("v9.9.9", methodes=methodes),))
        return _au_depot(monkeypatch, version, plancher=env)

    fin = "à l'étiquette v9.0.0 (contrat/plancher.env)"
    assert ecarts(ENV, CITE) == []
    assert ecarts(ENV) == [f"coprofirst-android 9 : METHODES déclaré «  », « {CITE} » {fin}"]
    assert ecarts(ENV.replace("METHODES", "# METHODES"), CITE) == [
        f"coprofirst-android 9 : METHODES déclaré « {CITE} », «  » {fin}"
    ]


def test_l_ios_declare_la_methode_de_son_depot(monkeypatch):
    def ecarts(*greffes, contrat=CONTRAT_PY):
        version = _version("coprofirst-ios", greffes=greffes)
        plancher = 'VERSION = "v1.0.0"\n'
        return _au_depot(monkeypatch, version, _plancher=plancher, contrat=contrat)

    assert ecarts(GREFFE) == []
    oubliee = (
        f"coprofirst-ios 9 : méthode {CITE} (v9.9.9) ajoutée au dépôt (`METHODES_AJOUTEES`), "
        "non déclarée"
    )
    #  La porte porte une autre greffe : la méthode oubliée se voit quand même.
    assert ecarts(gr.Greffe("v9.9.9", jetons=("GET /x",))) == [oubliee]
    assert oubliee in ecarts(gr.Greffe("v9.9.8", methodes=(CITE,)))
    sans = CONTRAT_PY.splitlines()[0] + "\n"
    assert ecarts(GREFFE, contrat=sans) == [
        f"coprofirst-ios 9 : méthode {CITE} (v9.9.9) déclarée, absente du dépôt "
        "(`METHODES_AJOUTEES`)"
    ]


def test_une_methode_de_l_ios_sans_porte_ou_illisible_ne_se_tait_pas():
    with pytest.raises(ValueError, match="METHODES_AJOUTEES sans porte : x"):
        da.lire_methodes_ajoutees(f'METHODES_AJOUTEES = {{"x": ("{CITE}",)}}\n')
    porte = 'AU_DESSUS_DU_PLANCHER = {"x": ("v9.9.9", "raison", ())}\n'
    #  La virgule oubliée : la chaîne se lirait lettre par lettre.
    with pytest.raises(ValueError, match="METHODES_AJOUTEES"):
        da.lire_methodes_ajoutees(porte + f'METHODES_AJOUTEES = {{"x": ("{CITE}")}}\n')
    assert da.lire_methodes_ajoutees(porte) == set()


def test_sur_la_vraie_route_de_la_photo():
    """La première déclarée (coprofirst-android#798), sur le vrai serveur. Le plancher est ce
    qu'il sert, sans la méthode : un vrai plancher finit par quitter la circulation."""
    from app.main import app

    servi = inv.inventaire(app.openapi())
    plancher = {op: x for op, x in servi.items() if op != "DELETE /uploads/avatar"}
    greffe = gr.Greffe("v4.76.0", methodes=("/uploads/avatar:delete",))
    fige, refus = _extraire(greffe, servi, plancher)
    assert (refus, list(fige["operations"])) == ([], ["DELETE /uploads/avatar"])
