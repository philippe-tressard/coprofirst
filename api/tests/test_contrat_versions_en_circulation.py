"""Le serveur ne casse aucune version publiée des apps (#2744).

Le contrat COURANT est comparé au contrat FIGÉ de chaque version en circulation
(`app/contrat/versions_publiees.py`) par le jugement du contrat lui-même
(`inventaire.comparer`) : une opération retirée, un champ de réponse retiré ou
retypé, une entrée requise neuve casseraient l'app installée.
"""

from __future__ import annotations

import json
from datetime import date

import pytest

from app.contrat import circulation as circ
from app.contrat import greffe as gr
from app.contrat import inventaire as inv
from app.contrat import versions_publiees as publiees
from tests.aides_routes_front import _page_existe


@pytest.fixture(scope="module")
def courant():
    from app.main import app

    return inv.inventaire(app.openapi())


def test_aucune_version_publiee_n_est_cassee(courant):
    """LE garde-fou, requis sur chaque PR (suite pytest)."""
    assert circ.ruptures(courant) == []


@pytest.mark.parametrize("version", circ.EN_CIRCULATION, ids=lambda v: v.nom)
def test_retirer_une_route_d_une_version_publiee_fait_passer_le_controle_au_rouge(courant, version):
    """Faute injectée sur le VRAI contrat : une route que cette version a compilée disparaît."""
    retiree = sorted(circ.contrat_promis(version))[0]
    ampute = {k: op for k, op in courant.items() if k != retiree}
    assert any(retiree in m for m in circ.ruptures(ampute, (version,)))


def test_chaque_page_du_site_qu_ouvre_une_version_publiee_existe():
    """Une porte sans route renvoie à une page du site : le contrat ne la tient pas, ceci si."""
    pages = {p for v in circ.EN_CIRCULATION for g in v.greffes for p in g.pages}
    assert pages, "cas zéro : aucune page déclarée"
    assert [p for p in sorted(pages) if not _page_existe(p)] == []
    assert not _page_existe("/page-disparue")


def test_chaque_contrat_fige_est_une_reference_bien_formee():
    """Forme et empreinte d'une référence. Qu'il soit CELLE de son plancher se vérifie
    contre l'étiquette du serveur : `scripts/check_versions_en_circulation.py` (CI)."""
    assert circ.EN_CIRCULATION, "cas zéro : aucune version déclarée ne protège rien"
    for v in circ.EN_CIRCULATION:
        fige = circ.contrat_fige(v)
        assert set(fige) == {"version", "empreinte", "operations"}, v.nom
        assert fige["empreinte"] == inv.empreinte(fige["operations"]), v.nom
        assert len(fige["operations"]) > 100, v.nom
        assert v.app in circ.APPS and circ.ETIQUETTE_VERSION.match(v.etiquette), v.nom


def test_aucun_contrat_fige_orphelin():
    """Un fichier figé sans entrée ne protège rien, et laisse croire le contraire ; une
    greffe déclarée sans son fichier figé ne protégerait rien non plus (#3722)."""
    attendus = {v.fichier.name for v in circ.EN_CIRCULATION} | {
        v.fichier_greffes.name for v in circ.EN_CIRCULATION if v.greffes
    }
    assert {f.name for f in publiees.DOSSIER.glob("*.json")} == attendus


def test_chaque_greffe_figee_est_celle_declaree():
    """Le fichier figé porte les greffes déclarées, dans l'ordre. Qu'il soit celui que la
    release `au_dessus` donne se vérifie par `scripts/check_versions_en_circulation.py`."""
    for v in circ.EN_CIRCULATION:
        figees = circ.greffes_figees(v)
        assert [g["au_dessus"] for g in figees] == [g.au_dessus for g in v.greffes], v.nom
        for g, declaree in zip(figees, v.greffes, strict=True):
            assert set(g) - set(gr.ENVOYES) == {"au_dessus", "operations", "reponses", "jetons"}, (
                v.nom
            )
            fige = g["operations"] or g["reponses"] or g["jetons"] or any(map(g.get, gr.ENVOYES))
            assert fige or declaree.pages, f"{v.nom} : greffe vide"


def test_le_serveur_lit_encore_ce_que_chaque_version_envoie():
    """Un champ du corps retiré serait ignoré sans un mot : la saisie de l'app se perdrait."""
    from app.main import app

    openapi, envois = app.openapi(), 0
    for v in circ.EN_CIRCULATION:
        figees = circ.greffes_figees(v)
        envois += sum(len(c) for g in figees for c in g.get("envois", {}).values())
        assert circ.envois_perdus(v, openapi) == [], v.nom
    assert envois, "cas zéro : aucun envoi figé, le contrôle ne lirait rien"


# ── Les étiquettes des apps : une version distribuée est déclarée (#2919) ─────


def _lues(**par_app):
    return {app.replace("_", "-"): etiquettes for app, etiquettes in par_app.items()}


