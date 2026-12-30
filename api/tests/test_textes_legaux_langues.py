"""Les textes légaux en deux langues : l'anglais n'est servi que relu (#3303).

Décision de Philippe du 09/12/2026 (#3291) : la version française fait foi, et l'interface
anglaise le dit ; les traductions sont relues avant publication — jamais dites relues par un
juriste (26/12/2026) —, et sans relecture un texte reste servi en français. Ce qu'une
copropriété réécrit reste dans sa langue.

## Ce qu'il tient

1. **Le français ne bouge pas** : `GET /config/legal` rend le même contenu, quelle que
   soit la langue du navigateur ou du compte ; la page d'un texte, pour une interface
   française, rend ce même texte sans aucun avis.
2. **Ce qui est inscrit vaut encore** : chaque traduction acceptée porte l'empreinte des deux
   textes d'aujourd'hui. Porte fermée, une interface anglaise reçoit le français, avec l'avis
   qui le dit.
3. **La porte s'ouvre par empreinte** : inscrite relue, la traduction est servie ; la
   traduction retouchée, ou le français qu'elle traduit, et la porte se referme seule.
4. **Un texte réécrit par la copropriété** reste dans sa langue : jamais l'anglais du gabarit.
5. **La relecture de l'administrateur se tient par langue**, et l'ancien format stocké en
   production se relit tel quel.
6. **Le brouillon anglais suit le français** : mêmes champs, mêmes balises, mêmes nombres,
   aucune traduction que le glossaire a retirée (« co-ownership regulations »,
   « council » seul, #3566), et chaque terme de copropriété dit par le glossaire (#3579).
7. **Le HTML des deux langues est bien formé** : chaque balise ouverte se ferme, à sa place
   (#4371). La règle est celle du pré-check (point 0h), qui la joue sur le texte servi.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import Counter
from datetime import date

import pytest
from sqlmodel import Session

from app.models.core import ConfigSite, RoleUtilisateur
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_en import DEFAULT_LEGAL_EN
from app.utils.textes_legaux import relecture, traductions
from app.utils.textes_legaux.champs import inconnus, rendre
from app.utils.textes_legaux.empreinte import empreinte
from app.utils.textes_legaux.identite import identite_legale
from tests import aides_glossaire
from tests.aides_base import compte
from tests.aides_http import base_http, client_http

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "poste"))
from verifier_migrations_texte import fautes_html  # noqa: E402

CLES = tuple(relecture.TEXTES)
ANGLAIS = {"Accept-Language": "en-GB,en;q=0.9"}


def _ouvrir(monkeypatch, *cles: str) -> None:
    """Inscrit relues, pour la durée du test, les traductions telles qu'elles sont."""
    monkeypatch.setattr(
        traductions,
        "TRADUCTIONS_RELUES",
        {
            (cle, "en"): traductions.TraductionRelue(
                source=empreinte(DEFAULT_LEGAL[cle]),
                traduction=empreinte(DEFAULT_LEGAL_EN[cle]),
                le="2026-12-10",
            )
            for cle in cles
        },
    )


def _fermer(monkeypatch) -> None:
    """N'inscrit aucune traduction, pour la durée du test."""
    monkeypatch.setattr(traductions, "TRADUCTIONS_RELUES", {})


# ── 1. Le français ne bouge pas ──────────────────────────────────────────────


@pytest.mark.parametrize("entetes", [{}, {"Accept-Language": "fr-FR"}, ANGLAIS])
def test_config_legal_reste_en_francais_quelle_que_soit_la_langue(entetes, monkeypatch):
    _ouvrir(monkeypatch, *CLES)
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.résident, langue="en")
        anonyme, _ = client_http(moteur, None)
        with Session(moteur) as s:
            francais = {cle: rendre(DEFAULT_LEGAL[cle], identite_legale(s)) for cle in CLES}
        for client in (http, anonyme):
            #  Porte OUVERTE, interface anglaise : la route des apps rend le français, à l'octet.
            assert client.get("/config/legal", headers=entetes).json() == francais


@pytest.mark.parametrize("cle", CLES)
def test_la_page_d_une_interface_francaise_est_celle_d_aujourd_hui(cle):
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        servi = http.get(f"/config/legal/{cle}").json()
        assert servi["html"] == http.get("/config/legal").json()[cle]
        assert servi["langue"] == servi["langue_interface"] == servi["fait_foi"] == "fr"
        assert servi["avis"] is None and servi["lien_version_qui_fait_foi"] is None


def test_une_cle_inconnue_rend_404():
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        assert http.get("/config/legal/conditions_generales").status_code == 404


