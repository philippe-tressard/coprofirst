"""Une RÉPONSE qui cite le fil d'une affaire s'y verse comme un transfert (#3590).

## Le constat (14/12/2026)

Un membre du conseil répond au fil d'une affaire, l'adresse des affaires en
copie. Sa réponse cite celle d'un copropriétaire (« Le 14 déc. 2026 à 16:58,
X <…> a écrit : »), qui n'avait PAS écrit à l'adresse des affaires. Seul le
texte du membre du conseil entrait au fil : `_sans_citation` retire la
citation, et le message du copropriétaire était perdu pour l'affaire.

## La règle

Le message reçu tient lieu d'en-tête de transfert — son expéditeur, sa date
d'envoi — et le fil se découpe et se verse par la mécanique du transfert
(`courriel_fil`, `courriel_transfert.verser`) : une Suite par message, du plus
ancien au plus récent, rien de doublé, rien de ce que le site a envoyé.

- **Qui** : un membre du conseil (ou un administrateur), comme pour un
  transfert — sa réponse directe, ou un message qu'il CLASSE à la main. Le
  message d'un résident ou du syndic n'apporte que son propre texte : verser
  ce qu'il cite serait écrire au fil au nom d'un autre.
- **Quand** : le message cite au moins un message venu d'ailleurs que du site.
  Ne citer que le courriel du site, c'est le cas ordinaire : la voie
  ordinaire, inchangée.
- **Illisible** (`FilIllisible`) : la voie ordinaire, comme avant.
"""

from __future__ import annotations

from datetime import datetime
from email.utils import parseaddr

from sqlmodel import Session

from app.utils.courriel_authenticite import domaine_de
from app.utils.courriel_decodage import Transfert
from app.utils.courriel_fil import FilIllisible, messages_du_fil


def fil_cite(
    session: Session, expediteur: str, envoye_le: datetime | None, corps: str, objet: str
) -> Transfert | None:
    """Le fil que ce message cite, prêt pour `courriel_transfert.verser` — ou None.

    La date d'envoi (UTC naïf) s'écrit avec son fuseau, « 2026-12-14 15:58:00
    +0000 » : `courriel_fil.date_citee` la relit telle quelle.
    """
    from app.utils.courriel_transfert import domaines_du_site

    if envoye_le is None:
        return None
    fil = Transfert(
        note="",
        de=expediteur or "",
        adresse=parseaddr(expediteur or "")[1].lower(),
        corps=corps,
        date=f"{envoye_le:%Y-%m-%d %H:%M:%S} +0000",
        objet=objet or "",
    )
    try:
        cites = messages_du_fil(fil)[1:]
    except FilIllisible:
        return None
    site = domaines_du_site(session)
    return fil if any(domaine_de(m.adresse) not in site for m in cites) else None


def verser_si_fil_cite(session, ticket, auteur, expediteur, envoye_le, corps, objet, pieces):
    """La réponse DIRECTE d'un membre du conseil qui cite le fil : versée comme un
    transfert. Rend `(décision, motif, affaire)`, ou None pour la voie ordinaire."""
    from app.auth.deps import est_moderateur
    from app.utils.courriel_ingestion import REFUSE
    from app.utils.courriel_transfert import verser

    if auteur is None or not est_moderateur(auteur):
        return None
    fil = fil_cite(session, expediteur, envoye_le, corps, objet)
    if fil is None:
        return None
    issue = verser(session, fil, objet, auteur, ticket, creer=False, pieces=pieces)
    return None if issue[0] == REFUSE else issue


__all__ = ["fil_cite", "verser_si_fil_cite"]
