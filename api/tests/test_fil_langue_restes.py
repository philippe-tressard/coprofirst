"""Le fil d'activité dans la langue du lecteur : les trois restes de #3392 (#3424).

1. **Le lieu d'un document** (« Document ajouté dans Résidence › Fiche, rubrique Plans »)
   se dit dans la langue du lecteur ; les noms d'onglet et de rubrique y sont ceux de
   l'interface anglaise (`front/src/lib/i18n/en`), lus ici pour qu'ils ne divergent pas.
2. **Un badge SAISI ne se traduit pas** : la catégorie d'une question de la FAQ, texte
   libre du conseil, valait « Wanted » en anglais quand elle s'écrivait « Recherche »
   (le type d'une petite annonce). La provenance se lit au type de carte
   (`badges_fil.TYPES_A_BADGE_SAISI`), jamais au texte ; un badge neuf qui ne vient pas
   d'une table du code se déclare.
3. **La date de clôture d'un sondage** se dit « 15 December » en anglais (jj/mm, ambigu
   pour un lecteur américain), « 15/12 » en français, inchangé.
"""

from __future__ import annotations

import ast
import re
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.routers.flux.schemas import FluxItem
from app.utils import badges_fil
from app.utils.dates_fr import jour_mois
from app.utils.documents import RUBRIQUES, endroit_document
from app.utils.question_reglement.texte import CODE_CATEGORIE as CODE_TEXTES
from app.utils.question_reglement.texte import CODE_CATEGORIE_AG as CODE_DECISIONS

RACINE = Path(__file__).resolve().parents[2]
RESIDENT = SimpleNamespace(has_role=lambda *roles: False)
ADMIN = SimpleNamespace(has_role=lambda *roles: True)

#: Le lieu d'un document, en anglais : un cas par rubrique de `RUBRIQUES`, et les trois
#: phrases fixes. Une rubrique neuve sans sa phrase fait échouer
#: `test_chaque_rubrique_a_sa_phrase_anglaise`.
ANGLAIS_PAR_RUBRIQUE = {
    "plan_residence": "Document added to Residence › Details, under Plans",
    "reglement_copropriete": "Document added to Residence › Details, under Co-ownership rules",
    "pv_ag": "Document added to Residence › Details, under General meeting minutes",
    CODE_TEXTES: "Document added to Residence › Rules, among the texts the assistant reads",
    CODE_DECISIONS: (
        "Document added to Residence › Rules, among the general meeting decisions the "
        "assistant reads"
    ),
}


def _doc(code: str | None = None, **champs) -> SimpleNamespace:
    valeurs = {"id": 7, "ticket_id": None, "contrat_id": None}
    valeurs.update(champs)
    return SimpleNamespace(categorie=SimpleNamespace(code=code) if code else None, **valeurs)


def test_chaque_rubrique_a_sa_phrase_anglaise():
    """`formuler` retombe sur le français sans un mot : une rubrique de `RUBRIQUES` sans
    sa phrase au catalogue partirait en français, et rien d'autre ne le dirait (le
    gabarit est calculé, `test_messages_api` ne le voit pas)."""
    assert set(ANGLAIS_PAR_RUBRIQUE) == set(RUBRIQUES)
    for code, anglais in ANGLAIS_PAR_RUBRIQUE.items():
        francais = endroit_document(_doc(code), RESIDENT, "fr")
        assert endroit_document(_doc(code), RESIDENT, "en") == anglais, code
        assert anglais != francais


