"""Les courriels dans la langue de leurs destinataires (#3298).

Décisions de Philippe du 09/12/2026 (#3291) : un envoi part dans la langue du destinataire ;
les textes du produit se traduisent, ce qu'une copropriété réécrit reste dans sa langue.
L'anglais des modèles vit dans le code (`seed/emails/en`), le français en base ; la version
servie se choisit par `utils/email/langue_envoi`.

Ce que ce fichier tient :

1. chaque modèle français a son anglais, avec les MÊMES variables Jinja, les mêmes blocs
   Jinja et les mêmes balises HTML, dans le même ordre — seul le texte lisible change ;
2. les termes de copropriété suivent le glossaire (`contrat/glossaire`), et aucune
   traduction qu'il a retirée ne reste (`tests/aides_glossaire`, #3344) ;
3. la langue : celle des destinataires, le français à qui n'a rien choisi, à un destinataire
   sans compte, et à un message lu ensemble par des langues mêlées ;
4. la version servie : l'anglais du produit, sauf un modèle RÉÉCRIT par la copropriété ;
5. aucune régression : en français, le courriel composé est celui d'aujourd'hui.
"""

from __future__ import annotations

import re
from datetime import date

import pytest
from jinja2 import ChainableUndefined
from jinja2.sandbox import SandboxedEnvironment

from app.models.core import ModeleEmail, Utilisateur
from app.seed.emails import EMAIL_TEMPLATES
from app.seed.emails.en import MODELES_EN
from app.utils.dates_fr import date_longue
from app.utils.email.langue_envoi import (
    langue_commune,
    langue_des_destinataires,
    resoudre,
    selon_langue,
    version_servie,
)
from app.utils.email.rendu import composer_email
from app.utils.email.variables import variables_de
from tests import aides_glossaire

FRANCAIS = {code: (sujet, corps) for code, _libelle, sujet, corps, _d in EMAIL_TEMPLATES}

# ── 1. La forme ─────────────────────────────────────────────────────────────────

_JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.DOTALL)
_BALISE = re.compile(r"<[^>]+>")


def _squelette(texte: str) -> list[str]:
    """Les blocs Jinja et les balises HTML, dans l'ordre : tout sauf le texte lisible."""
    return [m.group(0) for m in re.finditer(r"\{\{.*?\}\}|\{%.*?%\}|<[^>]+>", texte, re.DOTALL)]


def test_chaque_modele_a_son_anglais():
    assert len(FRANCAIS) >= 38, "la portée ne voit plus les modèles"
    assert set(MODELES_EN) == set(FRANCAIS), set(MODELES_EN) ^ set(FRANCAIS)


@pytest.mark.parametrize("code", sorted(FRANCAIS))
def test_l_anglais_a_les_variables_et_la_forme_du_francais(code):
    sujet, corps = FRANCAIS[code]
    sujet_en, corps_en = MODELES_EN[code]
    assert variables_de(sujet_en, corps_en) == variables_de(sujet, corps)
    assert _squelette(sujet_en) == _squelette(sujet)
    assert _squelette(corps_en) == _squelette(corps)


@pytest.mark.parametrize("code", sorted(MODELES_EN))
def test_l_anglais_se_rend(code):
    env = SandboxedEnvironment(undefined=ChainableUndefined, autoescape=True)
    for champ in MODELES_EN[code]:
        env.from_string(champ).render()


# ── 2. Le glossaire ─────────────────────────────────────────────────────────────


def _lisible(texte: str) -> str:
    """Le texte que le destinataire lit : sans Jinja ni balises, apostrophes droites."""
    return _BALISE.sub(" ", _JINJA.sub(" ", texte)).replace("’", "'")


#: Les mots du glossaire qui, dans un modèle, ne désignent pas leur notion — tranché ici.
HORS_NOTION: dict[tuple[str, str], str] = {}


@pytest.mark.parametrize("code", sorted(FRANCAIS))
def test_chaque_terme_de_copropriete_suit_le_glossaire(code):
    francais = " ".join(_lisible(c) for c in FRANCAIS[code])
    for code_hors, fr in HORS_NOTION:
        if code_hors == code:
            francais = aides_glossaire.occurrences(fr).sub(" ", francais)
    anglais = " ".join(_lisible(c) for c in MODELES_EN[code])
    fautifs = aides_glossaire.fautes_de_terme(francais, anglais)
    assert not fautifs, f"{code} : " + " ; ".join(fautifs)


