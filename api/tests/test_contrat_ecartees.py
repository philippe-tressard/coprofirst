"""Les routes dépréciées qu'une version d'app ne compile pas ne la retiennent plus (#3271).

Une route écartée à tort se retirerait sous une app installée qui l'emploie : la déclaration
se vérifie donc contre le plancher figé et contre le dépôt de l'app, et ne s'étend à aucune
autre route. Aucune version publiée n'en déclare encore : les fautes s'injectent.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from app.contrat import circulation as circ
from app.contrat import ecartees as ec
from app.contrat import greffe as gr
from app.contrat import versions_publiees as publiees
from tests.aides_remontees_bug import importer_script

#: Ce que l'Android a déclaré la première fois (coprofirst-android#747).
ECRANS = (
    "/ecrans",
    "/ecrans/{ecran_id}",
    "/ecrans/moi/affiches",
    "/ecrans/moi/affiches/{affiche_id}/images/{rang}",
)


def _op(deprecie=False, reponse=None):
    return {"deprecie": deprecie, "entree": [], "reponse": reponse or {"$": "objet"}}


FIGE = {
    "GET /vieille": _op(True),
    "POST /vieille": _op(True),
    "POST /vieille/gardee": _op(),
    "GET /mixte": _op(True),
    "PUT /mixte": _op(),
}


@pytest.fixture
def version(tmp_path, monkeypatch):
    monkeypatch.setattr(publiees, "DOSSIER", tmp_path)

    def figer(*ecartees, greffe=None, figee=None):
        v = circ.VersionPubliee(
            "app-essai",
            "9.9",
            "v0.0.0",
            "essai",
            "v9.9.0",
            "essai",
            greffes=(greffe,) if greffe else (),
            ecartees=ecartees,
        )
        v.fichier.write_text(json.dumps({"operations": FIGE}))
        if greffe:
            fige = {"au_dessus": greffe.au_dessus, "operations": {}, "reponses": {}, "jetons": []}
            v.fichier_greffes.write_text(json.dumps({"greffes": [{**fige, **(figee or {})}]}))
        return v

    return figer


def _sans(*operations):
    return {op: x for op, x in FIGE.items() if op not in operations}


def test_une_route_ecartee_se_retire_et_la_meme_non_declaree_reste_refusee(version):
    retire = _sans("GET /vieille", "POST /vieille")
    assert circ.ruptures(retire, (version("/vieille"),), {}) == []
    assert len(circ.ruptures(retire, (version(),), {})) == 2


def test_un_chemin_ecarte_ne_dit_rien_des_chemins_qu_il_commence(version):
    """`/ecrans` écartée, l'app TV garde `POST /ecrans/appairage`."""
    assert circ.ruptures(_sans("POST /vieille/gardee"), (version("/vieille"),), {}) == [
        "app-essai 9.9 : POST /vieille/gardee — la version publiée s'en sert peut-être"
    ]


def test_le_contrat_fige_garde_les_routes_ecartees(version):
    v = version("/vieille")
    assert circ.contrat_fige(v)["operations"] == FIGE
    assert set(circ.contrat_promis(v)) == set(_sans("GET /vieille", "POST /vieille"))


def test_ce_qu_une_greffe_ajoute_a_une_route_ecartee_part_avec_elle(version):
    """Un champ greffé se fige sur chaque route de son schéma, celles qu'on écarte comprises."""
    figee = {
        "reponses": {"GET /vieille": {"$.neuf": "string?"}},
        "envois": {"POST /vieille": ["neuf"], "PUT /mixte": ["neuf"]},
    }
    v = version("/vieille", greffe=gr.Greffe("v9.9.9", champs=("Fiche.neuf",)), figee=figee)
    assert circ.ruptures(_sans("GET /vieille", "POST /vieille"), (v,), {}) == []
    assert circ.envois_perdus(v, {"paths": {}}) == ["PUT /mixte ← corps.neuf"]


def test_une_route_absente_du_plancher_ou_non_depreciee_est_refusee(version):
    assert circ.ecartees_fausses((version("/vieille"),)) == []
    assert circ.ecartees_fausses((version("/inconnue"),)) == [
        "app-essai 9.9 : route écartée /inconnue, absente du plancher"
    ]
    assert circ.ecartees_fausses((version("/mixte"),)) == [
        "app-essai 9.9 : route écartée PUT /mixte, non dépréciée au plancher"
    ]