@pytest.mark.parametrize(
    "doc, lecteur, francais, anglais",
    [
        (
            _doc(ticket_id=3),
            RESIDENT,
            "Pièce jointe ajoutée à une affaire",
            "Attachment added to a case",
        ),
        (
            _doc(contrat_id=4),
            ADMIN,
            "Document ajouté à la fiche d'un prestataire",
            "Document added to a contractor's record",
        ),
        (_doc(contrat_id=4), RESIDENT, "Nouveau document", "New document"),
        (_doc("autre_categorie"), RESIDENT, "Nouveau document", "New document"),
        (_doc(None), RESIDENT, "Nouveau document", "New document"),
    ],
)
def test_les_phrases_fixes_se_disent_dans_la_langue(doc, lecteur, francais, anglais):
    assert endroit_document(doc, lecteur, "fr") == francais
    assert endroit_document(doc, lecteur, "en") == anglais


def _catalogue_anglais_du_front() -> dict[str, str]:
    """Les clés françaises du catalogue de l'interface et leur anglais, tous domaines."""
    motif = re.compile(
        r"""^\s*(?:'([^']+)'|"([^"]+)"|([\wÀ-ÿ]+))\s*:\s*(?:'([^']*)'|"([^"]*)")""", re.M
    )
    lu: dict[str, str] = {}
    for fichier in sorted((RACINE / "front/src/lib/i18n/en").glob("*.ts")):
        for m in motif.finditer(fichier.read_text("utf-8")):
            lu[m.group(1) or m.group(2) or m.group(3)] = m.group(4) or m.group(5) or ""
    return lu


def _sans_pictogramme(libelle: str) -> str:
    """« 🏢 Fiche » → « Fiche » : l'onglet de `pages.ts` porte son pictogramme."""
    return re.sub(r"^[^\wÀ-ÿ]+", "", libelle).strip()


def test_les_noms_d_onglet_et_de_rubrique_sont_ceux_de_l_interface():
    """L'anglais du lieu nomme l'onglet et la rubrique comme l'écran anglais les montre :
    une retouche du catalogue du front sans le serveur fait diverger le fil de l'écran."""
    front = _catalogue_anglais_du_front()
    assert front, "INCONNU : catalogue anglais du front illisible"
    #  Un onglet porte son pictogramme (« ⚖️ Règlement » → « ⚖️ Rules ») : sa clé l'emporte
    #  sur le même mot nu, qui nomme autre chose (« Règlement » → « Co-ownership rules »).
    onglets = dict(front)
    for cle, en in front.items():
        if _sans_pictogramme(cle) != cle:
            onglets[_sans_pictogramme(cle)] = _sans_pictogramme(en)
    for code, (onglet, precision) in RUBRIQUES.items():
        attendu_onglet = " › ".join(onglets[partie] for partie in onglet.split(" › "))
        anglais = ANGLAIS_PAR_RUBRIQUE[code]
        assert f" {attendu_onglet}, " in anglais, (code, attendu_onglet)
        if precision.startswith("rubrique "):
            assert anglais.endswith(f", under {front[precision.removeprefix('rubrique ')]}")


def _servi(type_carte: str, badge: str, langue: str) -> FluxItem:
    item = FluxItem(type=type_carte, date=datetime(2026, 12, 1), titre="t", badges=[badge])
    badges_fil.servir(item, langue)
    return item


@pytest.mark.parametrize("categorie", ["Recherche", "Diagnostic", "Ouverte"])
def test_une_categorie_de_faq_reste_dans_sa_langue(categorie):
    """Une catégorie saisie qui ressemble à un libellé du code n'en prend pas l'anglais."""
    francais, anglais = _servi("faq", categorie, "fr"), _servi("faq", categorie, "en")
    assert anglais.badges == [categorie]
    assert anglais.etiquettes[0].teinte == francais.etiquettes[0].teinte


def test_un_badge_du_code_se_traduit_toujours():
    servi = _servi("annonce", badges_fil.LIBELLES_BADGE_ANNONCE["disponible"], "en")
    assert servi.badges == ["Available"]
    assert _servi("diagnostic", badges_fil.LIBELLES_BADGE_FIL["diagnostic"], "en").badges == [
        "Property report"
    ]


