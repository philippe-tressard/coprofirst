"""Le LOT d'une ligne d'import de badges, retrouvé sans aucun compte (#1194).

## Pourquoi le lot, et pas le propriétaire

Un badge appartient au lot (`utils/porteurs_acces`). Tant qu'on l'attribuait à
une personne, une ligne ne se résolvait que si son propriétaire avait un compte
— et la plupart n'en ont pas : sur la sauvegarde du 23/09, 124 lignes de
télécommandes et 129 de Vigik attendaient une inscription qui ne viendra
peut-être jamais. Le lot, lui, se lit dans les fichiers du syndic.

| Badge | Ce que son fichier donne | Comment on retrouve le lot |
|---|---|---|
| Vigik | bâtiment + appartement | directement — 180 lignes sur 182 |
| télécommande | le seul nom du copropriétaire | ce nom, dans le **fichier des lots**, désigne un copropriétaire ; son **premier** parking (à défaut, son premier lot) |

## 🔴 Ce que ce module remplace

La règle du Vigik était écrite **deux fois** : `_etape_lot_par_adresse` dans le
routeur des imports, `_resoudre_lot_vigik` dans l'appariement à l'inscription.
La télécommande n'en avait aucune, faute de colonnes.

## ⚠️ Ce qu'il ne fait pas : deviner la PERSONNE

Un nom qui désigne deux copropriétaires ne rattache rien : la ligne reste à
préciser à l'écran. Le nom COMPLET départage d'abord — « PERRIN FRANCOIS »
parmi trois PERRIN —, puis le NOM DE FAMILLE (le premier mot : « LYON »
désigne « LYON Marcel » et non la « BANQUE POPULAIRE DE LYON », signalé le
23/09/2026), puis un nom inclus dans un seul, puis un mot commun à un seul. Un badge rattaché au mauvais copropriétaire montrerait son code aux
voisins.

Plusieurs PARKINGS, en revanche, ne bloquent plus (arbitré le 23/09/2026 :
« si plusieurs parkings, prendre le 1er ») : les porteurs sont les mêmes —
ceux du copropriétaire —, seul le numéro affiché change, et il se corrige.
Ni plusieurs NUMÉROS DE COMPTE sous un nom complet identique (#1338) : c'est le
même ménage, et ses parkings se mettent en commun — sauf si deux foyers INSCRITS portent ce nom
(`utils/homonymes`, 27/12/2026) : la ligne attend alors que le conseil choisisse le lot.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Callable

from sqlmodel import Session, select

from app.models.copropriete import Lot
from app.models.core import LotImport
from app.utils.homonymes import comptes_nommables, foyer_nomme
from app.utils.import_xlsx import NOTE_NOM_PARTAGE, normaliser
from app.utils.lecture_unique import lue_une_fois
from app.utils.nom_valide import nom_de
from app.utils.rapprochement_noms import _cle_de_nom, _matches_user, nomme_la_personne
from app.utils.tri_naturel import cle_naturelle
from app.utils.valeurs import valeur
from app.utils.vente_depuis_fichier import lecteur_des_perimees

#: Les mots d'un nom qui ne désignent personne en particulier. Sans eux,
#: « Madame X » et « Madame Y » seraient le même copropriétaire.
_MOTS_VIDES = {
    "madame",
    "monsieur",
    "mademoiselle",
    "epoux",
    "epouse",
    "indivision",
    "succession",
    "consorts",
    "veuve",
    "societe",
    "mme",
    "des",
    "les",
    "ste",
    "sci",
    "cie",
}


def _mots(nom: str | None) -> set[str]:
    #  Trois lettres suffisent : « LUC », « ROY » départagent, et les écarter
    #  rendait « BERNARD Luc » indiscernable de « BERNARD » tout court.
    return {m for m in _cle_de_nom(nom).split() if len(m) >= 3 and m not in _MOTS_VIDES}


def _famille(nom: str | None) -> str:
    """Le nom de famille d'un fichier du syndic : son premier mot significatif."""
    for m in _cle_de_nom(nom).split():
        if len(m) >= 3 and m not in _MOTS_VIDES:
            return m
    return ""


def _par_adresse(session: Session) -> Callable[[object], int | None]:
    """Vigik : le lot par son bâtiment et son appartement."""
    from app.utils.import_vigiks import _build_lot_index

    index = _build_lot_index(session)

    def trouver(imp) -> int | None:
        if not imp.batiment_raw or not imp.appartement_raw:
            return None
        return index.get((normaliser(imp.batiment_raw), normaliser(imp.appartement_raw)))

    return trouver


def imports_situes(session: Session) -> list[LotImport]:
    """Les lignes du fichier des lots que l'import a rattachées à un lot (#3432)."""
    return list(session.exec(select(LotImport).where(LotImport.lot_id != None)).all())  # noqa: E711


def nom_du_fichier_par_lot(session: Session) -> dict[int, str]:
    """Le nom du copropriétaire de chaque lot, tel que le fichier des lots l'écrit — la
    première ligne qui en donne un (#3432), sauf périmé par une vente (#4128). Ce nom ne
    regarde que le conseil syndical."""
    noms: dict[int, str] = {}
    perimee = lecteur_des_perimees(session)
    for li in imports_situes(session):
        if li.nom_coproprietaire and not perimee(li):
            noms.setdefault(li.lot_id, li.nom_coproprietaire)
    return noms


