"""Les ACCÈS physiques — badges Vigik, télécommandes, et leurs imports.

## Pourquoi ce module (14/09/2026, #779 et #953)

`core.py` portait 1 076 lignes et le plafond de modularité a refusé le champ
« Accès » demandé par #953. C'était le bon refus : ces huit déclarations forment
un **domaine fermé** — l'objet remis à quelqu'un, la table qui l'attribue à
plusieurs copropriétaires, et le staging du classeur Excel qui l'alimente.

C'est le même découpage qu'a subi `routers/acces.py` le 06/09/2026, et pour la
même raison : *un domaine, un module*. On ne découpe pas parce qu'un fichier est
gros, on découpe **quand on y touche**.

⚠️ Ce groupe ne porte **aucun `Relationship` croisé**, et c'est ce qui le rend
extractible : le cycle d'import qui retient `Utilisateur`, `Publication` et
`Ticket` dans `core.py` ne l'atteint pas. Les clés étrangères sont déclarées par
leur nom de table, en chaîne — SQLModel n'a besoin d'aucun import pour cela.

⚠️ Les dix-huit fichiers qui écrivent `from app.models.core import Vigik` ne
changent pas : `core` réexporte ces noms, exactement comme il réexporte déjà
`Lot`, `Batiment` et `Copropriete` depuis `models/copropriete`. Déplacer une
déclaration ne doit pas obliger à relire dix-huit fichiers pour un gain de
rangement.
"""

from app.utils import horloge
from enum import Enum
from typing import Optional

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session as SessionOrm
from sqlmodel import Field, SQLModel
from pydantic import NaiveDatetime


class StatutAcces(str, Enum):
    actif = "actif"
    suspendu = "suspendu"
    perdu = "perdu"


#: La longueur d'un commentaire du conseil sur un badge — quelques phrases, pas un dossier.
COMMENTAIRE_MAX = 1000


class _ObjetAcces(SQLModel):
    """Les champs que partagent `Vigik` et `Telecommande` — écrits UNE fois (#1564).

    Deux tables, un même objet remis à quelqu'un : les deux déclaraient les mêmes
    colonnes, avec le même commentaire de douze lignes. Ce n'est pas une table :
    chaque sous-classe en tire ses propres colonnes.
    """

    code: str = Field(unique=True, index=True)  # référence physique
    lot_id: Optional[int] = Field(default=None, foreign_key="lot.id")
    #: Qui l'a EN MAIN, quand on le sait — jamais qui le porte : ses porteurs
    #: se déduisent du lot (`utils/porteurs_acces`, #1194). Facultatif : un
    #: badge rattaché à un lot sans compte n'est dans la main de personne.
    user_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    #: 🔹 **Le prestataire qui le détient** (demande du 18/12/2026) — le ménage,
    #: l'ascensoriste : ni lot ni compte, une fiche du carnet d'entretien. Exclusif du
    #: lot et de « en main » (`acces_prestataire`) : un badge appartient à un lot OU à
    #: un prestataire. Rien ne s'en déduit — ce qu'il ouvre, le conseil le choisit.
    prestataire_id: Optional[int] = Field(default=None, foreign_key="prestataire.id", index=True)
    #: 🔹 **La personne extérieure qui l'a en main** (demande du 20/12/2026, #3777) —
    #: l'infirmier, le proche, l'artisan venu chez un résident : ni compte ni fiche du
    #: carnet. Le badge reste au LOT ; elle exclut le prestataire, le compte « en main » et
    #: la remise au locataire (`utils/acces_personne_exterieure`). `ON DELETE SET NULL` :
    #: sa fiche s'efface avec la remise, dans n'importe quel ordre du flush.
    personne_exterieure_id: Optional[int] = Field(
        default=None, foreign_key="personne_exterieure.id", index=True, ondelete="SET NULL"
    )
    statut: StatutAcces = StatutAcces.actif
    chez_locataire: bool = False  # True = en possession du locataire
    bail_id: Optional[int] = Field(
        default=None, foreign_key="location_bail.id"
    )  # bail actif lors du transfert
    #: 🔹 **Ce que l'accès OUVRE** — une liste de codes de périmètre au
    #: format JSON, comme `perimetre_cible` partout ailleurs.
    #:
    #: ⚠️ `None` n'est pas « toute la copropriété », c'est *« on ne sait
    #: pas »* : une valeur généreuse par défaut sur un droit d'accès se
    #: lirait comme une décision.
    #:
    #: 📖 Pourquoi un périmètre et non un drapeau, et comment il se déduit :
    #: `app/utils/acces_perimetre.py`. La reprise des données existantes :
    #: migration `0190`. Le raisonnement n'est pas recopié ici — il l'était
    #: quatre fois le jour où ce champ est né (#953).
    perimetre_cible: Optional[str] = Field(default=None)
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #: La dernière modification faite par une PERSONNE — le conseil depuis « Badges &
    #: TC », le porteur depuis « Mes lots & accès » (`acces_gestes.noter_si_modifie`).
    #: `None` = jamais modifié. L'import et la fin d'un bail ne la posent pas.
    modifie_le: Optional[NaiveDatetime] = None
    #: Qui l'a faite (demande du 18/12/2026) : le conseil la lit en infobulle sur la date.
    #: `None` = personne de connu — une modification d'avant cette colonne, ou un compte
    #: supprimé depuis (la purge la délie, `suppression_compte`).
    modifie_par_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    #: 🔹 **Exception décidée par le conseil syndical** (demande du 18/12/2026) : ce que
    #: l'objet ouvre s'écarte EXPRÈS de la règle de la copropriété (les accès fixes
    #: réglés dans Périmètres, les bâtiments des lots). Les accès fixes ne s'y ajoutent
    #: plus d'office (`acces_choix.completer_acces`), et le constat le range parmi les
    #: exceptions au lieu de le signaler (`acces_constats`).
    exception_cs: bool = Field(default=False, sa_column_kwargs={"server_default": "false"})
    #: Ce que le conseil note sur l'objet — le motif d'une exception, une difficulté.
    #: 🔒 Lu par le conseil SEUL (`AccesAdminOut`), jamais par le porteur, jamais dans un
    #: constat ni une ligne de journal : un texte libre parle de personnes.
    commentaire: Optional[str] = None
    #: 🔹 **Ce que le conseil dit à l'OCCUPANT** (demande du 21/12/2026) — l'autre texte,
    #: écrit pour être lu : servi dans « Mes lots & accès » (`AccesPorteur`) aux
    #: copropriétaires du lot et au locataire à qui le badge est remis. Elle parle du
    #: badge, pas de la personne : elle reste quand il change de mains, et le conseil
    #: la corrige. Jamais dans un constat ni une ligne de journal, comme le commentaire.
    note_occupant: Optional[str] = None


