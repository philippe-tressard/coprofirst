"""Ce qu'on transmet, et l'issue d'une affaire, se disent dans la langue du courriel (#3322, (c)).

`lien_partage` dit « X vous transmet une petite annonce » et `synthese_a_valider`
« L'affaire ci-dessous est résolue ». Ces deux valeurs sont des textes du code : le
courriel anglais les montrait en français. Balayage, sans base :

1. chacune est au catalogue (`messages_api.json`, section `textes`) — sinon `texte` rend le
   français sans un mot ;
2. le contexte de l'envoi la place par `selon_langue(texte, …)`, calculée au rendu.
"""

from __future__ import annotations

import ast

from app.utils import messages_api
from tests.aides_sources import modules_app

#: La clé du contexte, et le module qui l'écrit.
PLACEES = {"quoi": "routers/partage.py", "issue": "utils/synthese_affaire/production.py"}


def test_chaque_objet_transmissible_et_chaque_issue_sont_au_catalogue():
    from app.utils.liens import OBJETS_TRANSMISSIBLES
    from app.utils.synthese_affaire.production import ISSUES_SYNTHESE

    textes = messages_api.catalogue().textes
    attendus = set(OBJETS_TRANSMISSIBLES.values()) | set(ISSUES_SYNTHESE.values())
    absents = sorted(attendus - set(textes))
    assert not absents, f"au catalogue `textes` de messages_api.json : {absents}"


def _valeurs_de(arbre: ast.AST, cle: str) -> list[ast.expr]:
    return [
        valeur
        for noeud in ast.walk(arbre)
        if isinstance(noeud, ast.Dict)
        for k, valeur in zip(noeud.keys, noeud.values)
        if isinstance(k, ast.Constant) and k.value == cle
    ]


def test_le_contexte_les_place_par_selon_langue():
    modules = {m.rel: m for m in modules_app()}
    for cle, rel in PLACEES.items():
        valeurs = _valeurs_de(modules[rel].arbre, cle)
        assert valeurs, f"cas zéro : « {cle} » introuvable dans {rel}"
        for valeur in valeurs:
            appel = getattr(getattr(valeur, "func", None), "id", None)
            assert appel == "selon_langue", f"{rel} : « {cle} » hors de selon_langue"


def test_le_courriel_anglais_les_dit_en_anglais():
    from app.models.exploitation import ModeleEmail
    from app.seed.emails import EMAIL_TEMPLATES
    from app.utils.email import composer_email
    from app.utils.email.langue_envoi import selon_langue
    from app.utils.messages_api import texte

    def rendre(code: str, ctx: dict, langue: str) -> str:
        _c, libelle, sujet, corps, _d = next(t for t in EMAIL_TEMPLATES if t[0] == code)
        contexte = {
            "annee": 2026,
            "app": {"url": "https://exemple.test"},
            "residence": {"nom": "Les Tilleuls"},
            "auteur_action": {"affiche": "Reine Ito"},
            "reference_copro": "",
            "prefixe_copro": "",
            "ticket": {"id": 1, "numero": "TK-1", "titre": "Fuite"},
            "synthese": {"vide": False, "evolution_id": 1},
            **ctx,
        }
        modele = ModeleEmail(code=code, libelle=libelle, sujet=sujet, corps_html=corps)
        return composer_email(
            modele,
            contexte,
            site_nom="Les Tilleuls",
            site_url="https://exemple.test",
            email_footer="",
            langue=langue,
        )[1]

    partage = {"objet": {"quoi": selon_langue(texte, "une petite annonce"), "lien": "/x"}}
    assert "une petite annonce" in rendre("lien_partage", partage, "fr")
    anglais = rendre("lien_partage", partage, "en")
    assert "a listing" in anglais and "une petite annonce" not in anglais

    issue = {"issue": selon_langue(texte, "résolue")}
    assert "résolue" in rendre("synthese_a_valider", issue, "fr")
    anglais = rendre("synthese_a_valider", issue, "en")
    assert "is resolved" in anglais and "résolue" not in anglais
