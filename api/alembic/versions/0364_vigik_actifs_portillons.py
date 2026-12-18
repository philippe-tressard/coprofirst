"""Les Vigik actifs reçoivent les portillons, et « Copropriété entière » se développe (17/12/2026).

Décision de Philippe du 17/12/2026 : « L'accès des badges Actif doit avoir en plus d'un ou
plusieurs bâtiments, les Portillons » — badges existants compris, télécommandes exclues ;
« Copropriété entière » s'écrit plutôt tous les bâtiments et les portillons, « c'est plus
explicite ». Elle remplace la règle du 15/09/2026, où les portillons étaient une faculté.

Le code écrit la règle à chaque écriture d'un accès (`acces_choix.completer_acces`) ; cette
migration rattrape le parc DÉJÀ enregistré. Elle ne touche que les Vigik au statut actif
dont l'accès est connu : une liste vide ou absente reste « on ne sait pas » (#953), un
badge perdu ou suspendu garde son histoire. Sans portillon configuré (`acces_fixes_vigik`)
ni bâtiment dans l'arbre, elle n'écrit rien.

⚠️ Elle ne peut pas importer `acces_choix` (le code de l'application change, elle non) :
`_codes_complets` en est la copie, que `test_acces_portillons.py` éprouve contre
`codes_complets` sur les mêmes cas.

⚠️ Aucune ligne de journal de sécurité : les portes ajoutées ici le sont par la décision
datée ci-dessus, pas par un membre du conseil — la PR du lot le dit.

Données seules : l'image précédente lit les mêmes colonnes (#1757). Le retour arrière ne
retire rien : on ne saurait plus quels portillons ont été posés ici ou par le conseil.

Revision ID: 0364
Revises: 0363
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0364"
down_revision = "0363"
branch_labels = None
depends_on = None

CLE_FIXES = "acces_fixes_vigik"


def _codes_complets(codes, racine, batiments, fixes):
    """Copie de `acces_choix.codes_complets` — voir l'en-tête."""
    developpes = []
    for code in codes:
        for c in batiments if (code == racine and batiments) else [code]:
            if c not in developpes:
                developpes.append(c)
    if not any(c in batiments for c in developpes):
        return developpes
    for c in fixes:
        if c not in developpes:
            developpes.append(c)
    ordre = {c: i for i, c in enumerate(batiments + fixes)}
    return sorted(developpes, key=lambda c: ordre.get(c, len(ordre)))


def _fixes(bind) -> list:
    valeur = bind.execute(
        sa.text("SELECT valeur FROM config_site WHERE cle = :cle").bindparams(cle=CLE_FIXES)
    ).scalar()
    try:
        codes = json.loads(valeur) if valeur else []
    except ValueError:
        return []
    return [str(c) for c in codes if c] if isinstance(codes, list) else []


def upgrade() -> None:
    bind = op.get_bind()
    fixes = _fixes(bind)
    racine = bind.execute(
        sa.text(
            "SELECT code FROM perimetre WHERE portee_globale AND parent_id IS NULL AND actif "
            "ORDER BY ordre, code LIMIT 1"
        )
    ).scalar()
    batiments = [
        r[0]
        for r in bind.execute(
            sa.text(
                "SELECT code FROM perimetre WHERE batiment_id IS NOT NULL AND actif "
                "AND selectionnable ORDER BY ordre, code"
            )
        )
    ]
    if not batiments:
        return
    lignes = bind.execute(
        sa.text(
            "SELECT id, perimetre_cible FROM vigik "
            "WHERE CAST(statut AS TEXT) = :actif AND perimetre_cible IS NOT NULL"
        ).bindparams(actif="actif")
    ).all()
    for ident, perimetre in lignes:
        try:
            codes = json.loads(perimetre) or []
        except ValueError:
            continue
        if not isinstance(codes, list) or not codes:
            continue
        complets = _codes_complets(codes, racine, batiments, fixes)
        if complets != codes:
            bind.execute(
                sa.text("UPDATE vigik SET perimetre_cible = :p WHERE id = :id").bindparams(
                    p=json.dumps(complets, ensure_ascii=False), id=ident
                )
            )


def downgrade() -> None:
    pass