def test_une_route_dont_l_app_dit_se_servir_ne_s_ecarte_pas(version):
    for greffe in (
        gr.Greffe("v9.9.9", reponses=("GET /vieille → $.neuf",)),
        gr.Greffe("v9.9.9", jetons=("GET /vieille",)),
    ):
        assert circ.ecartees_fausses((version("/vieille", greffe=greffe),)) == [
            "app-essai 9.9 : route écartée /vieille, dont une greffe dit que l'app se sert"
        ]


def test_les_versions_publiees_n_ecartent_que_ce_qu_elles_peuvent():
    assert circ.ecartees_fausses() == []


def test_sur_les_vrais_planchers_le_marquage_decide():
    """L'Android 0.8.400 a lu ces routes dépréciées ; l'iOS 1.3, avant l'annonce, non."""
    par_nom = {v.nom: replace(v, ecartees=ECRANS) for v in circ.EN_CIRCULATION}
    recente, ancienne = par_nom["coprofirst-android 0.8.400"], par_nom["coprofirst-ios 1.3"]
    assert circ.ecartees_fausses((recente,)) == []
    assert "POST /ecrans/appairage" in circ.contrat_promis(recente)
    assert not {"GET /ecrans", "DELETE /ecrans/{ecran_id}"} & set(circ.contrat_promis(recente))
    assert len(circ.ecartees_fausses((ancienne,))) == 5


# ── La déclaration est celle du dépôt de l'app ────────────────────────────────


def test_l_ios_se_lit_en_tuple_ou_en_dictionnaire_et_rien_d_autre():
    assert ec.lire_ios('VERSION = "v1"\n') == ()
    assert ec.lire_ios('ECARTEES = ("/a", "/b")\n') == ("/a", "/b")
    assert ec.lire_ios('ECARTEES: dict[str, str] = {"/a": "raison"}\n') == ("/a",)
    for illisible in ('ECARTEES = "/a /b"\n', "ECARTEES = (1,)\n", "ECARTEES = tuple(X)\n"):
        with pytest.raises(ValueError):
            ec.lire_ios(illisible)


DEPOTS = {
    "coprofirst-android": {
        "contrat/plancher.env": 'PLANCHER=v4.5.0\nECARTEES="/a /b/{id}"\n',
    },
    "coprofirst-ios": {
        "scripts/generateurs/_plancher.py": 'VERSION = "v4.5.0"\nECARTEES = ("/a", "/b/{id}")\n',
        "scripts/generateurs/contrat.py": "AU_DESSUS_DU_PLANCHER = {}\n",
    },
}


def test_le_script_refuse_tout_ecart_avec_le_depot_de_l_app(monkeypatch):
    script = importer_script(monkeypatch, "check_versions_en_circulation")
    for app, fichiers in DEPOTS.items():

        class Sources:
            def lire(self, _revision, chemin, fichiers=fichiers):
                return fichiers[chemin]

        def ecarts(*ecartees, app=app):
            v = circ.VersionPubliee(app, "1", "v4.5.0", "x", "v1.0.0", "x", ecartees=ecartees)
            return script._greffes_au_depot(v, "v1.0.0", Sources())

        assert ecarts("/b/{id}", "/a") == [], app
        assert ecarts("/a") == [
            f"{app} 1 : route /b/{{id}} écartée au dépôt (v1.0.0), non déclarée"
        ]
        assert ecarts("/a", "/b/{id}", "/c") == [
            f"{app} 1 : route /c déclarée écartée, que le dépôt (v1.0.0) n'écarte pas"
        ]


def test_le_script_juge_les_routes_ecartees(monkeypatch, capsys):
    """Le contrôle de la CI appelle la règle : une déclaration fausse sort en 1."""
    script = importer_script(monkeypatch, "check_versions_en_circulation")
    v = next(v for v in circ.EN_CIRCULATION if v.nom == "coprofirst-ios 1.3")
    monkeypatch.setattr(circ, "EN_CIRCULATION", (replace(v, ecartees=("/ecrans",)),))
    for muet in ("etiquettes_et_annonces", "planchers_faux", "greffes_fausses"):
        monkeypatch.setattr(script, muet, lambda *_: [])
    monkeypatch.setattr(script, "greffes_hors_depot", lambda *_: [])
    monkeypatch.setattr(script, "etiquettes", lambda _app: {})
    monkeypatch.setattr(script.an, "ANNONCEES", ())
    monkeypatch.setattr(script.sys, "argv", ["controle"])
    assert script.main() == 1
    assert "GET /ecrans, non dépréciée au plancher" in capsys.readouterr().out
