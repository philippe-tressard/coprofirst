"""Les PV d'AG sur leur profil propre : copropriétaires, CS et syndic, sans les locataires (#3255).

Décision de Philippe du 02/12/2026. Avant elle, `pv_ag` valait `copropriétaires_et_cs` en
production, où le syndic ne lisait aucun PV, et `résidence_tous` dans une base neuve, où le
locataire les lisait. La migration de démarrage qui avait posé la première valeur ne marchait
plus depuis le retrait de SQLite (#3254).

- `upgrade` pose le profil `PROFIL_PV_AG` s'il manque, avec les valeurs du seed, lues et
  jamais recopiées. La migration passe avant le seed (`start.sh`, puis `demarrage`). Elle
  rattache ensuite `pv_ag` à ce profil, quel que soit le profil d'avant. Rejouée, elle
  n'écrit rien de plus. Un document qui porte sa propre surcharge garde la sienne.
- `downgrade` rend `pv_ag` à `copropriétaires_et_cs`, l'état de la production avant la
  migration. Le profil reste : la version précédente du code le lit comme tout autre
  (`profil_admet`), et le retirer pourrait laisser une surcharge sans profil.
"""

import sqlalchemy as sa
from alembic import op

from app.seed.profils_documents import PROFIL_PV_AG, PROFILS

revision = "0356"
down_revision = "0355"
branch_labels = None
depends_on = None

#: Le profil de `pv_ag` en production avant cette migration (#3255).
PROFIL_D_AVANT = "copropriétaires_et_cs"


def _rattacher_pv_ag(conn, profil: str) -> None:
    conn.execute(
        sa.text(
            "UPDATE categorie_document SET profil_acces_id = "
            "(SELECT id FROM profil_acces_document WHERE code = :profil) "
            "WHERE code = 'pv_ag' "
            "AND EXISTS (SELECT 1 FROM profil_acces_document WHERE code = :profil)"
        ).bindparams(profil=profil)
    )


def upgrade() -> None:
    conn = op.get_bind()
    (profil,) = [p for p in PROFILS if p["code"] == PROFIL_PV_AG]
    conn.execute(
        sa.text(
            "INSERT INTO profil_acces_document "
            "(code, libelle, description, roles_autorises, require_cs, actif) "
            "SELECT :code, :libelle, :description, :roles, :cs, TRUE "
            "WHERE NOT EXISTS (SELECT 1 FROM profil_acces_document WHERE code = :code)"
        ).bindparams(
            code=profil["code"],
            libelle=profil["libelle"],
            description=profil["description"],
            roles=profil["roles_autorises"],
            cs=profil["require_cs"],
        )
    )
    _rattacher_pv_ag(conn, PROFIL_PV_AG)


def downgrade() -> None:
    _rattacher_pv_ag(op.get_bind(), PROFIL_D_AVANT)
