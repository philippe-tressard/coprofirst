"""Le matériel et les clés de la copropriété : où c'est rangé, qui l'a (#4362, 30/12/2026).

Trois natures dans une table : la CLÉ (un repère, des exemplaires, ce qu'elle ouvre), le
MATÉRIEL (un nom, des photos, un état) et le CONSOMMABLE (ampoules, piles : un stock, #4415).
Les deux premières se prennent, se rendent et se perdent par les mêmes gestes
(`utils/materiel/gestes`). Un consommable ne se rend pas : on en prend, on en remet, et
personne n'en est le détenteur.

Ce que ce n'est PAS :
- un badge Vigik ou une télécommande (`models/acces`), qui appartient à un LOT ;
- la clé remise à un locataire avec son bail (`models/bailleur`, l'objet remis) ;
- un équipement (`models/equipements`), qui est un corps de métier.

🔒 Lu par le conseil et l'administration seuls. Ce qu'une clé ouvre et où elle se range ne
sort ni dans une cloche, ni dans une ligne de journal, ni sur une étiquette.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge

#: Les natures d'un objet commun.
CLE = "cle"
MATERIEL = "materiel"
CONSOMMABLE = "consommable"

LIBELLE_MAX = 120
REPERE_MAX = 20
RANGEMENT_MAX = 200
NOTE_MAX = 1000
#: Un trousseau en vingt exemplaires est déjà une erreur de saisie.
QUANTITE_MAX = 99
#: Un stock se compte à la pièce : une boîte de cent sacs y entre.
STOCK_MAX = 999


class ObjetCommun(SQLModel, table=True):
    """Une clé (et ses exemplaires), un matériel ou un stock de la copropriété."""

    __tablename__ = "objet_commun"

    id: Optional[int] = Field(default=None, primary_key=True)
    #: `CLE`, `MATERIEL` ou `CONSOMMABLE` — immuable après création.
    nature: str = Field(max_length=20)
    #: Ce qui est écrit sur l'étiquette (« C-03 ») : proposé à la création, jamais vide. C'est
    #: le SEUL nom que l'objet prend hors de l'écran du conseil.
    repere: str = Field(max_length=REPERE_MAX, unique=True)
    libelle: str = Field(max_length=LIBELLE_MAX)
    #: Les exemplaires, sortis et perdus compris ; pour un consommable, ce qu'il en reste.
    quantite: int = Field(default=1, sa_column_kwargs={"server_default": "1"})
    #: 🔴 Le seul compte des exemplaires perdus. `DetentionObjet.perdu` dit comment une
    #: détention a fini ; il ne se compte pas.
    perdus: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    #: Ce que la clé ouvre : des codes de périmètre en JSON. `None` = on ne sait pas.
    perimetre_cible: Optional[str] = None
    #: Où l'objet se range, en clair : « local ménage, crochet 3 ».
    rangement: str = Field(max_length=RANGEMENT_MAX)
    #: Le périmètre où se trouve ce rangement : des codes en JSON. `None` = non précisé.
    rangement_perimetre: Optional[str] = None
    en_panne: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    #: Lue par le conseil seul, comme tout le reste de la fiche.
    note: Optional[str] = Field(default=None, max_length=NOTE_MAX)
    #: Colonne de fichiers (`photos.COLONNES_DE_FICHIERS`), lue par `visibility/fichiers`.
    photos_urls: str = Field(default="[]", sa_column_kwargs={"server_default": "[]"})
    #: La dernière fois qu'on l'a eu sous les yeux : un retour, ou « Vu » à la tournée.
    vu_le: Optional[NaiveDatetime] = None
    vu_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    #: 📦 Rangé aux Archives par le conseil (`utils/archivage.REGLES`).
    archive_manuel: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    modifie_le: Optional[NaiveDatetime] = None


class DetentionObjet(SQLModel, table=True):
    """UN exemplaire sorti : qui l'a, depuis quand, jusqu'à quand — puis comment il est revenu.

    Une ligne par exemplaire : trois clés confiées à la même entreprise font trois lignes, et
    chacune se rend d'un appui.

    Le détenteur est UN compte, UN prestataire du carnet, ou une personne extérieure notée
    ici. Aucun des trois après la suppression du compte : l'exemplaire reste sorti, et l'écran
    dit « Ancien résident ». Aucune contrainte ne l'interdit donc.

    🔒 Les coordonnées d'une personne extérieure s'effacent au retour (`gestes._terminer`) ; la
    ligne part selon `materiel/conservation`.
    """

    __tablename__ = "detention_objet"

    id: Optional[int] = Field(default=None, primary_key=True)
    objet_id: int = Field(foreign_key="objet_commun.id", index=True, ondelete="CASCADE")

    detenteur_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    prestataire_id: Optional[int] = Field(default=None, foreign_key="prestataire.id", index=True)
    #: La personne sans compte : sa fonction (« gardien remplaçant ») et son nom.
    fonction: Optional[str] = None
    nom: Optional[str] = None
    telephone: Optional[str] = None
    courriel: Optional[str] = None

    pris_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #: Le jour où l'on s'attend à le revoir. `None` : garde permanente, sans rappel.
    retour_prevu: Optional[date] = None
    #: Le rappel est parti : un seul par date prévue.
    rappele_le: Optional[NaiveDatetime] = None
    #: La fin : rendu, passé à quelqu'un d'autre, ou perdu. `None` = encore dehors.
    rendu_le: Optional[NaiveDatetime] = None
    perdu: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    saisi_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    rendu_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)


__all__ = ["CLE", "CONSOMMABLE", "MATERIEL", "DetentionObjet", "ObjetCommun"]
