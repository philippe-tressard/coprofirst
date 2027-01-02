"""
Utilitaire d'import des lots depuis un fichier Excel (.xlsx).

Structure attendue du fichier (première ligne = en-tête ignorée) :
  Colonne A : id bâtiment       (entier direct, ex. 1 ; "P" ou vide pour parking)
  Colonne B : numéro de lot     (ex. 102)
  Colonne C : type              (AP, ST, T2, T3, T4, T5, CA, PS, LC, DIV)
  Colonne D : étage             (RDC, 1ER, 2EME, 1SS, 2SS)
  Colonne E : numéro de porte   (optionnel, ignoré)
  Colonne F : N° copropriétaire (ex. 408001)
  Colonne G : Nom copropriétaire (ex. ABEL CARON)

Règles métier :
  - PS (parking)  : batiment_id = None (le parking n'est pas rattaché à un bâtiment)
  - CA (cave)     : batiment_id = bâtiment du lot résidentiel du même propriétaire
                    (lookup sur le no_coproprietaire parmi les autres lignes)
  - Autres types  : batiment_id résolu depuis la colonne A

Chaque ligne importée crée un enregistrement staging ``LotImport``.
L'admin résout ensuite chaque ligne dans l'interface /admin/lots-import.

Usage depuis le conteneur :
  docker compose exec -u app api python -c "
  from app.utils.import_lots import importer_depuis_fichier
  importer_depuis_fichier('/import-data/213 - liste des lots.xlsx')
  "
"""

from __future__ import annotations

from app.utils import horloge
from typing import Optional

from sqlmodel import Session, select

#  La mécanique d'un import (ouverture du classeur, transaction, normalisation)
#  vit dans `import_xlsx` : elle était écrite à l'identique dans les trois modules.
#  Ce qui reste ici est la seule chose qui leur soit propre — comment lire les
#  colonnes. `normaliser` est ré-exporté : `acces.py` et `auto_match_service.py`
#  l'importent depuis ce module.
from app.utils.import_xlsx import (  # ré-export de `normaliser`
    importeurs,
    normaliser,
    purger_staging,
)

from app.models.core import Lot, LotImport, StatutLotImport, TypeLot
from app.utils.reprise_import_lots import Rangee, lignes_a_effacer, reprendre
from app.utils.resolution_lots import emplacement


# -- Types de lots spéciaux ---------------------------------------------------


def _est_parking(type_raw: Optional[str]) -> bool:
    """Vrai si le lot est un parking (PS)."""
    return bool(type_raw and type_raw.strip().upper().startswith("PS"))


def _est_cave(type_raw: Optional[str]) -> bool:
    """Vrai si le lot est une cave (CA)."""
    return bool(type_raw and type_raw.strip().upper().startswith("CA"))


# -- Helpers -------------------------------------------------------------------


def _resolve_batiment_id(bat_raw) -> Optional[int]:
    """Résout la valeur de la colonne A en id bâtiment.
    Retourne None si la valeur n'est pas un entier valide (ex. 'P', vide)."""
    if bat_raw is None:
        return None
    if isinstance(bat_raw, int):
        return bat_raw
    if isinstance(bat_raw, float) and bat_raw.is_integer():
        return int(bat_raw)
    # Tenter une conversion depuis string
    s = str(bat_raw).strip()
    if s.isdigit():
        return int(s)
    return None


# -- Import en base (staging) --------------------------------------------------

#:  Ce que « Remplacer » efface — et, par omission, ce qu'il PRÉSERVE (#824).
#:
#:  🔴 `ignore` ne figure PAS ici, et c'est le correctif : ce statut veut dire
#:  « l'admin a choisi d'écarter cette ligne ». L'ancien prédicat (`!= resolu`)
#:  l'emportait, si bien que réimporter le même fichier ressuscitait en silence
#:  les lignes délibérément mises de côté. Une décision d'administration ne se
#:  réécrit pas depuis un classeur.
#:
#:  ⚠️ DIVERGENCE ASSUMÉE avec les deux autres imports, qui ne purgent que
#:  `en_attente` : les lots effacent aussi les rapprochements à demi faits
#:  (`utilisateur_lie`, `lot_lie`). Ils portent l'arborescence de la copropriété
#:  — un classeur corrigé doit pouvoir la reposer entièrement, sinon un bâtiment
#:  mal saisi resterait lié à jamais. Les deux autres rapprochent des OBJETS
#:  déjà remis à des personnes : un demi-rapprochement y vaut plus qu'un
#:  réimport propre.
_PURGES_PAR_REMPLACER = (
    StatutLotImport.en_attente,
    StatutLotImport.utilisateur_lie,
    StatutLotImport.lot_lie,
)


def _ligne_connue(session: Session, batiment_id: Optional[int], numero: str) -> bool:
    """Une ligne en attente ou traitée porte-t-elle déjà cet emplacement ?"""
    connus = session.exec(
        select(LotImport.numero).where(LotImport.batiment_id == batiment_id)
    ).all()
    return emplacement(batiment_id, numero) in {emplacement(batiment_id, n) for n in connus}