def test_la_page_ne_se_garde_dans_aucun_cache_partage():
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        r = http.get("/config/legal/mentions_legales", headers=ANGLAIS)
        assert "accept-language" in r.headers["vary"].lower()
        assert "no-store" in r.headers["cache-control"]
        assert r.headers["content-language"] == r.json()["langue"] == "en"


# ── 2. Ce qui est inscrit vaut encore ; porte fermée, le français ─────────────


def test_chaque_traduction_acceptee_est_celle_d_aujourd_hui():
    """Un français ou un anglais retouché referme la porte sans un mot : la ligne caduque se
    voit ici. Faire accepter la traduction par Philippe et l'inscrire à nouveau, ou la retirer."""
    aujourd_hui = {
        cle: (empreinte(DEFAULT_LEGAL[cle]), empreinte(DEFAULT_LEGAL_EN[cle])) for cle in CLES
    }
    assert traductions.TRADUCTIONS_RELUES, "aucune traduction inscrite : INCONNU"
    for (cle, langue), relue in traductions.TRADUCTIONS_RELUES.items():
        assert langue == "en" and date.fromisoformat(relue.le)
        assert (relue.source, relue.traduction) == aujourd_hui[cle], f"{cle} : ligne caduque"


@pytest.mark.parametrize("cle", sorted({cle for cle, _ in traductions.TRADUCTIONS_RELUES}))
def test_une_interface_anglaise_recoit_la_traduction_acceptee(cle):
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        servi = http.get(f"/config/legal/{cle}", headers=ANGLAIS).json()
        assert servi["langue"] == "en" and "courtesy translation" in servi["avis"]


@pytest.mark.parametrize("cle", CLES)
def test_porte_fermee_une_interface_anglaise_recoit_le_francais_et_l_avis(cle, monkeypatch):
    _fermer(monkeypatch)
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        servi = http.get(f"/config/legal/{cle}", headers=ANGLAIS).json()
        assert servi["html"] == http.get("/config/legal").json()[cle]
        assert servi["langue"] == "fr" and servi["langue_interface"] == "en"
        assert "French" in servi["avis"] and "authoritative" in servi["avis"]
        assert servi["lien_version_qui_fait_foi"] is None


def test_la_langue_de_l_interface_passee_par_le_client_prime_sur_le_navigateur():
    """Le client connaît la langue de son interface (`GET /langue`) et la passe."""
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        servi = http.get(
            "/config/legal/mentions_legales?langue=en", headers={"Accept-Language": "fr"}
        ).json()
        assert servi["langue_interface"] == "en" and servi["avis"]


# ── 3. La porte s'ouvre par empreinte, et se referme seule ───────────────────


@pytest.mark.parametrize("cle", CLES)
def test_porte_ouverte_la_traduction_est_servie_et_le_francais_reste_a_portee(cle, monkeypatch):
    _ouvrir(monkeypatch, cle)
    with base_http() as moteur:
        http, _ = client_http(moteur, None)
        servi = http.get(f"/config/legal/{cle}", headers=ANGLAIS)
        corps = servi.json()
        assert corps["langue"] == "en" and servi.headers["content-language"] == "en"
        assert "[[" not in corps["html"] and corps["html"] != DEFAULT_LEGAL_EN[cle]
        assert "authoritative" in corps["avis"] and corps["lien_version_qui_fait_foi"]
        #  Le français qui fait foi se demande explicitement, et se rend tel quel.
        francais = http.get(f"/config/legal/{cle}?langue=fr", headers=ANGLAIS).json()
        assert francais["html"] == http.get("/config/legal").json()[cle]
        assert francais["avis"] is None
        #  Une langue non admise est ignorée : la page reste lisible, dans celle du navigateur.
        mal_forme = http.get(f"/config/legal/{cle}?langue=de", headers=ANGLAIS)
        assert mal_forme.status_code == 200 and mal_forme.json()["langue"] == "en"


def test_une_traduction_retouchee_apres_relecture_n_est_plus_servie(monkeypatch):
    _ouvrir(monkeypatch, "mentions_legales")
    retouche = {**DEFAULT_LEGAL_EN, "mentions_legales": DEFAULT_LEGAL_EN["mentions_legales"] + "."}
    monkeypatch.setitem(traductions.GABARITS, "en", retouche)
    assert (
        traductions.traduction_publiee("mentions_legales", "en", DEFAULT_LEGAL["mentions_legales"])
        is None
    )