@pytest.mark.parametrize("code", sorted(MODELES_EN))
def test_aucune_traduction_retiree(code):
    """Glossaire v2 (#3344) : « council » seul, « fob », « lobby »… ne s'écrivent plus."""
    anglais = " ".join(_lisible(c) for c in MODELES_EN[code])
    assert not aides_glossaire.formes_retirees(anglais), code


# ── 3. La langue des destinataires ──────────────────────────────────────────────


def test_un_message_lu_ensemble():
    assert langue_commune(["en", "en"]) == "en"
    assert langue_commune(["en", "fr"]) == "fr"
    assert langue_commune([]) == "fr"


def test_la_langue_des_destinataires(session):
    anglais = Utilisateur(nom="Ito", prenom="Reine", email="Reine@Exemple.test", langue="en")
    muet = Utilisateur(nom="Morel", prenom="Ines", email="ines.morel@exemple.test", langue=None)
    session.add_all([anglais, muet])
    session.commit()
    assert langue_des_destinataires(session, [(anglais.id, anglais.email)]) == "en"
    #  Par son adresse, sans identifiant, casse et espaces ignorés.
    assert langue_des_destinataires(session, [(None, " reine@exemple.test ")]) == "en"
    #  Qui n'a rien choisi, et qui n'a pas de compte : le français.
    assert langue_des_destinataires(session, [(muet.id, muet.email)]) == "fr"
    assert langue_des_destinataires(session, [(None, "syndic@exemple.test")]) == "fr"
    assert langue_des_destinataires(session, [(anglais.id, anglais.email), (muet.id, None)]) == "fr"


def test_l_apercu_se_compose_dans_la_langue_de_l_envoi(session):
    """L'aperçu montre ce qui part : en anglais si tous ses destinataires l'ont choisi."""
    from app.utils.apercu_diffusion import apercu_email

    anglais = Utilisateur(nom="Ito", prenom="Reine", email="reine@exemple.test", langue="en")
    muet = Utilisateur(nom="Morel", prenom="Ines", email="ines.morel@exemple.test", langue=None)
    session.add_all([anglais, muet, _modele("compte_active")])
    session.commit()

    def sujet(destinataires, copie=None):
        rendu = apercu_email(
            session,
            code_modele="compte_active",
            contexte={"destinataire": {"prenom": "Reine", "nom": "Ito"}},
            destinataires=destinataires,
            lecteur=anglais,
            copie_auteur=copie,
        )
        return rendu.sujet

    a, m = (anglais.id, anglais.email), (muet.id, muet.email)
    francais = sujet([m])
    assert francais.startswith("Votre compte est activé")
    assert sujet([a]).startswith("Your account is active")
    assert sujet([a, m]) == francais
    assert sujet([a], copie=muet.email) == francais


# ── 4. La version servie ────────────────────────────────────────────────────────


def _modele(code: str, *, modifie_par_id=None, corps=None) -> ModeleEmail:
    sujet, corps_fr = FRANCAIS[code]
    return ModeleEmail(
        code=code,
        libelle=code,
        sujet=sujet,
        corps_html=corps if corps is not None else corps_fr,
        intention="information",
        modifie_par_id=modifie_par_id,
    )


def test_le_francais_sert_la_ligne():
    modele = _modele("compte_active", modifie_par_id=1, corps="<p>Texte de la copropriété</p>")
    assert version_servie(modele, "fr") == (modele.sujet, modele.corps_html, "fr")


def test_l_anglais_du_produit_tant_que_la_copropriete_n_a_rien_reecrit():
    assert version_servie(_modele("compte_active"), "en") == (*MODELES_EN["compte_active"], "en")
    #  Remis par défaut depuis l'écran : modifié par quelqu'un, mais le texte du code.
    remis = _modele("compte_active", modifie_par_id=1)
    assert version_servie(remis, "en")[2] == "en"
    #  Une ligne restée en arrière du code, que personne n'a touchée : l'anglais aussi.
    ancienne = _modele("compte_active", corps="<p>Ancienne version du produit</p>")
    assert version_servie(ancienne, "en")[2] == "en"


