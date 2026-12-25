"""Les identités externes d'un compte (Google, Apple) et leurs tentatives (#3775).

Un compte peut s'ouvrir par un fournisseur que la personne connaît déjà. Le serveur n'en
garde que le SUJET — l'identifiant opaque que le fournisseur donne à cette personne —,
jamais son adresse, son nom ni un jeton : rien qui serve à lire quoi que ce soit chez lui.

Les règles — qui lie quoi, quand une connexion s'ouvre, ce que ferme un retrait — vivent
dans `auth/identites_externes.py` ; le protocole, dans `auth/oidc.py`.
"""

from typing import Optional

from pydantic import NaiveDatetime
from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from app.utils import horloge


class IdentiteExterne(SQLModel, table=True):
    """Le lien d'un compte à une identité Google ou Apple, posé par un geste de la personne.

    Le triplet (fournisseur, sujet, compte) suffit : un fournisseur d'identité mis plus tard
    devant l'application reprendrait les comptes sans rien redemander à personne.
    """

    __tablename__ = "identite_externe"
    __table_args__ = (
        UniqueConstraint("fournisseur", "sujet", name="uq_identite_externe_sujet"),
        UniqueConstraint("utilisateur_id", "fournisseur", name="uq_identite_externe_compte"),
    )
    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", index=True)
    #: `google` ou `apple` (`auth/oidc.CODES`).
    fournisseur: str
    #: Le `sub` du jeton d'identité : stable pour la personne, opaque, propre à l'éditeur.
    sujet: str
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #: La dernière connexion par elle — `None` tant qu'elle n'a pas servi.
    utilisee_le: Optional[NaiveDatetime] = None


class TentativeExterne(SQLModel, table=True):
    """Un aller-retour chez un fournisseur, à usage unique — ou l'inscription qu'il ouvre.

    Servie, elle est supprimée ; échue, elle part au tirage suivant (`auth/identites_externes`).
    """

    __tablename__ = "tentative_externe"
    id: Optional[int] = Field(default=None, primary_key=True)
    #: L'EMPREINTE du `state` (ou du jeton d'inscription) : le brut ne vit que dans l'adresse.
    demande: str = Field(unique=True, index=True)
    #: `connexion`, `liaison` ou `inscription` : une tentative ne vaut que pour son usage.
    usage: str
    fournisseur: str
    #: L'empreinte du secret que garde l'onglet qui a commencé : un retour ouvert dans un
    #: autre navigateur n'aboutit pas.
    navigateur: str
    #: Le vérificateur PKCE et le `nonce` attendu — vides pour une inscription.
    verificateur: str = ""
    nonce: str = ""
    #: Le sujet PROUVÉ par le fournisseur, pour une inscription à terminer.
    sujet: Optional[str] = None
    #: Le compte qui lie. Sans clé étrangère, comme `defi_passkey` : la ligne vit quelques
    #: minutes et ne doit pas retenir un compte qu'on efface.
    utilisateur_id: Optional[int] = None
    expire_le: NaiveDatetime
