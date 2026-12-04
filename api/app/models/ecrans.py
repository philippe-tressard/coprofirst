"""La TV d'un compte (#3182), appairée par RFC 8628 — et l'écran de hall (#2770), coupé (#3183).

- `AppairageEcran` : une demande d'appairage en cours (RFC 8628, *device authorization
  grant*). La TV la crée sans être authentifiée ; la personne la CONFIRME depuis son profil
  en saisissant le code court ; la TV échange alors son code d'appareil contre son jeton,
  et la demande disparaît. Les deux codes se gardent par leur empreinte.
- `Television` : la TV d'une PERSONNE (#3182) — elle lit ce que son compte voit, en lecture
  seule (`jetons_appareil.PORTEES["tv"]`). Elle part avec son compte
  (`suppression_compte.CONTENUS_PERSONNELS`).
- `Ecran` : l'écran de hall d'avant (#2770), appairé par le conseil, sans personne
  derrière lui. COUPÉ par #3183 : ses lignes sont gardées, archivées (`coupe_le`), et son
  jeton ne trouve plus de portée. La table se retirera dans un second temps
  (`CONTRACTIONS`), avec `AppairageEcran.perimetre` : #3271.

Les règles — portée, échéance, révocation — vivent dans `auth/jetons_appareil.py` (le
mécanisme commun aux montres et aux TV) et `auth/appairage_ecran.py` (l'appairage). Une TV
ne porte que l'identifiant de son compte et le nom que la personne lui a donné.

Aucune `Relationship` : les liens se déclarent par nom de table.
"""

from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


class Ecran(SQLModel, table=True):
    __tablename__ = "ecran"
    id: Optional[int] = Field(default=None, primary_key=True)
    #  « Hall bât. 2 » — choisi par le conseil à l'appairage.
    nom: str
    #  UN code de l'arbre des périmètres : l'écran montre les affiches qui le couvrent.
    perimetre: str
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #  L'empreinte du jeton d'écran (`auth/empreinte_jeton`) — le brut ne vit que sur l'écran.
    empreinte: str = Field(unique=True)
    #  Glissante tant que l'écran était servi : chaque lecture la repoussait (#2770).
    expire_le: NaiveDatetime
    #  La dernière lecture des affiches par l'écran — `None` tant qu'il n'a rien lu.
    vu_le: Optional[NaiveDatetime] = None
    #  L'écran de hall est COUPÉ (#3183) : sa ligne est gardée, archivée à cette date ; son
    #  jeton ne trouve plus de portée. `None` pour une ligne d'avant la coupure.
    coupe_le: Optional[NaiveDatetime] = None


class AppairageEcran(SQLModel, table=True):
    __tablename__ = "appairage_ecran"
    id: Optional[int] = Field(default=None, primary_key=True)
    #  Le code d'appareil (secret, long) que l'écran garde pour interroger.
    empreinte_code_appareil: str = Field(unique=True)
    #  Le code court affiché à l'écran, que le conseil saisit sur le site.
    empreinte_code_court: str = Field(unique=True)
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    expire_le: NaiveDatetime
    #  L'intervalle imposé entre deux interrogations, en secondes ; il grandit à chaque
    #  interrogation trop pressée (RFC 8628 §3.5, `slow_down`).
    intervalle: int = 5
    interroge_le: Optional[NaiveDatetime] = None
    #  Posés à la confirmation : ce que deviendra la TV (`utilisateur_id`, depuis son profil,
    #  #3182). `perimetre` ne servait qu'à l'écran de hall, coupé (#3183) : plus écrit.
    nom: Optional[str] = None
    perimetre: Optional[str] = None
    confirme_le: Optional[NaiveDatetime] = None
    #  Facultatif : un compte supprimé le délie, et la demande ne rend plus rien.
    utilisateur_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")


class Television(SQLModel, table=True):
    """La TV d'une personne (#3182) : lit ce que son compte voit, sans rien écrire."""

    __tablename__ = "television"
    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", index=True)
    #  « Salon » — choisi par la personne à l'appairage.
    nom: str
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #  L'empreinte du jeton (`auth/empreinte_jeton`) — le brut ne vit que sur la TV.
    empreinte: str = Field(unique=True)
    #  Glissante : chaque lecture la repousse (`jetons_appareil.PORTEES["tv"]`).
    expire_le: NaiveDatetime
    #  La dernière lecture par la TV — `None` tant qu'elle n'a rien lu.
    vu_le: Optional[NaiveDatetime] = None
