"""Les textes que le fil compose se disent dans la langue du lecteur (#3392).

Les collecteurs du fil (`routers/flux/`) écrivaient le titre et la ligne de détail d'une
carte en français : « Résolu en 00j23h54' », « Point CS / Syndic du 3 décembre 2026 »,
« 3 votes », « Nouveau prestataire ». Le site et les apps les affichent tels quels : un
lecteur anglais les lisait en français. Ce qu'une personne a écrit (le titre d'une
affaire, la question d'un sondage, la réponse au règlement) reste dans sa langue ; seul
l'habillage du code se traduit, en phrases entières (`messages_api.formuler`).

Deux contrôles :

- la récidive : aucun `FluxItem(titre=…, detail=…)` n'écrit un texte en dur, ni une
  f-string — hors d'un appel à `formuler` / `texte` / `formuler_selon_nombre` ;
- le comportement : les phrases rendues en anglais, entières, et en français inchangées.
"""

from __future__ import annotations

import ast
import pathlib
import re
from datetime import datetime, timedelta
from types import SimpleNamespace

from app.routers.flux import points_conseil, tickets
from app.routers.flux.communaute import _pluriel_votes
from app.utils.messages_api import formuler_selon_nombre

_FLUX = pathlib.Path(__file__).resolve().parents[1] / "app" / "routers" / "flux"

#: Les appels qui portent la langue : un texte placé dedans est un gabarit du catalogue.
_TRADUCTEURS = {"formuler", "texte", "formuler_selon_nombre"}
#: Un texte qui se lit : au moins une lettre (« · » ou « — » seuls sont des séparateurs).
_LETTRE = re.compile(r"[A-Za-zÀ-ÿ]")


def _textes_en_dur(expr: ast.AST) -> list[int]:
    """Les lignes d'une expression où un texte lisible est écrit hors d'un traducteur."""
    fautes: list[int] = []

    def visiter(n: ast.AST) -> None:
        if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in (
            _TRADUCTEURS
        ):
            #  Le gabarit d'un traducteur est littéral : une f-string ne serait pas au
            #  catalogue, et `formuler` la rendrait en français sans un mot.
            if n.args and isinstance(n.args[0], ast.JoinedStr):
                fautes.append(n.lineno)
            return
        #  Une condition (`nouveau == "ouvert"`) compare une valeur : elle ne s'affiche pas.
        if isinstance(n, ast.Compare):
            return
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and _LETTRE.search(n.value):
            fautes.append(n.lineno)
            return
        for enfant in ast.iter_child_nodes(n):
            visiter(enfant)

    visiter(expr)
    return fautes


def _fautes(source: str) -> list[int]:
    """Tout argument nommé `titre=` ou `detail=` : celui d'un `FluxItem(…)`, et ceux qui
    l'apportent par un détour (`partial(_carte_mise_a_jour, detail=…)`, `_carte_membre`)."""
    fautes: list[int] = []
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.Call):
            for mot in n.keywords:
                if mot.arg in ("titre", "detail"):
                    fautes += _textes_en_dur(mot.value)
    return fautes


def test_la_detection_voit_un_texte_en_dur():
    """Le cas zéro : une carte écrite à l'ancienne est vue, une carte traduite passe."""
    assert _fautes('FluxItem(titre=f"Point du {d}", detail="Nouveau prestataire")') == [1, 1]
    assert _fautes('FluxItem(detail=a + " · Clos")') == [1]
    assert _fautes('FluxItem(titre=t.titre, detail=formuler("Nouveau prestataire", l))') == []
    assert _fautes('FluxItem(detail=" · ".join(parts))') == []
    assert _fautes('partial(_carte, detail="Réouvert")') == [1]
    assert _fautes('FluxItem(detail=formuler(f"Résolu en {d}", l))') == [1]
    assert _fautes('FluxItem(detail=formuler("R", l) if x == "ouvert" else d)') == []


def test_aucun_collecteur_n_ecrit_un_texte_en_francais():
    fautifs = {
        f.name: lignes for f in sorted(_FLUX.glob("*.py")) if (lignes := _fautes(f.read_text()))
    }
    assert not fautifs, (
        "Ces cartes du fil écrivent un texte en dur — le composer par "
        f"`messages_api.formuler(…, ctx.langue)` : {fautifs}"
    )


def test_le_nombre_s_accorde_selon_la_langue():
    """« 0 vote » en français (le singulier va jusqu'à 1), « 0 votes » en anglais."""
    assert [_pluriel_votes(n, "fr") for n in (0, 1, 2)] == ["0 vote", "1 vote", "2 votes"]
    assert [_pluriel_votes(n, "en") for n in (0, 1, 2)] == ["0 votes", "1 vote", "2 votes"]
    assert formuler_selon_nombre("{n} vote", "{n} votes", 1, "en") == "1 vote"


def test_les_cartes_en_anglais():
    cree = datetime(2026, 12, 1, 8, 0)
    tk = SimpleNamespace(
        id=1,
        numero="TK-1",
        titre="Fuite",
        categorie="panne",
        priorite=None,
        cree_le=cree,
        ferme_le=cree + timedelta(hours=23, minutes=54),
        statut="résolu",
    )
    assert tickets.detail_resolu(tk, "en") == "Resolved in 00d23h54'"
    assert tickets.detail_resolu(tk, "fr") == "Résolu en 00j23h54'"
    assert points_conseil.titre_point(cree.date(), "en").startswith(
        "Co-owners' council / managing agent meeting of "
    )
    assert points_conseil.detail_point(1, "en") == "Minutes approved — 1 case discussed."
    assert points_conseil.detail_point(2, "fr") == "Compte rendu validé — 2 affaires abordées."


def test_le_fil_sert_ses_phrases_en_anglais():
    """Par HTTP : la carte d'une affaire neuve dit « New case », et en français rien ne change."""
    from app.models.core import RoleUtilisateur
    from tests.aides_http import base_http, client_http
    from tests.aides_suivi import affaire_ouverte

    with base_http() as moteur:
        ident = affaire_ouverte(moteur, "Ascenseur", statut="ouvert")
        details = {}
        for langue in ("fr", "en"):
            http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)
            fil = http.get("/flux").json()
            cartes = fil["items"] if isinstance(fil, dict) else fil
            (carte,) = [c for c in cartes if (c.get("meta") or {}).get("ticket_id") == ident]
            details[langue] = carte["detail"]
    assert details == {"fr": "Nouveau ticket", "en": "New case"}


def test_les_libelles_des_mises_a_jour_sont_au_catalogue():
    """`_MISES_A_JOUR` garde ses libellés en table, traduits à la pose par `formuler` :
    le contrôle du catalogue ne lit pas une variable, ce test lit la table."""
    from app.utils import messages_api

    phrases = messages_api.catalogue("courriels").par_phrase
    libelles = [libelle for _type, _prefixe, libelle, _icone in tickets._MISES_A_JOUR]
    assert libelles and all(libelle in phrases for libelle in libelles), libelles