@lue_une_fois
def lots_du_nom(session: Session) -> Callable[[str | None], set[int]]:
    """Un nom → TOUS les lots du copropriétaire qu'il désigne au fichier des lots.

    Ensemble vide si le nom ne désigne personne, ou plusieurs copropriétaires. Un lot vendu
    depuis le fichier n'est plus à celui qu'il nomme (#4128).
    Sert la télécommande (son premier parking, ci-dessous) et le locataire qui
    nomme son propriétaire (`utils/rattachement_locataire`) : deux règles pour
    « ce nom est-il ce copropriétaire ? » divergeraient au premier homonyme.
    """
    lots_de: dict[str, set[int]] = defaultdict(set)
    mots_de: dict[str, set[str]] = {}
    famille_de: dict[str, str] = {}
    nom_de: dict[str, str] = {}
    perimee = lecteur_des_perimees(session)
    for li in imports_situes(session):
        if perimee(li):
            continue
        copro = li.no_coproprietaire or li.nom_coproprietaire
        if not copro:
            continue
        mots_de.setdefault(copro, _mots(li.nom_coproprietaire))
        famille_de.setdefault(copro, _famille(li.nom_coproprietaire))
        nom_de.setdefault(copro, _cle_de_nom(li.nom_coproprietaire))
        lots_de[copro].add(li.lot_id)

    def trouver(nom: str | None) -> set[int]:
        mots = _mots(nom)
        if not mots:
            return set()
        famille = _famille(nom)
        #  Du plus sûr au plus large ; le premier palier qui désigne UN
        #  copropriétaire l'emporte, un palier ambigu arrête la recherche.
        paliers = (
            lambda c: mots_de[c] == mots,
            lambda c: len(mots) == 1 and famille_de[c] == famille,
            lambda c: mots <= mots_de[c],
            lambda c: bool(mots_de[c] & mots),
        )
        for garder in paliers:
            candidats = [c for c in mots_de if garder(c)]
            #  🔴 Un même nom COMPLET sous plusieurs numéros de compte est UN
            #  copropriétaire (#1338, 26/09/2026) : « BLONDEL MARC ; CATHERINE »
            #  sous 408002 et 408003 se lisait comme deux personnes, et rien ne se
            #  rattachait. Des homonymes aux prénoms différents restent ambigus.
            if candidats and len({nom_de[c] for c in candidats}) == 1:
                return set().union(*(lots_de[c] for c in candidats))
            if candidats:
                return set()
        return set()

    return trouver


def _par_coproprietaire(session: Session, nature: str) -> Callable[[object], int | None]:
    """Télécommande : le nom du fichier → un copropriétaire du fichier des lots → son lot."""
    natures = {lot.id: valeur(lot.type) for lot in session.exec(select(Lot)).all()}
    numeros = {lot.id: lot.numero for lot in session.exec(select(Lot)).all()}
    lots_de = lots_du_nom(session)

    def premier(lots: set[int]) -> int | None:
        """Le premier parking par numéro, à défaut le premier lot."""
        ordre = sorted(
            lots, key=lambda i: (natures.get(i) != nature, cle_naturelle(numeros.get(i)))
        )
        return ordre[0] if ordre else None

    comptes = comptes_nommables(session)

    def partage(nom: str) -> bool:
        """Deux foyers inscrits portent ce nom. Le fichier départage encore un nom entier qui
        n'est celui d'aucun compte."""
        memes = [c for c, cles in comptes if _matches_user(nom, cles)]
        if len(memes) < 2 or foyer_nomme(session, nom, memes):
            return False
        return len(_mots(nom)) == 1 or any(nomme_la_personne(nom, *nom_de(c)) for c in memes)

    def trouver(imp) -> int | None:
        nom = imp.nom_proprietaire
        return None if nom and partage(nom) else premier(lots_de(nom))

    return trouver


def noter_le_partage(imp, foyer: list) -> None:
    """La ligne sans lot dont le nom est celui de deux foyers le dit au conseil, dans sa note ; celle
    qui a trouvé son foyer cesse de le dire. Une note du conseil ne se réécrit pas."""
    if foyer or imp.lot_id:
        if imp.notes_admin == NOTE_NOM_PARTAGE:
            imp.notes_admin = None
    elif not imp.notes_admin:
        imp.notes_admin = NOTE_NOM_PARTAGE


def trouveur_de_lot(type_acces, session: Session) -> Callable[[object], bool]:
    """Rend l'étape qui pose le lot d'une ligne, et dit si elle l'a posé.

    Les index sont bâtis UNE fois : l'appariement parcourt des centaines de
    lignes, et relire tous les lots pour chacune le rendrait quadratique.
    """
    if type_acces.acces_suit_le_lot:
        trouver = _par_adresse(session)
    else:
        trouver = _par_coproprietaire(session, type_acces.types_lot[0])

    #  🔴 LE PARC D'ABORD (#1338, 26/09/2026) : « appuie-toi aussi sur la vue
    #  Espace CS / Vigiks & Télécommandes, des ajustements manuels ont pu être
    #  faits ». Un code déjà au parc avec un lot garde CE lot — le conseil l'a
    #  posé, le fichier du syndic ne le défait pas. Le nom ne parle qu'ensuite.
    modele = type_acces.modele
    lot_au_parc = {
        code: lot_id
        for code, lot_id in session.exec(
            select(modele.code, modele.lot_id).where(modele.lot_id != None)  # noqa: E711
        ).all()
    }
    code_de = type_acces.colonne_code_import

    def etape(imp) -> bool:
        if imp.lot_id:
            return False
        lot_id = lot_au_parc.get(getattr(imp, code_de)) or trouver(imp)
        if lot_id:
            imp.lot_id = lot_id
        return bool(lot_id)

    return etape


__all__ = ["lots_du_nom", "noter_le_partage", "trouveur_de_lot"]