def test_un_modele_reecrit_reste_dans_sa_langue():
    reecrit = _modele("compte_active", modifie_par_id=1, corps="<p>Texte de la copropriété</p>")
    assert version_servie(reecrit, "en") == (reecrit.sujet, reecrit.corps_html, "fr")


def test_un_modele_que_le_code_ne_connait_plus_reste_en_francais():
    inconnu = ModeleEmail(code="ancien", libelle="x", sujet="Objet", corps_html="<p>x</p>")
    assert version_servie(inconnu, "en") == ("Objet", "<p>x</p>", "fr")


# ── 5. Le rendu ─────────────────────────────────────────────────────────────────


def _composer(modele: ModeleEmail, langue: str, **ctx) -> tuple[str, str]:
    contexte = {
        "annee": 2026,
        "app": {"url": "https://exemple.test"},
        "residence": {"nom": "Les Tilleuls"},
        "destinataire": {"prenom": "Reine"},
        "reference_copro": "",
        "prefixe_copro": "",
        **ctx,
    }
    return composer_email(
        modele,
        contexte,
        site_nom="Les Tilleuls",
        site_url="https://exemple.test",
        email_footer="",
        langue=langue,
    )


def test_le_francais_est_celui_d_aujourd_hui():
    modele = _modele("compte_active")
    assert _composer(modele, "fr") == composer_email(
        modele,
        {
            "annee": 2026,
            "app": {"url": "https://exemple.test"},
            "residence": {"nom": "Les Tilleuls"},
            "destinataire": {"prenom": "Reine"},
            "reference_copro": "",
            "prefixe_copro": "",
        },
        site_nom="Les Tilleuls",
        site_url="https://exemple.test",
        email_footer="",
    )
    sujet, html = _composer(modele, "fr")
    assert sujet == "Votre compte est activé — Les Tilleuls"
    assert '<html lang="fr">' in html and "Pour information" in html


def test_l_anglais_et_son_habillage():
    sujet, html = _composer(_modele("compte_active"), "en")
    assert sujet.startswith("Your account") and sujet.endswith("— Les Tilleuls")
    assert '<html lang="en">' in html
    assert "For information" in html and "Residence digital space" in html
    assert "Pour information" not in html and "préférences" not in html


def test_un_modele_reecrit_garde_son_habillage_francais():
    reecrit = _modele("compte_active", modifie_par_id=1, corps="<p>Texte de la copropriété</p>")
    _sujet, html = _composer(reecrit, "en")
    assert "Texte de la copropriété" in html and '<html lang="fr">' in html


def test_une_valeur_du_contexte_se_dit_dans_la_langue_servie():
    jour = date(2026, 7, 25)
    contexte = {"a": [{"date": selon_langue(date_longue, jour)}], "n": 3}
    assert resoudre(contexte, "fr") == {"a": [{"date": "25 juillet 2026"}], "n": 3}
    assert resoudre(contexte, "en")["a"][0]["date"] == date_longue(jour, "en")


# ── 6. Une bascule depuis l'écran ne réécrit pas (#3322) ────────────────────────


def test_basculer_actif_ou_l_intention_ne_reecrit_pas_le_modele(session):
    """L'écran renvoie l'objet et le corps inchangés avec la case « Actif » : une ligne restée
    sur un ancien texte du seed ne devient pas « réécrite », et garde l'anglais du produit."""
    from app.routers.admin.communications import update_modele_email

    admin = Utilisateur(nom="Morel", prenom="Ines", email="admin@exemple.test")
    ancienne = _modele("compte_active", corps="<p>Ancienne version du produit</p>")
    session.add_all([admin, ancienne])
    session.commit()
    meme_texte = {"sujet": ancienne.sujet, "corps_html": ancienne.corps_html}
    update_modele_email(ancienne.id, {**meme_texte, "intention": "action_requise"}, session, admin)
    session.refresh(ancienne)
    assert ancienne.intention == "action_requise"
    assert ancienne.modifie_par_id is None
    assert version_servie(ancienne, "en")[2] == "en"

    update_modele_email(ancienne.id, {**meme_texte, "corps_html": "<p>À nous</p>"}, session, admin)
    session.refresh(ancienne)
    assert ancienne.modifie_par_id == admin.id
    assert version_servie(ancienne, "en")[2] == "fr"