def test_un_francais_modifie_apres_relecture_referme_la_traduction(monkeypatch):
    _ouvrir(monkeypatch, "mentions_legales")
    retouche = {**DEFAULT_LEGAL, "mentions_legales": DEFAULT_LEGAL["mentions_legales"] + "."}
    monkeypatch.setitem(traductions.GABARITS, "fr", retouche)
    assert (
        traductions.traduction_publiee("mentions_legales", "en", retouche["mentions_legales"])
        is None
    )


def test_le_francais_n_a_pas_de_traduction_a_publier():
    assert (
        traductions.traduction_publiee("mentions_legales", "fr", DEFAULT_LEGAL["mentions_legales"])
        is None
    )


# ── 4. Un texte réécrit reste dans sa langue ─────────────────────────────────


def test_un_texte_reecrit_par_la_copropriete_n_est_jamais_remplace_par_le_gabarit(monkeypatch):
    _ouvrir(monkeypatch, *CLES)
    with base_http() as moteur:
        with Session(moteur) as s:
            s.add(ConfigSite(cle="mentions_legales", valeur="<p>Nos mentions, réécrites.</p>"))
            #  La politique, enregistrée telle que le gabarit la donne : non réécrite.
            s.add(
                ConfigSite(
                    cle="politique_confidentialite",
                    valeur=DEFAULT_LEGAL["politique_confidentialite"],
                )
            )
            s.commit()
        http, _ = client_http(moteur, None)
        mentions = http.get("/config/legal/mentions_legales", headers=ANGLAIS).json()
        assert mentions["langue"] == "fr" and "réécrites" in mentions["html"]
        politique = http.get("/config/legal/politique_confidentialite", headers=ANGLAIS).json()
        assert politique["langue"] == "en"


# ── 5. La relecture de l'administrateur, par langue ──────────────────────────


def test_l_ancien_format_stocke_se_relit_tel_quel(session: Session, monkeypatch):
    """Le JSON de la production — `{cle: {empreinte, le, par}}` — reste « relu »."""
    _fermer(monkeypatch)
    sources = relecture.textes_sources(session)
    stocke = {
        cle: {"empreinte": empreinte(texte), "le": "2026-11-01T10:00:00", "par": 1}
        for cle, texte in sources.items()
    }
    session.add(ConfigSite(cle=relecture.CLE_RELECTURE, valeur=json.dumps(stocke)))
    session.commit()
    etats = relecture.etat(session)
    assert [(e.cle, e.langue, e.relu) for e in etats] == [(c, "fr", True) for c in CLES]


def test_porte_fermee_le_constat_ne_porte_que_le_francais(session: Session, monkeypatch):
    _fermer(monkeypatch)
    assert {e.langue for e in relecture.etat(session)} == {"fr"}


def test_porte_ouverte_la_traduction_se_relit_a_part(session: Session, monkeypatch):
    _ouvrir(monkeypatch, "mentions_legales")
    etats = {(e.cle, e.langue): e for e in relecture.etat(session)}
    assert set(etats) == {(c, "fr") for c in CLES} | {("mentions_legales", "en")}
    anglais = etats[("mentions_legales", "en")]
    assert anglais.titre == "Mentions légales — version anglaise" and not anglais.relu
    #  Les champs vides se signalent en anglais comme en français.
    assert anglais.manques == etats[("mentions_legales", "fr")].manques


def test_declarer_relus_inscrit_l_empreinte_de_chaque_langue(session: Session, monkeypatch):
    _ouvrir(monkeypatch, "mentions_legales")
    admin = compte(session, prefixe="admin-langues", role=RoleUtilisateur.admin, roles_json="admin")
    monkeypatch.setattr(relecture, "_manques", lambda texte, identite: [])
    etats = relecture.declarer_relus(session, admin)
    assert all(e.relu for e in etats) and len(etats) == len(CLES) + 1
    stocke = json.loads(session.get(ConfigSite, relecture.CLE_RELECTURE).valeur)
    assert set(stocke) == set(CLES) | {"mentions_legales:en"}


# ── 6. Le brouillon anglais suit le français ─────────────────────────────────


def _balises(html: str) -> Counter:
    return Counter(re.findall(r"<(/?[a-z0-9]+)", html))


def _nombres(html: str) -> Counter:
    return Counter(re.findall(r"\d+", re.sub(r"<[^>]+>", " ", html)))