def _traiter_rows(rows: list, session: Session, remplacer: bool) -> dict:
    """Traite les lignes du classeur et crée les LotImport en staging.

    Trois passes :
    - Passe 1 : construit un mapping no_coproprietaire → batiment_id
      à partir des lots résidentiels (ni cave ni parking).
    - Passe 2 : lit toutes les lignes :
        PS  → batiment_id = None
        CA  → batiment_id du lot résidentiel du même propriétaire (passe 1)
        autres → batiment_id résolu depuis la colonne A
    - Passe 3 : écrit les nouvelles, en rendant son lot à une ligne que « Remplacer »
      vient d'effacer (`reprise_import_lots`).
    """
    data_rows = rows[1:]  # ignorer l'en-tête
    stats: dict = {"importes": 0, "ignores": 0, "doublons": 0, "erreurs": []}

    #  Le lot d'une ligne effacée que le fichier ne saurait pas redire (#4086).
    effacees = lignes_a_effacer(session, _PURGES_PAR_REMPLACER) if remplacer else []
    if remplacer:
        purger_staging(session, LotImport, _PURGES_PAR_REMPLACER)

    # ── Passe 1 : mapping propriétaire → bâtiment (lots résidentiels) ──────
    owner_bat: dict[str, int] = {}  # no_coproprietaire → batiment_id
    for row in data_rows:
        if not row or len(row) < 3:
            continue
        t = str(row[2]).strip() if row[2] else None
        if not t or _est_cave(t) or _est_parking(t):
            continue
        no = str(row[5]).strip() if len(row) > 5 and row[5] not in (None, "") else None
        if no and no not in owner_bat:
            bid = _resolve_batiment_id(row[0])
            if bid is not None:
                owner_bat[no] = bid

    caves_connues = {
        emplacement(batiment_id, numero)
        for batiment_id, numero in session.exec(
            select(Lot.batiment_id, Lot.numero)
            .join(LotImport, LotImport.lot_id == Lot.id)
            .where(Lot.type == TypeLot.cave)
        ).all()
    }

    # ── Passe 2 : lecture ───────────────────────────────────────────────────
    rangees: list[Rangee] = []
    for i, row in enumerate(data_rows, start=2):
        if not row or len(row) < 3:
            continue

        bat_raw = row[0]
        num_raw = str(row[1]).strip() if row[1] is not None else None
        type_raw = str(row[2]).strip() if row[2] else None
        etage_raw = str(row[3]).strip() if len(row) > 3 and row[3] else None
        no_cop = str(row[5]).strip() if len(row) > 5 and row[5] not in (None, "") else None
        nom_cop = str(row[6]).strip() if len(row) > 6 and row[6] not in (None, "") else None

        # Champs requis (bat_raw peut être absent pour parking)
        if not num_raw or not type_raw:
            stats["ignores"] += 1
            continue

        # ── Résolution du bâtiment selon le type ───────────────────────────
        if _est_parking(type_raw):
            bat_id = None  # parking : pas de bâtiment
        elif _est_cave(type_raw):
            # Cave : bâtiment = bâtiment du lot résidentiel du même propriétaire
            bat_id = owner_bat.get(no_cop) if no_cop else None
            if bat_id is None:
                # Fallback : tenter la résolution directe depuis la colonne A
                bat_id = _resolve_batiment_id(bat_raw)
        else:
            bat_id = _resolve_batiment_id(bat_raw)
            if bat_id is None:
                stats["erreurs"].append(
                    f"Ligne {i} — bâtiment inconnu : {bat_raw!r} (lot {num_raw})"
                )
                continue

        numero = normaliser(num_raw)

        #  Une cave que l'état descriptif a située ailleurs que chez son propriétaire : la
        #  règle ci-dessus la croirait neuve, et le rapprochement créerait un second lot.
        ecrit = emplacement(_resolve_batiment_id(bat_raw), numero)
        if _est_cave(type_raw) and ecrit in caves_connues:
            stats["doublons"] += 1
            continue

        rangees.append(
            Rangee(
                rang=i,
                batiment_retenu=bat_id,
                batiment_ecrit=_resolve_batiment_id(bat_raw),
                numero=numero,
                type_raw=type_raw,
                etage_raw=etage_raw,
                no_coproprietaire=no_cop,
                nom_coproprietaire=nom_cop,
                est_cave=_est_cave(type_raw),
            )
        )

    # ── Passe 3 : écriture ──────────────────────────────────────────────────
    reprise = reprendre(session, effacees, rangees)
    reprises = {li.emplacement for li in reprise.reprises.values()}
    for r in rangees:
        ancienne = reprise.reprises.get(r.rang)
        if contestee := reprise.contestees.get(r.rang):
            session.add(contestee.ligne())
            stats["erreurs"].append(
                f"Ligne {r.rang} — cave {r.numero} : le fichier la dit à un autre "
                "copropriétaire que l'application. Rien n'a changé : à rattacher à la main."
            )
            continue

        batiment_id = ancienne.emplacement[0] if ancienne else r.batiment_retenu
        if ancienne is None and (
            r.emplacement in reprises or _ligne_connue(session, batiment_id, r.numero)
        ):
            stats["doublons"] += 1
            continue

        session.add(
            LotImport(
                batiment_id=batiment_id,
                numero=r.numero,
                type_raw=r.type_raw,
                etage_raw=r.etage_raw,
                no_coproprietaire=r.no_coproprietaire,
                nom_coproprietaire=r.nom_coproprietaire,
                lot_id=ancienne.champs["lot_id"] if ancienne else None,
                importe_le=horloge.maintenant(),
            )
        )
        stats["importes"] += 1

    return stats


#  Les deux points d'entrée d'un import — le mécanisme est dans `import_xlsx`.
importer_depuis_bytes, importer_depuis_fichier = importeurs(_traiter_rows)