#: Ce qu'un collecteur du fil peut passer à `badges=` sans se déclarer : un libellé d'une
#: table du code (`LIBELLES_…`, `VERDICTS`), ou une fonction de `routers/flux/commun.py`
#: qui les compose.
_TABLES_DU_CODE = re.compile(r"^(LIBELLES_\w+|VERDICTS)$")
_COMPOSEURS = {"badges_ticket", "badges_marqueurs"}


def _vient_du_code(noeud: ast.expr) -> bool:
    if isinstance(noeud, ast.Subscript):
        return isinstance(noeud.value, ast.Name) and bool(_TABLES_DU_CODE.match(noeud.value.id))
    if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Attribute):
        cible = noeud.func.value
        return (
            noeud.func.attr == "get"
            and isinstance(cible, ast.Name)
            and bool(_TABLES_DU_CODE.match(cible.id))
        )
    return False


def _badges_des_collecteurs() -> dict[str, list[tuple[str, bool]]]:
    """Par type de carte : chaque `badges=` d'un `FluxItem(...)` et s'il vient du code."""
    vus: dict[str, list[tuple[str, bool]]] = {}
    for fichier in sorted((RACINE / "api/app/routers/flux").glob("*.py")):
        for noeud in ast.walk(ast.parse(fichier.read_text("utf-8"))):
            if not (isinstance(noeud, ast.Call) and getattr(noeud.func, "id", None) == "FluxItem"):
                continue
            mots = {k.arg: k.value for k in noeud.keywords}
            if "badges" not in mots:
                continue
            valeur, type_carte = mots["badges"], mots.get("type")
            if isinstance(valeur, ast.IfExp):
                valeur = valeur.body
            if isinstance(valeur, ast.List):
                du_code = all(_vient_du_code(e) for e in valeur.elts)
            else:
                du_code = (
                    isinstance(valeur, ast.Call) and getattr(valeur.func, "id", "") in _COMPOSEURS
                )
            cle = type_carte.value if isinstance(type_carte, ast.Constant) else "<calculé>"
            vus.setdefault(cle, []).append((f"{fichier.name}:{noeud.lineno}", du_code))
    return vus


def test_un_badge_saisi_se_declare_et_la_declaration_sert():
    vus = _badges_des_collecteurs()
    assert vus, "INCONNU : aucun `badges=` relevé dans routers/flux"
    saisis = {t for t, lieux in vus.items() if not all(du_code for _, du_code in lieux)}
    hors_declaration = {
        t: [lieu for lieu, du_code in vus[t] if not du_code]
        for t in saisis - badges_fil.TYPES_A_BADGE_SAISI
    }
    assert not hors_declaration, (
        "badge qui ne vient d'aucune table du code : le déclarer dans "
        f"`badges_fil.TYPES_A_BADGE_SAISI` s'il est saisi, sinon le poser par une table : "
        f"{hors_declaration}"
    )
    assert badges_fil.TYPES_A_BADGE_SAISI <= saisis, "déclaration qui ne sert plus"


@pytest.mark.parametrize(
    "jour, francais, anglais",
    [(date(2026, 12, 15), "15/12", "15 December"), (date(2027, 1, 3), "03/01", "3 January")],
)
def test_le_jour_et_le_mois_se_disent_dans_la_langue(jour, francais, anglais):
    assert jour_mois(jour, "fr") == francais
    assert jour_mois(datetime.combine(jour, datetime.min.time()), "en") == anglais


def test_aucun_jour_mois_numerique_hors_dates_fr():
    """« 15/12 » ne se compose plus à la main : il se lit dans la langue (`jour_mois`)."""
    trouves = [
        f"{f.relative_to(RACINE)}"
        for f in (RACINE / "api/app").rglob("*.py")
        if f.name != "dates_fr.py"
        and re.search(r"""strftime\(["']%d/%m["']\)""", f.read_text("utf-8"))
    ]
    assert not trouves, trouves
