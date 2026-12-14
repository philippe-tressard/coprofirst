"""Une valeur française placée dans un gabarit de refus se traduit, ou se déclare (#3523).

Point 3 de #3307 : « Ce transfert ne peut plus être défait : {motif}. » se lisait en
anglais avec son `{motif}` en français. `aides_valeurs_gabarits` relit chaque valeur d'un
gabarit levé ; ce fichier exige qu'un texte du code y soit TRADUIT (déclaré `traduits`,
chacun de ses textes connu de `messages_api.valeur_traduite`) ou GARDÉ avec sa raison, et
qu'une valeur que la lecture ne suit pas soit une donnée nommée — jamais présumée.
"""

from __future__ import annotations

import pytest

from app.utils import messages_api
from tests.aides_messages_api import details_leves
from tests.aides_valeurs_gabarits import (
    ILLISIBLES_EN_PLACE,
    VALEURS_GARDEES,
    VALEURS_TRADUITES,
    Valeur,
    faute,
    textes_traduits,
    valeurs_des_gabarits,
    valeurs_des_regles,
)


@pytest.fixture(scope="module")
def valeurs() -> list[Valeur]:
    return valeurs_des_gabarits() + valeurs_des_regles()


def _message(gabarit: str) -> messages_api.Message:
    message = messages_api.catalogue().par_phrase.get(gabarit)
    assert message is not None, f"gabarit absent du catalogue : {gabarit}"
    return message


def test_la_lecture_voit_chaque_gabarit_leve(valeurs):
    """Le cas zéro : les gabarits relus sont ceux que `test_messages_api` voit levés."""
    leves = {(d.rel, d.texte) for d in details_leves() if d.nature == "gabarit"}
    relus = {(v.rel, v.gabarit) for v in valeurs}
    assert len(relus) > 60, f"{len(relus)} gabarit(s) relu(s)"
    assert leves - relus <= {(rel, g) for rel, g in leves if "{" not in g}, (
        f"levés sans valeur relue : {sorted(leves - relus)}"
    )


def test_la_lecture_suit_une_regle_et_une_liste(valeurs):
    """Le cas zéro du lecteur : un motif rendu par une règle, une liste remplie par `append`."""
    par_cle = {v.cle: v for v in valeurs}
    motif = par_cle[
        "utils/versement_transfert.py:Ce transfert ne peut plus être défait : {motif}.:motif"
    ]
    assert ("phrase", "ce transfert a été validé") in motif.textes
    erreurs = par_cle["utils/mots_de_passe.py:Le mot de passe doit contenir : {errors}.:errors"]
    assert ("phrase", "un chiffre") in erreurs.textes


def test_la_lecture_suit_les_gabarits_rendus_par_une_regle():
    """Le cas zéro des règles (#3532) : « Signataires délégués — {paire}. » n'est pas levé
    là où il s'écrit ; sa valeur est relue jusqu'aux refus de `_paire`."""
    par_cle = {v.cle: v for v in valeurs_des_regles()}
    paire = par_cle["utils/courriel_delegation.py:Signataires délégués — {paire}.:paire"]
    assert ("gabarit", "« {ligne} » : un domaine signe déjà pour lui-même") in paire.textes


def test_chaque_valeur_est_traduite_gardee_ou_donnee(valeurs):
    fautes = [
        f"{v.rel}:{v.ligne} {{{v.nom}}} = {v.expression} : {manque}"
        for v in valeurs
        if (manque := faute(v, _message(v.gabarit).traduits))
    ]
    assert not fautes, (
        "Valeur de gabarit à déclarer — traduite (`VALEURS_TRADUITES`), gardée avec sa raison "
        "(`VALEURS_GARDEES`) ou donnée (`NOMS_DE_DONNEES`), `aides_valeurs_gabarits` :\n  "
        + "\n  ".join(fautes)
    )


@pytest.mark.parametrize("cle", sorted(VALEURS_TRADUITES))
def test_chaque_valeur_traduite_est_declaree_et_connue(cle, valeurs):
    vues = [v for v in valeurs if v.cle == cle and not v.parametre_de_porte]
    assert vues, f"{cle} : la levée n'existe plus, retirer l'entrée"
    assert vues[0].nom in _message(vues[0].gabarit).traduits, f"{cle} : à déclarer `traduits`"
    if not callable(VALEURS_TRADUITES[cle]):
        en_place = {i for v in vues for i in v.illisibles}
        assert en_place == set(ILLISIBLES_EN_PLACE.get(cle, {})), (
            f"{cle} : relue en place, la lecture ne suit pas {sorted(en_place)} — déclarer "
            "chacun dans `ILLISIBLES_EN_PLACE`, ou en retirer ce qui ne sert plus"
        )
    #  Chaque levée du gabarit, pas la première : deux levées peuvent puiser à deux sources.
    lus = [textes_traduits(v) for v in vues]
    illisibles = [i for _, ill in lus for i in ill]
    assert not illisibles, f"{cle} : formes que la lecture ne suit pas : {illisibles}"
    textes = [t for txt, _ in lus for _, t in txt]
    assert textes, f"{cle} : aucun texte relu"
    inconnus = sorted({t for t in textes if messages_api.fragment(t, "en") is None})
    assert not inconnus, f"{cle} : sans anglais (`textes` du catalogue) : {inconnus}"


def test_chaque_illisible_admis_vise_une_valeur_traduite():
    assert set(ILLISIBLES_EN_PLACE) <= set(VALEURS_TRADUITES)


def test_chaque_valeur_gardee_sert_encore(valeurs):
    vues = {v.cle for v in valeurs}
    assert set(VALEURS_GARDEES) <= vues, sorted(set(VALEURS_GARDEES) - vues)


def test_aucune_valeur_n_est_a_la_fois_traduite_et_gardee():
    assert not set(VALEURS_TRADUITES) & set(VALEURS_GARDEES)


def _valeur(nom: str, textes=(), refus_attrape=False) -> Valeur:
    return Valeur("x.py", 1, f"Refus : {{{nom}}}.", nom, nom, textes, refus_attrape, False)


def test_le_controle_sait_refuser():
    """Le cas zéro : un texte du code non déclaré, une valeur illisible au nom inconnu, un
    refus attrapé non déclaré `traduits` échouent ; une donnée nommée passe."""
    assert faute(_valeur("motif", (("phrase", "un motif"),)), ()) is not None
    assert faute(_valeur("pourquoi"), ()) is not None
    assert faute(_valeur("detail", refus_attrape=True), ()) is not None
    assert faute(_valeur("detail", refus_attrape=True), ("detail",)) is None
    assert faute(_valeur("numero"), ()) is None
    assert faute(_valeur("numero", (("phrase", "un texte"),)), ()) is not None


def test_un_texte_a_valeurs_garde_ses_valeurs_en_anglais():
    """Un fragment de `textes` qui porte une donnée (`{extension}`) la place dans les deux
    langues : sans elle, l'anglais la perdrait."""
    import re

    parametre = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
    a_valeurs = {fr: en for fr, en in messages_api.catalogue().textes.items() if "{" in fr}
    assert len(a_valeurs) >= 2, "le cas zéro : des textes à valeurs existent"
    ecarts = [
        fr
        for fr, en in a_valeurs.items()
        if sorted(parametre.findall(fr)) != sorted(parametre.findall(en))
    ]
    assert not ecarts, ecarts
