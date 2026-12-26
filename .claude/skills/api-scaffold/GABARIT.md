# api-scaffold — le gabarit : le code de départ des §1 à §5

Annexe de `SKILL.md`, chargée à la demande, au moment de créer (#3191). Les RÈGLES de chaque
étape restent dans `SKILL.md`, chargé d'office par le hook avant d'écrire sous `api/` : ce
fichier ne porte que le code de départ, sorti pour faire place aux portes uniques (§0).

## §1. Modèle SQLModel — `api/app/models/<domaine>.py`

```python
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


class NouvelleEntite(SQLModel, table=True):
    __tablename__ = "nouvelle_entite"
    id: Optional[int] = Field(default=None, primary_key=True)
    nom: str                                           # français, snake_case
    batiment_id: Optional[int] = Field(default=None, foreign_key="batiment.id")
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    mis_a_jour_le: Optional[NaiveDatetime] = None
```

## §2. Schémas Pydantic — là où ils servent

```python
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas_communs import CorpsRecu, TexteCourt


class EntiteCreate(CorpsRecu):      # entrée : textes bornés ; ni id, ni horodatage
    nom: TexteCourt                 # une ligne ; `str` seul : la borne large du corps

class EntiteRead(BaseModel):        # sortie : jamais bornée
    id: int
    nom: str
    cree_le: datetime

    class Config:                   # `from_attributes` s'écrit ainsi dans le dépôt
        from_attributes = True

class EntiteUpdate(CorpsRecu):      # PATCH partiel : tout Optional
    nom: Optional[TexteCourt] = None
```

## §3. Migration Alembic — `api/alembic/versions/NNNN_slug.py`

```python
"""Ce que la migration fait, et pourquoi — en français."""
import sqlalchemy as sa
from alembic import op

revision = "NNNN"
down_revision = "NNNN-1"
branch_labels = None
depends_on = None

TABLE = "nouvelle_entite"   # un IDENTIFIANT s'interpole depuis une constante


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nom", sa.String, nullable=False),
        sa.Column("batiment_id", sa.Integer, sa.ForeignKey("batiment.id"), nullable=True),
        sa.Column("cree_le", sa.DateTime, nullable=False),
        sa.Column("mis_a_jour_le", sa.DateTime, nullable=True),
    )


def downgrade():
    op.drop_table(TABLE)
```

## §4. Routeur FastAPI — `api/app/routers/`

```python
"""Ce que ce routeur sert, à qui, et pourquoi il est à part."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.auth.deps import get_current_user, require_cs_or_admin
from app.database import get_session
from app.models.<domaine> import NouvelleEntite
from app.models.core import Utilisateur
from app.schemas_<domaine> import EntiteCreate, EntiteRead, EntiteUpdate
from app.utils import horloge
from app.utils.recuperer import ou_404

#  Préfixe au pluriel, tag en minuscules à tirets (§8, « Nommage, contrat »).
router = APIRouter(prefix="/nouvelles-entites", tags=["nouvelles-entites"])


@router.get("", response_model=list[EntiteRead])
def lister(session: Session = Depends(get_session), _: Utilisateur = Depends(get_current_user)):
    return session.exec(select(NouvelleEntite).order_by(NouvelleEntite.cree_le.desc())).all()


@router.get("/{entite_id}", response_model=EntiteRead)
def lire(entite_id: int, session: Session = Depends(get_session),
         _: Utilisateur = Depends(get_current_user)):
    return ou_404(session, NouvelleEntite, entite_id, "entité")


@router.post("", response_model=EntiteRead, status_code=201)
def creer(body: EntiteCreate, session: Session = Depends(get_session),
          _: Utilisateur = Depends(require_cs_or_admin)):
    obj = NouvelleEntite(**body.model_dump())
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return obj


@router.patch("/{entite_id}", response_model=EntiteRead)
def modifier(entite_id: int, body: EntiteUpdate, session: Session = Depends(get_session),
             _: Utilisateur = Depends(require_cs_or_admin)):
    obj = ou_404(session, NouvelleEntite, entite_id, "entité")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    obj.mis_a_jour_le = horloge.maintenant()
    session.add(obj)
    session.commit()
    session.refresh(obj)
    return obj
```

## §5. Client API frontend — `front/src/lib/api/<domaine>.ts`

```typescript
export const nouvelleEntite = {
    list: () => api.get<NouvelleEntite[]>('/nouvelles-entites'),
    get: (id: number) => api.get<NouvelleEntite>(`/nouvelles-entites/${id}`),
    create: (body: Partial<NouvelleEntite>) => api.post<NouvelleEntite>('/nouvelles-entites', body),
    update: (id: number, body: Partial<NouvelleEntite>) =>
        api.patch<NouvelleEntite>(`/nouvelles-entites/${id}`, body),
};
```
