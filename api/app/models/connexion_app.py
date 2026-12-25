"""Le code remis à l'app quand sa connexion passe par le navigateur (#3905).

Le navigateur prouve qui est la personne ; l'app, elle, ouvre la session. Entre les deux
passe un code de soixante secondes, dont le serveur ne garde que l'empreinte. Les règles —
qui l'obtient, ce qui le consomme, ce que ferme un rejeu — vivent dans `auth/remise_app.py`.
"""

from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel


class CodeConnexionApp(SQLModel, table=True):
    """Un code, à usage unique. Servi, il RESTE dix minutes : c'est par lui qu'un second
    passage se reconnaît, et retrouve la session à fermer."""

    __tablename__ = "code_connexion_app"
    id: Optional[int] = Field(default=None, primary_key=True)
    #: L'EMPREINTE du code (`auth/empreinte_jeton`) : le brut ne vit que chez l'app.
    empreinte: str = Field(unique=True, index=True)
    utilisateur_id: int = Field(foreign_key="utilisateur.id", index=True)
    #: Le condensé du secret de l'app (PKCE), relu sur le défi que la passkey a signé.
    condense_app: str
    #: `jwt.empreinte_du_compte` à la remise : un mot de passe changé depuis la dément.
    empreinte_compte: str
    #: La session que l'échange ouvrira, tirée d'avance : un rejeu la désigne.
    session_id: str
    expire_le: NaiveDatetime
    #: `None` tant qu'il n'a pas été présenté.
    servi_le: Optional[NaiveDatetime] = None
