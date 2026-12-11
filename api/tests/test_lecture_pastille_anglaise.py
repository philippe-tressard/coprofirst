"""La pastille « qui la lit » se dit dans la langue du lecteur (#3349).

Relevé au lot du manuel anglais (#3339) : le serveur la composait en français pour tous,
et le site la montrait telle quelle à l'interface anglaise. La règle compose désormais
chaque phrase dans la langue demandée (section `lectures` du catalogue) ; le français
reste celui d'avant, à l'octet — `test_lecture_pastille_servie.py` le tient.

Trois bouts :
1. la règle : sur chaque cas de `tests/donnees/lecture_pastille.json`, l'anglais ne garde
   aucun mot français, et ne change rien à ce qui n'est pas du texte ;
2. le catalogue : chaque libellé du vocabulaire a son anglais ;
3. les routes : chaque route qui SERT une pastille lit la langue de la requête — et une
   affaire servie à un compte en anglais la dit en anglais, aperçu et fil compris.
"""

from __future__ import annotations

import inspect
import re
import typing

import pytest
from pydantic import BaseModel

from app.models.core import RoleUtilisateur
from app.utils import messages_api
from app.utils.lecture_pastille import vocabulaire
from app.utils.lecture_pastille.modele import Lecture
from app.utils.lecture_pastille.objets import lecture_du_ciblage, lecture_du_ticket
from app.utils.lecture_pastille.regle import lecture_de
from tests.aides_http import base_http, client_http
from tests.aides_lecture_pastille import CAS, objet_et_regle_du_cas
from tests.aides_sources import routes_declarees

TEXTES = ("court", "long", "titre", "du_perimetre", "phrase", "exclus", "avertissement")

#: Des mots qu'aucun texte anglais de la pastille n'emploie.
FRANCAIS = re.compile(
    r"\b(Lue?|par|les|Pas|ni|dans|seulement|périmètre|copropriét\w*|Tous|conseil|"
    r"locataires|bailleurs|occupants|Concerné|personne)\b"
)


def _lecture(cas: dict, langue: str, masculin: bool) -> Lecture:
    objet, _ = objet_et_regle_du_cas(cas, batiment=1)
    if "objet" in cas:
        return lecture_du_ciblage(objet, langue=langue, masculin=masculin)
    return lecture_du_ticket(objet, langue=langue)


@pytest.mark.parametrize("masculin", [False, True], ids=["feminin", "masculin"])
@pytest.mark.parametrize("cas", CAS, ids=[c["nom"] for c in CAS])
def test_l_anglais_ne_garde_aucun_mot_francais(cas, masculin):
    fr, en = _lecture(cas, "fr", masculin), _lecture(cas, "en", masculin)
    for champ in TEXTES:
        texte = getattr(en, champ)
        assert bool(texte) is bool(getattr(fr, champ)), f"{champ} : présent dans une seule langue"
        assert not FRANCAIS.search(texte), f"{champ} resté en français : « {texte} »"
    #  Ce qui n'est pas du texte ne dépend pas de la langue (`points_conseil` compare `cle`).
    for champ in set(Lecture.model_fields) - set(TEXTES):
        assert getattr(en, champ) == getattr(fr, champ), champ


def test_la_phrase_anglaise_se_lit():
    lecture = lecture_de(
        actualite=False,
        confidentiel=False,
        public_cible=[],
        perimetre_restreint=True,
        reserve_perimetre=False,
        categorie="panne",
        langue="en",
    )
    assert "by tenants in the scope only." in lecture.phrase, lecture.phrase
    assert lecture.exclus.startswith("Not letting agents"), lecture.exclus


def test_chaque_libelle_du_vocabulaire_a_son_anglais():
    nommes = [v for _, v in vocabulaire.NOMMEES] + [vocabulaire.CS, vocabulaire.CONCERNE]
    libelles = {t for p in vocabulaire.PROFILS for t in (p.court, p.long)}
    libelles |= {t for v in nommes for t in (v.court, v.long)} | {"Lu", "Lue"}
    connus = messages_api.catalogue("lectures").par_phrase
    assert not sorted(libelles - set(connus)), "libellés sans anglais (section `lectures`)"


# ── Les routes ─────────────────────────────────────────────────────────────────


def _porte_une_lecture(annotation, vus: set) -> bool:
    if annotation is Lecture:
        return True
    if inspect.isclass(annotation) and issubclass(annotation, BaseModel):
        if annotation in vus:
            return False
        vus.add(annotation)
        return any(_porte_une_lecture(f.annotation, vus) for f in annotation.model_fields.values())
    return any(_porte_une_lecture(a, vus) for a in typing.get_args(annotation))


def test_chaque_route_qui_sert_une_pastille_lit_la_langue_de_la_requete():
    routes = [r for r in routes_declarees() if _porte_une_lecture(r.response_model, set())]
    assert len(routes) >= 8, f"relevé trop maigre : {[r.path for r in routes]}"
    fautives = sorted(
        f"{sorted(r.methods)[0]} {r.path} ({r.endpoint.__name__})"
        for r in routes
        if "langue_de_la_requete" not in inspect.getsource(r.endpoint)
    )
    assert not fautives, "la pastille servie en français à tous :\n" + "\n".join(fautives)


def test_une_affaire_servie_en_anglais_dit_sa_pastille_en_anglais():
    saisie = {"categorie": "panne", "perimetre_cible": ["bat:1"]}
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue="en")
        cree = http.post(
            "/tickets", json={"titre": "Fuite", "description": "Au plafond.", **saisie}
        )
        assert cree.status_code in (200, 201), cree.text
        attendu = cree.json()["lecture"]
        assert not FRANCAIS.search(attendu["phrase"]), attendu["phrase"]
        assert http.get(f"/tickets/{cree.json()['id']}").json()["lecture"] == attendu
        assert any(t["lecture"] == attendu for t in http.get("/tickets").json())
        apercu = http.post("/lectures/apercu", json=saisie | {"statut": cree.json()["statut"]})
        assert apercu.json()["lecture"] == attendu, "l'aperçu change de langue"
        fil = http.get("/flux").json()
        cartes = fil["items"] if isinstance(fil, dict) else fil
        lues = [
            c["meta"]["affaire"]["lecture"]
            for c in cartes
            if (c.get("meta") or {}).get("ticket_id") == cree.json()["id"]
        ]
        assert lues and all(lu == attendu for lu in lues), "le fil sert la pastille en français"
