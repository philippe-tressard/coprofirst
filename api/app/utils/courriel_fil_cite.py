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
- **Quand** : le message cite au moins un message qui MANQUE à l'affaire, et
  qui ne vient pas du site. Répondre à un message déjà au fil, ou au seul
  courriel du site, c'est le cas ordinaire : la voie ordinaire, inchangée.
- **Illisible** (`FilIllisible`) : la voie ordinaire, comme avant.
"""

from __future__ import annotations

from datetime import datetime
from email.utils import parseaddr

from sqlmodel import Session

from app.utils import horloge
from app.utils.courriel_affaire_du_fil import compte_a_l_adresse
from app.utils.courriel_decodage import Transfert
from app.utils.courriel_fil import FilIllisible, messages_du_fil
from app.utils.destinataires import membre_syndic_a_l_adresse
from app.utils.noms import nom_affiche


def nom_et_adresse(session: Session, expediteur: str) -> tuple[str, str]:
    """(nom affiché, adresse) de l'expéditeur : celui du courriel, sinon celui du
    compte ou de la fiche du syndic à son adresse, sinon l'adresse."""
    nom, adresse = parseaddr(expediteur or "")
    if not nom:
        qui = compte_a_l_adresse(session, adresse) or membre_syndic_a_l_adresse(session, adresse)
        nom = nom_affiche(qui.prenom, qui.nom) if qui else adresse
    return nom, adresse


def fil_cite(
    session: Session,
    ticket,
    expediteur: str,
    envoye_le: datetime | None,
    corps: str,
    objet: str,
) -> Transfert | None:
    """Le fil que ce message cite, prêt pour `courriel_transfert.verser` — ou None,
    la voie ordinaire.

    None quand le message ne cite rien qui MANQUE à `ticket`, assez long pour
    être reconnu (toute l'affaire
    pour une affaire à créer, `ticket` None) : une réponse à un message déjà au
    fil reste une réponse, sans versement ni « transfert versé ». None aussi
    quand le message n'a pas de texte à lui : ses pièces jointes iraient dans la
    Suite d'un message cité.

    La date d'envoi (UTC naïf) s'écrit avec son fuseau, « 2026-12-14 15:58:00
    +0000 » : `courriel_fil.date_citee` la relit telle quelle.
    """
    from app.utils.courriel_fil import texte_normalise
    from app.utils.courriel_meme_message import LONGUEUR_COMPARABLE
    from app.utils.courriel_transfert import _a_verser, _avant_le_site

    if envoye_le is None:
        return None
    nom, adresse = nom_et_adresse(session, expediteur)
    fil = Transfert(
        note="",
        de=f"{nom} <{adresse}>" if adresse else nom,
        adresse=adresse.lower(),
        corps=corps,
        date=f"{envoye_le:%Y-%m-%d %H:%M:%S} +0000",
        objet=objet or "",
    )
    try:
        messages = messages_du_fil(fil)
    except FilIllisible:
        return None
    if not messages[0].texte:
        return None
    cites = [m for m in _avant_le_site(session, messages)[1:] if m.texte]
    manquants = _a_verser(session, ticket, cites)[0] if ticket is not None else cites
    #  Un message court ne se reconnaît pas dans le fil (`deja_au_dossier`) : il passerait
    #  toujours pour manquant, et une simple réponse doublerait le « Nous passons
    #  jeudi » qu'elle cite.
    return (
        fil
        if any(len(texte_normalise(m.texte)) >= LONGUEUR_COMPARABLE for m in manquants)
        else None
    )


def verser_si_fil_cite(session, ticket, auteur, expediteur, envoye_le, corps, objet, pieces):
    """La réponse DIRECTE d'un membre du conseil qui cite le fil : versée comme un
    transfert. Rend `(décision, motif, affaire)`, ou None pour la voie ordinaire."""
    from app.auth.deps import est_moderateur
    from app.utils.courriel_ingestion import REFUSE
    from app.utils.courriel_transfert import verser

    if auteur is None or not est_moderateur(auteur):
        return None
    fil = fil_cite(session, ticket, expediteur, envoye_le, corps, objet)
    if fil is None:
        return None
    issue = verser(session, fil, objet, auteur, ticket, creer=False, pieces=pieces)
    return None if issue[0] == REFUSE else issue


def completer_si_deja_au_fil(
    session, ticket, auteur, suite, pieces, expediteur, envoye_le, syndic=None
):
    """La `suite` d'une réponse directe, ou d'un message classé à la main, que le dossier
    affiche déjà (#3988, #3989) : elle ne s'écrit pas une seconde fois, seules ses pièces
    nouvelles entrent — dans la Suite en place, ou dans une Suite à elles quand c'est la
    description qui l'affiche.
    Rend `(décision, motif, affaire)`, ou None pour la voie ordinaire.

    🔴 16/12/2026 : une réponse du syndic, entrée au fil par le transfert du matin,
    attendait encore d'être classée ; la rattacher l'aurait écrite une seconde fois.
    ⚠️ Le classement comparait depuis le texte BRUT, sans la date ni la ponctuation : une
    relance écrite dans les mêmes mots un autre jour ne s'écrivait pas (#3989).
    """
    from app.utils.courriel_ingestion import ACCEPTE, IGNORE
    from app.utils.courriel_meme_message import empreintes_de, suite_jumelle
    from app.utils.courriel_pieces_jointes import joindre

    jumelle = (
        suite_jumelle(session, ticket, suite.contenu, envoye_le, empreintes_de(suite, expediteur))
        if suite is not None
        else None
    )
    if jumelle is None:
        return None
    en_place = None if jumelle is ticket else jumelle
    avant = (en_place.fichiers_urls, en_place.contenu) if en_place else None
    porteuse = joindre(
        session,
        ticket,
        auteur,
        en_place,
        pieces,
        expediteur=expediteur,
        envoye_le=envoye_le,
        annonces=[],
        syndic=syndic,
    )
    if porteuse is None or (porteuse.fichiers_urls, porteuse.contenu) == avant:
        return IGNORE, "rien de nouveau : ce message est déjà dans le dossier", ticket
    ticket.mis_a_jour_le = horloge.maintenant()
    session.add_all([porteuse, ticket])
    return (
        ACCEPTE,
        "message déjà dans le dossier, non doublé : ses pièces jointes y sont reprises",
        ticket,
    )


__all__ = [
    "completer_si_deja_au_fil",
    "fil_cite",
    "nom_et_adresse",
    "verser_si_fil_cite",
]