#: Les longueurs d'une personne extérieure — une fonction et un nom, pas un dossier.
FONCTION_MAX = 80
NOM_PERSONNE_MAX = 120
TELEPHONE_MAX = 30
COURRIEL_MAX = 254


class PersonneExterieure(SQLModel, table=True):
    """La personne SANS compte qui a un badge du lot en main (#3777, 20/12/2026).

    Une fiche par badge : elle naît à la remise et s'efface à la reprise, ou dès que le
    badge change de mains (`utils/acces_personne_exterieure`). Une table à part, et non
    des colonnes sur `vigik` : ces deux tables se lisent brutes en beaucoup d'endroits
    (imports, bail, exports), où des coordonnées posées dessus fuiraient.

    🔒 Lue par le conseil et par les copropriétaires du lot seulement — jamais par un
    constat, une ligne de journal, une cloche ni une trace sur une affaire.
    """

    __tablename__ = "personne_exterieure"

    id: Optional[int] = Field(default=None, primary_key=True)
    #: Ce qu'elle est pour le résident : « infirmière », « fils », « plombier ».
    fonction: str = Field(max_length=FONCTION_MAX)
    nom: str = Field(max_length=NOM_PERSONNE_MAX)
    telephone: Optional[str] = Field(default=None, max_length=TELEPHONE_MAX)
    courriel: Optional[str] = Field(default=None, max_length=COURRIEL_MAX)
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)


class Vigik(_ObjetAcces, table=True):
    __tablename__ = "vigik"
    id: Optional[int] = Field(default=None, primary_key=True)


class Telecommande(_ObjetAcces, table=True):
    __tablename__ = "telecommande"
    id: Optional[int] = Field(default=None, primary_key=True)


class RemiseAcces(SQLModel, table=True):
    """Un badge remis au locataire d'un bail, ou rendu — QUI l'a fait, et quand (#3934).

    `modifie_par_id` ne garde que le dernier geste (arbitré le 17/12/2026) : le conseil
    remet un Vigik, le copropriétaire inscrit après coup le reprend, et la remise
    disparaissait. Cette table garde chacun : « pour ne pas perdre l'historique ».

    La ligne pend au BADGE (son type, son identifiant, son code relevé au geste) : un
    bail supprimé ou un compte effacé ne l'emporte pas. Le bail n'est qu'un repère.
    `acteur_id` vide : la fin du bail, ou un compte effacé depuis (« Ancien résident »).
    Elle ne s'écrit que par `utils/acces_bail` (`remettre`, `rendre_au_bailleur`).
    """

    __tablename__ = "remise_acces"
    id: Optional[int] = Field(default=None, primary_key=True)
    #: La clé du type (`utils/types_acces`) : « vigik » ou « telecommande ».
    type_acces: str = Field(max_length=20)
    objet_id: int = Field(index=True)
    code: str
    #: Le bail du geste — un repère, sans clé : la trace lui survit.
    bail_id: Optional[int] = Field(default=None, index=True)
    #: « remis » au locataire, ou « rendu » au lot.
    geste: str = Field(max_length=10)
    acteur_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id", index=True)
    le: NaiveDatetime = Field(default_factory=horloge.maintenant)


