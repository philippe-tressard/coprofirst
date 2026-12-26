"""Les passkeys d'un compte (WebAuthn) et les défis qui les éprouvent (#3775).

Une passkey est une paire de clés que l'appareil de la personne garde : le serveur
n'en connaît que la clé PUBLIQUE, qui ne permet pas de se connecter. Elle s'ajoute au
mot de passe, qui reste toujours accepté ; rien ici n'est obligatoire.

Les règles — domaine (RP ID), défi à usage unique, vérification, sessions fermées au
retrait — vivent dans `auth/passkeys.py` et `auth/passkeys_defis.py`.
"""

from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from app.utils import horloge


class Passkey(SQLModel, table=True):
    """Une passkey enregistrée par la personne, depuis son Profil."""

    __tablename__ = "passkey"
    id: Optional[int] = Field(default=None, primary_key=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", index=True)
    #: L'identifiant que l'appareil donne à la paire de clés (base64url) — c'est par lui
    #: qu'une connexion retrouve le compte, sans qu'aucune adresse ne soit saisie.
    identifiant: str = Field(unique=True, index=True)
    #: La clé PUBLIQUE (COSE, base64url). Publique : elle vérifie une signature, elle
    #: n'en produit pas — ni empreinte ni chiffrement n'y ajouteraient rien.
    cle_publique: str
    #: Le compteur de signatures rendu par l'appareil ; 0 pour une passkey synchronisée,
    #: qui n'en tient pas. Un compteur qui recule dit une clé clonée.
    compteur: int = 0
    #: « iPhone », « Clé du bureau » — choisi par la personne, pour reconnaître laquelle retirer.
    nom: str
    cree_le: NaiveDatetime = Field(default_factory=horloge.maintenant)
    #: La dernière connexion par cette passkey — `None` tant qu'elle n'a pas servi.
    utilisee_le: Optional[NaiveDatetime] = None


class DefiPasskey(SQLModel, table=True):
    """Un défi tiré pour UNE cérémonie — enregistrement ou connexion —, à usage unique.

    Ce n'est pas un secret (le navigateur le reçoit en clair, et seule la clé privée de
    l'appareil sait le signer) : il se garde tel quel. Il se supprime en étant servi,
    et les défis échus partent à chaque tirage (`auth/passkeys_defis.py`).
    """

    __tablename__ = "defi_passkey"
    id: Optional[int] = Field(default=None, primary_key=True)
    defi: str = Field(unique=True, index=True)
    #: `enregistrement`, `connexion` ou `connexion_app` (`auth/passkeys_defis.USAGES`) : un
    #: défi tiré pour l'un ne vaut pas pour l'autre.
    usage: str
    #: Le condensé du secret de l'app qui se connecte par le navigateur (#3905) : la passkey
    #: signe ainsi SA demande. `None` pour les autres usages.
    condense_app: Optional[str] = None
    #: Le compte qui enregistre ; `None` pour une connexion, où il n'est pas encore connu.
    #: Sans clé étrangère, exprès : un défi vit cinq minutes et part de lui-même — il ne
    #: doit ni retenir un compte qu'on efface, ni se ranger parmi ses contenus.
    utilisateur_id: Optional[int] = None
    expire_le: NaiveDatetime