@pytest.mark.parametrize("cle", CLES)
def test_le_brouillon_anglais_porte_les_memes_champs_balises_et_nombres(cle):
    francais, anglais = DEFAULT_LEGAL[cle], DEFAULT_LEGAL_EN[cle]
    assert set(re.findall(r"\[\[(\w+)\]\]", anglais)) == set(re.findall(r"\[\[(\w+)\]\]", francais))
    assert not inconnus(anglais)
    #  Une accolade servie : une insertion dont la chaîne a perdu son `f` (#3303).
    assert not re.findall(r"[{}]", francais + anglais)
    assert _balises(anglais) == _balises(francais), "une section, une puce ou un lien diverge"
    assert _nombres(anglais) == _nombres(francais), "une durée, un article ou un délai diverge"
    assert set(DEFAULT_LEGAL_EN) == set(DEFAULT_LEGAL)


#: Un bloc anglais nettement plus court ou plus long que son français : une phrase manque, ou
#: reste d'une rédaction passée (les baux et leur historique, #3303 : 0,29 et 0,72, avec les
#: mêmes balises et les mêmes nombres). En mots, sur les blocs d'une phrase au moins. Un
#: membre de phrase oublié dans un long bloc lui échappe : la relecture le porte.
RAPPORT_DE_LONGUEUR = (0.78, 1.4)
MOTS_D_UNE_PHRASE = 12


def _mots_par_bloc(html: str) -> list[int]:
    blocs = re.split(r"</?(?:h[1-6]|p|li|ul)\b[^>]*>", html)
    return [len(re.findall(r"\w+", _lisible(b))) for b in blocs if b.strip()]


@pytest.mark.parametrize("gabarit", [DEFAULT_LEGAL, DEFAULT_LEGAL_EN], ids=["fr", "en"])
@pytest.mark.parametrize("cle", CLES)
def test_le_html_du_gabarit_est_bien_forme(cle, gabarit):
    texte = gabarit[cle]
    assert not fautes_html(texte)
    #  Le témoin : deux puces dont une seule paire est habillée, comptes de `<p>` égaux.
    assert fautes_html(texte + "<ul><li><p>Un.</li><li>Deux.</p></li></ul>")


@pytest.mark.parametrize("cle", CLES)
def test_chaque_bloc_anglais_dit_tout_ce_que_dit_son_francais(cle):
    francais, anglais = _mots_par_bloc(DEFAULT_LEGAL[cle]), _mots_par_bloc(DEFAULT_LEGAL_EN[cle])
    assert len(anglais) == len(francais)
    mini, maxi = RAPPORT_DE_LONGUEUR
    ecarts = [
        f"bloc {i} : {fr} mots en français, {en} en anglais"
        for i, (fr, en) in enumerate(zip(francais, anglais, strict=True))
        if fr >= MOTS_D_UNE_PHRASE and not mini <= en / fr <= maxi
    ]
    assert not ecarts, f"{cle} : " + " ; ".join(ecarts)


@pytest.mark.parametrize("cle", CLES)
def test_le_brouillon_anglais_n_emploie_aucune_forme_retiree_du_glossaire(cle):
    """On relit le terme que l'interface emploie, jamais un synonyme (#3566)."""
    assert not aides_glossaire.formes_retirees(DEFAULT_LEGAL_EN[cle]), cle


#: Les mots du glossaire qui, dans un texte légal, ne désignent pas leur notion — tranché
#: ici, avec sa raison (#3579). Une entrée qui ne sert plus fait échouer le test.
HORS_NOTION: dict[tuple[str, str], str] = {
    ("mentions_legales", "titre"): "« à titre commercial » : une locution, aucun titre",
    ("politique_confidentialite", "objet"): (
        "l'objet d'un courriel, « fait l'objet de », « Objets d'accès » : jamais l'objet "
        "remis au locataire (le glossaire le prévoit)"
    ),
    ("politique_confidentialite", "pouvoir"): "« pour pouvoir annuler » : le verbe",
}


def _lisible(html: str) -> str:
    return re.sub(r"<[^>]+>|\[\[\w+\]\]", " ", html).replace("’", "'")


@pytest.mark.parametrize("cle", CLES)
def test_le_brouillon_anglais_traduit_chaque_terme_par_le_glossaire(cle):
    """On relit les mots de l'interface : chaque terme de copropriété du français a
    sa traduction du glossaire dans le brouillon anglais (#3579)."""
    francais = _lisible(DEFAULT_LEGAL[cle])
    for cle_hors, fr in HORS_NOTION:
        if cle_hors == cle:
            assert aides_glossaire.occurrences(fr).search(francais), f"{fr} : exception inutile"
            francais = aides_glossaire.occurrences(fr).sub(" ", francais)
    fautes = aides_glossaire.fautes_de_terme(francais, _lisible(DEFAULT_LEGAL_EN[cle]))
    assert not fautes, f"{cle} : " + " ; ".join(fautes)