def test_les_etiquettes_reelles_concordent_avec_les_declarations():
    lues = {app: [v.etiquette for v in circ.EN_CIRCULATION if v.app == app] for app in circ.APPS}
    assert circ.etiquettes_non_declarees(lues) == []


def test_une_etiquette_non_declaree_est_refusee():
    lues = _lues(
        coprofirst_ios=["v1.0.0", "v1.1.0", "v1.2.0", "v1.3.0", "v1.4.0", "v1.5.0", "v1.6.0"],
        coprofirst_android=[
            "v0.8.173",
            "v0.8.336",
            "v0.8.339",
            "v0.8.352",
            "v0.8.365",
            "v0.8.378",
            "v0.8.400",
        ],
    )
    assert circ.etiquettes_non_declarees(lues) == [
        "coprofirst-ios v1.6.0 : étiquette d'une version distribuée, sans entrée dans "
        "EN_CIRCULATION (app/contrat/versions_publiees.py) ni SORTIES"
    ]


def test_une_declaration_sans_etiquette_et_un_doublon_sont_refuses():
    v = circ.EN_CIRCULATION[0]
    lues = _lues(coprofirst_ios=["v1.1.0"], coprofirst_android=["v0.8.173", "archive/x"])
    messages = circ.etiquettes_non_declarees(lues, circ.EN_CIRCULATION + (v,))
    assert f"{v.app} {v.etiquette} : déclarée deux fois" in messages
    assert f"{v.app} {v.etiquette} : déclarée, mais aucune étiquette ne la porte" in messages


def test_une_version_sortie_n_est_plus_reclamee():
    v = circ.EN_CIRCULATION[0]
    sortie = circ.VersionSortie(v.app, v.etiquette, "23/11/2026", "essai", "piste de test fermée")
    reste = tuple(x for x in circ.EN_CIRCULATION if x is not v)
    lues = {app: [x.etiquette for x in circ.EN_CIRCULATION if x.app == app] for app in circ.APPS}
    assert circ.etiquettes_non_declarees(lues, reste, (sortie,)) == []
    assert circ.etiquettes_non_declarees(lues, reste, ()) != []


# ── Le contrôle lui-même, sur une faute injectée ───────────────────────────────


@pytest.fixture
def version_essai(tmp_path, monkeypatch):
    """Une version publiée dont on écrit le contrat figé — et, si elle greffe, ses greffes."""
    monkeypatch.setattr(publiees, "DOSSIER", tmp_path)

    def figer(operations, greffe_figee=None):
        greffes = (gr.Greffe("v9.9.9", ("/greffee",)),) if greffe_figee else ()
        v = circ.VersionPubliee(
            "app-essai", "9.9", "v0.0.0", "essai", "v9.9.0", "essai", greffes=greffes
        )
        v.fichier.write_text(
            json.dumps({"version": "1.0.0", "empreinte": "", "operations": operations})
        )
        if greffe_figee:
            v.fichier_greffes.write_text(
                json.dumps({"greffes": [{"au_dessus": "v9.9.9", "jetons": [], **greffe_figee}]})
            )
        return v

    return figer


def _op(reponse=None, entree=()):
    return {"deprecie": False, "entree": list(entree), "reponse": reponse or {"$": "objet"}}


def test_une_route_retiree_qu_emploie_une_version_publiee_est_refusee(version_essai):
    fige = {"GET /a": _op(), "GET /b": _op()}
    v = version_essai(fige)
    assert circ.ruptures({"GET /a": _op()}, (v,), {}) == [
        "app-essai 9.9 : GET /b — la version publiée s'en sert peut-être"
    ]


def test_un_champ_retire_et_une_entree_requise_neuve_sont_refuses(version_essai):
    fige = {"GET /a": _op({"$": "objet", "$.nom": "string"})}
    v = version_essai(fige)
    courant = {"GET /a": _op({"$": "objet"}, entree=["corps.neuf"])}
    messages = circ.ruptures(courant, (v,), {})
    assert any("GET /a → $.nom" in m for m in messages)
    assert any("GET /a ← corps.neuf" in m for m in messages)


def test_un_ajout_ne_casse_rien(version_essai):
    v = version_essai({"GET /a": _op()})
    assert circ.ruptures({"GET /a": _op(), "GET /neuve": _op()}, (v,), {}) == []


def test_une_derogation_declaree_passe_puis_echoit_et_ne_sert_plus(version_essai):
    v = version_essai({"GET /a": _op(), "GET /b": _op()})
    derog = {("app-essai 9.9", "GET /b"): ("15/11/2026", "non employée", "2026-12-31")}
    courant = {"GET /a": _op()}
    assert circ.ruptures(courant, (v,), derog, date(2026, 11, 15)) == []
    assert any("échue" in m for m in circ.ruptures(courant, (v,), derog, date(2027, 1, 1)))
    inutile = circ.ruptures({"GET /a": _op(), "GET /b": _op()}, (v,), derog, date(2026, 11, 15))
    assert any("ne sert plus" in m for m in inutile)