# ── La garde : un badge qui change de mains délie sa personne extérieure (#3777) ──
#
#  Les règles vivent dans `utils/acces_personne_exterieure` ; la garde vit ICI, avec
#  le modèle, pour valoir sur toute session — l'API, les tâches planifiées, les tests.
#  Sept chemins écrivent le détenteur d'un badge (import, bail, correction du conseil) :
#  aucun n'a à penser à la personne extérieure.


def _a_change(objet, champ: str) -> bool:
    historique = inspect(objet).attrs[champ].history
    return bool(historique.deleted) and historique.added != historique.deleted


def _change_de_mains(objet) -> bool:
    """Le badge est passé à quelqu'un d'autre que sa personne extérieure."""
    return bool(
        objet.user_id
        or objet.chez_locataire
        or objet.prestataire_id
        or not objet.lot_id
        or objet.statut == StatutAcces.perdu
        or _a_change(objet, "lot_id")
    )


def _avant_flush(session, _contexte_flush, _instances) -> None:
    """Efface la fiche d'un badge supprimé, ou passé à quelqu'un d'autre."""
    badges = (Vigik, Telecommande)
    a_effacer = [
        o.personne_exterieure_id
        for o in session.deleted
        if isinstance(o, badges) and o.personne_exterieure_id
    ]
    for o in session.dirty:
        if isinstance(o, badges) and o.personne_exterieure_id and _change_de_mains(o):
            a_effacer.append(o.personne_exterieure_id)
            o.personne_exterieure_id = None
    if not a_effacer:
        return
    with session.no_autoflush:
        for ident in a_effacer:
            personne = session.get(PersonneExterieure, ident)
            if personne is not None and personne not in session.deleted:
                session.delete(personne)


if not event.contains(SessionOrm, "before_flush", _avant_flush):
    event.listen(SessionOrm, "before_flush", _avant_flush)


#  🔴 `UserVigik` et `UserTelecommande` ont été RETIRÉS le 23/09/2026 (#1194) :
#  les porteurs d'un badge se déduisent de son lot (`utils/porteurs_acces`),
#  plus rien ne les écrivait ni ne les lisait. Tables supprimées par 0214.


# ──────────────────────────────────────────────
#  Import télécommandes (staging depuis Excel)
# ──────────────────────────────────────────────


class StatutImport(str, Enum):
    en_attente = "en_attente"  # aucun user matché
    proprietaire_lie = "proprietaire_lie"  # proprio matché, locataire en attente
    resolu = "resolu"  # TC créée, tout lié
    ignore = "ignore"  # admin a choisi d'ignorer cette ligne


class _LigneImportAcces(SQLModel):
    """Résolution, possession et métadonnées d'une ligne de staging — écrites UNE fois.

    `TelecommandeImport` et `VigikImport` redisaient ces champs à l'identique
    (#1564) ; ce qui leur est propre — les colonnes brutes du classeur et le lien
    vers l'objet créé — reste dans chacune.
    """

    # ── Résolution (rempli par l'admin) ──────────────────────────────────
    statut: StatutImport = StatutImport.en_attente

    user_proprietaire_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    user_locataire_id: Optional[int] = Field(default=None, foreign_key="utilisateur.id")
    lot_id: Optional[int] = Field(default=None, foreign_key="lot.id")

    # Possession physique de l'accès
    chez_locataire: bool = False  # en possession du locataire
    refuse_par_locataire: bool = False  # locataire a refusé → reste chez proprio

    # ── Métadonnées ───────────────────────────────────────────────────────
    notes_admin: Optional[str] = None
    importe_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    resolu_le: Optional[NaiveDatetime] = None


class TelecommandeImport(_LigneImportAcces, table=True):
    """Staging des télécommandes importées depuis l'Excel, en attente de résolution
    par l'admin au fur et à mesure des inscriptions des résidents."""

    __tablename__ = "telecommande_import"

    id: Optional[int] = Field(default=None, primary_key=True)

    # ── Données brutes issues de l'Excel ──────────────────────────────────
    nom_proprietaire: str  # colonne A
    nom_locataire: Optional[str] = None  # colonne B — None si vide
    reference: Optional[str] = None  # colonne C — None sur quelques lignes spéciales

    # Lien vers la Telecommande créée lors de la résolution
    telecommande_id: Optional[int] = Field(default=None, foreign_key="telecommande.id")


# ──────────────────────────────────────────────
#  Import vigiks (staging depuis Excel)
# ──────────────────────────────────────────────


class VigikImport(_LigneImportAcces, table=True):
    """Staging des vigiks importés depuis l'Excel, en attente de résolution
    par l'admin au fur et à mesure des inscriptions des résidents."""

    __tablename__ = "vigik_import"

    id: Optional[int] = Field(default=None, primary_key=True)

    # ── Données brutes issues de l'Excel ──────────────────────────────────
    batiment_raw: Optional[str] = None  # col A — numéro de bâtiment
    appartement_raw: Optional[str] = None  # col B — numéro d'appartement
    nom_proprietaire: str  # col C
    nom_locataire: Optional[str] = None  # col D — None si vide
    code: Optional[str] = None  # col E — N° CLÉS

    # Lien vers le Vigik créé lors de la résolution
    vigik_id: Optional[int] = Field(default=None, foreign_key="vigik.id")