# ── Les greffes au-dessus du plancher (#3722) ──────────────────────────────────
#  Boucle, jamais `parametrize` : quand la dernière version greffée sortira, un
#  paramétrage vide SAUTERAIT le test — et un test sauté fait échouer la CI (#2952).


def test_une_route_greffee_retiree_est_refusee_sur_le_vrai_contrat(courant):
    v = next(v for v in circ.EN_CIRCULATION if v.nom == "coprofirst-android 0.8.336")
    route = "GET /acces/admin/constats-telecommandes"
    ampute = {k: op for k, op in courant.items() if k != route}
    assert f"{v.nom} : {route} — la version publiée s'en sert peut-être" in circ.ruptures(
        ampute, (v,)
    )


def test_un_champ_greffe_retire_est_refuse_sur_le_vrai_contrat(courant):
    v = next(v for v in circ.EN_CIRCULATION if v.nom == "coprofirst-android 0.8.336")
    op = "GET /acces/admin/telecommandes"
    ampute = dict(courant)
    ampute[op] = {
        **courant[op],
        "reponse": {c: t for c, t in courant[op]["reponse"].items() if c != "$[].exception_cs"},
    }
    assert any(f"{op} → $[].exception_cs" in m for m in circ.ruptures(ampute, (v,)))


def test_une_route_greffee_retiree_est_refusee(version_essai):
    v = version_essai({"GET /a": _op()}, {"operations": {"GET /greffee": _op()}, "reponses": {}})
    assert circ.ruptures({"GET /a": _op()}, (v,), {}) == [
        "app-essai 9.9 : GET /greffee — la version publiée s'en sert peut-être"
    ]
    assert circ.ruptures({"GET /a": _op(), "GET /greffee": _op()}, (v,), {}) == []


def test_un_champ_greffe_retire_ou_retype_est_refuse(version_essai):
    greffe = {"operations": {}, "reponses": {"GET /a": {"$.neuf": "string?"}}}
    v = version_essai({"GET /a": _op(entree=["query:x"])}, greffe)
    servi = {"GET /a": _op({"$": "objet", "$.neuf": "string?"}, entree=["query:x"])}
    assert circ.ruptures(servi, (v,), {}) == []
    sans = {"GET /a": _op(entree=["query:x"])}
    assert circ.ruptures(sans, (v,), {}) == [
        "app-essai 9.9 : GET /a → $.neuf — la version publiée s'en sert peut-être"
    ]
    retype = {"GET /a": _op({"$": "objet", "$.neuf": "integer?"}, entree=["query:x"])}
    assert any("GET /a → $.neuf" in m for m in circ.ruptures(retype, (v,), {}))


#: Les fautes injectées sur les greffes de l'iOS (#3748) : (version, opération, chemin de
#: réponse retiré, ou `jeton_appareil`, ou None pour la route entière).
FAUTES_IOS = (
    ("coprofirst-ios 1.0", "GET /prestataires/contrats", "$[].remplace_par"),
    ("coprofirst-ios 1.0", "PATCH /tickets/{ticket_id}/evolutions/{evol_id}", "$.affaire_suivie"),
    ("coprofirst-ios 1.0", "GET /tickets", "$[].prestataires[].nom"),
    ("coprofirst-ios 1.3", "GET /tickets/{ticket_id}", "$.agenda_propose"),
    ("coprofirst-ios 1.3", "POST /ecrans/appairage/jeton", "$.portee"),
    ("coprofirst-ios 1.3", "GET /flux", "$.items[].registre"),
    ("coprofirst-ios 1.3", "GET /televisions", None),
    ("coprofirst-ios 1.3", "GET /tickets/{ticket_id}/agenda", None),
    ("coprofirst-ios 1.3", "GET /flux", "jeton_appareil"),
    ("coprofirst-ios 1.3", "POST /telemetry/collect", "jeton_appareil"),
)


def test_une_greffe_de_l_ios_retiree_est_refusee_sur_le_vrai_contrat(courant):
    """Boucle sur la table, jamais `parametrize` : la version sortie, la faute s'en retire."""
    for nom, op, cible in FAUTES_IOS:
        v = next(v for v in circ.EN_CIRCULATION if v.nom == nom)
        if cible is None:
            ampute = {k: o for k, o in courant.items() if k != op}
        elif cible == "jeton_appareil":
            ampute = {**courant, op: {k: x for k, x in courant[op].items() if k != cible}}
        else:
            reponse = {c: t for c, t in courant[op]["reponse"].items() if c != cible}
            ampute = {**courant, op: {**courant[op], "reponse": reponse}}
        attendu = op if cible is None else f"{op} → {cible}"
        assert any(attendu in m for m in circ.ruptures(ampute, (v,))), (nom, attendu)
