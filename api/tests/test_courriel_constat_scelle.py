"""Le constat scellé par le serveur de réception : lu selon sa grammaire, tenu à nos règles (#4234).

La redirection abîme la signature d'une partie des réponses ; le serveur scelle alors ce qu'il
avait constaté à l'arrivée (`courriel_authenticite`). Trois choses se vérifient ici :

1. **la grammaire** — un point-virgule entre guillemets ou en commentaire est du texte ;
2. **les règles** — la signature citée est dans le message, et couvre ce que nous exigeons
   d'une signature lue directement ;
3. **les trois parcours qui comptent** — la réponse du syndic, celle d'un signataire délégué,
   le fil transféré par le conseil — passent, de la boîte au dossier.
"""

from __future__ import annotations

from email.utils import format_datetime
from itertools import count

import pytest
from sqlmodel import select

from app.models.core import ConfigSite, TicketEvolution
from app.utils import horloge
from app.utils.courriel_constat import resultats_dkim
from app.utils.courriel_authenticite import (
    MOTIFS_ECART,
    _signatures_constatees,
    verifier_expediteur,
)
from app.utils.courriel_delegation import CLE_DELEGATIONS
from app.utils.courriel_ingestion import ACCEPTE
from tests.aides_courriel import (  # noqa: F401 — des fixtures
    _affaires,
    _evolutions,
    _fil,
    dns_du_site,
    imap_actif,
    monde,
    relever,
    scene,
)
from tests.aides_dkim import (  # noqa: F401 — `cle` est une fixture
    CONSTAT_OVH,
    cle,
    dns_redirection,
    rediriger,
    signer,
)

SYNDIC = "gestion@syndic.test"
#: La ligne qui commence par un point est celle que la redirection abîme.
CORPS = "Nous intervenons jeudi.\r\n.test\r\n"
PASSE = "dkim=pass header.d=syndic.test"


def _message(de: str = SYNDIC, sujet: str = "Re: dossier", corps: str = CORPS) -> bytes:
    return (
        f"From: {de}\r\nTo: affaire@5hostachy.fr\r\nSubject: {sujet}\r\n"
        f"Date: {format_datetime(horloge.maintenant())}\r\nMessage-ID: <essai@exemple.test>\r\n"
        'Content-Type: text/plain; charset="utf-8"\r\nContent-Transfer-Encoding: 8bit\r\n'
        f"\r\n{corps}"
    ).encode()


def _verdict(brut: bytes, cle, constat: str = CONSTAT_OVH, **options):
    return verifier_expediteur(
        rediriger(brut, cle, constat=constat), dnsfunc=dns_redirection(cle, **options)
    )


def _debut(brut: bytes) -> str:
    """Le début de la première signature du message, tel que `header.b` le cite."""
    return brut.split(b" b=", 1)[1][:8].decode()


def _signee(message: bytes, pem: bytes, barre: bool, **options) -> bytes:
    """`message` signé, le début de sa signature portant un « / », ou aucun.

    Le scelleur met alors la valeur entre guillemets. Le cas se CHOISIT ici, en changeant
    l'identité déclarée (`i=`) : aucun essai ne dépend de la clé tirée.
    """
    signes = (
        signer(message, "syndic.test", pem, identity=f"@s{n}.syndic.test".encode(), **options)
        for n in count()
    )
    return next(brut for brut in signes if ("/" in _debut(brut)) is barre)


def _constat_reel(brut: bytes, domaine: str = "syndic.test") -> str:
    """Ce qu'OVH scelle pour CE message : la forme relevée en production, au nom de son
    signataire et citant le début de sa signature."""
    return CONSTAT_OVH.replace("VCjE1XXA", _debut(brut)).replace(
        "header.d=syndic.test header.i=@syndic.test", f"header.d={domaine} header.i=@{domaine}"
    )


# ── 1. La grammaire ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "constat, attendu",
    [
        (CONSTAT_OVH, [(True, "syndic.test", "VCjE1XXA")]),
        (PASSE, [(True, "syndic.test", "")]),
        ("DKIM = Pass header.d = Syndic.test.", [(True, "syndic.test", "")]),
        ("dkim=pass (clé; 2048 bits) header.d=syndic.test", [(True, "syndic.test", "")]),
        ('dkim=pass reason="bonne; signature" header.d=syndic.test', [(True, "syndic.test", "")]),
        ("dkim=fail header.d=syndic.test", [(False, "syndic.test", "")]),
        #  Du texte, pas un résultat.
        (f'spf=pass smtp.mailfrom="a; {PASSE} b"@autre.test', []),
        (f'spf=pass smtp.mailfrom="a\\"; {PASSE}; b"@autre.test', []),
        (f"spf=pass (a; {PASSE}) smtp.helo=autre.test", []),
        #  Illisible : ni l'un ni l'autre ne se referme.
        (f'{PASSE}; spf=pass smtp.mailfrom="a', []),
        (f"{PASSE}; spf=pass (a", []),
        #  Deux domaines pour un résultat : on ne sait pas duquel il parle.
        ("dkim=pass header.d=autre.test header.d=syndic.test", []),
        ("dkim=pass x-header.d=syndic.test", []),
        #  Une valeur qui porte un « / » se cite (RFC 8601 §2.2) ; sans guillemets, elle se lit.
        (f'{PASSE} header.b="KWz/6RUt"', [(True, "syndic.test", "KWz/6RUt")]),
        (f"{PASSE} header.b=KWz/6RUt", [(True, "syndic.test", "KWz/6RUt")]),
        ('dkim=pass header.d="Syndic.test"', [(True, "syndic.test", "")]),
        #  Une valeur citée qui n'en est pas une ne désigne rien.
        (f'{PASSE} header.b="KWz/6RUt; {PASSE}"', [(True, "syndic.test", "")]),
        (f'dkim=pass header.d="a; {PASSE}"', []),
        ('dkim=pass header.d="autre.test" header.d=syndic.test', []),
        ('dkim=pass header.d="a b" header.d=syndic.test', []),
    ],
)
def test_le_constat_se_lit_selon_sa_grammaire(constat, attendu):
    assert resultats_dkim(constat) == attendu


# ── 2. Les règles ─────────────────────────────────────────────────────────────


def test_un_texte_cite_ne_vaut_pas_un_resultat(cle):
    brut = signer(_message(), "autre.test", cle[0])
    constat = f'dkim=pass header.d=autre.test; spf=pass smtp.mailfrom="a; {PASSE} b"@autre.test'
    assert not _verdict(brut, cle, constat).ok


def test_la_signature_citee_est_dans_le_message(cle):
    assert not _verdict(_message(), cle, PASSE).ok
    assert not _verdict(signer(_message(), "autre.test", cle[0]), cle, PASSE).ok
    assert _verdict(signer(_message(), "syndic.test", cle[0]), cle, PASSE).ok


def test_plus_de_resultats_que_de_signatures_ne_prouvent_rien(cle):
    brut = signer(_message(), "syndic.test", cle[0])
    assert not _verdict(brut, cle, f"{PASSE}; dkim=fail header.d=syndic.test").ok


@pytest.mark.parametrize(
    "ecart, options",
    [("partielle", {"length": True}), ("algorithme", {"signature_algorithm": b"rsa-sha1"})],
)
def test_une_signature_constatee_tient_les_memes_regles_qu_une_signature_lue(ecart, options, cle):
    brut = signer(_message(), "syndic.test", cle[0], **options)
    verdict = _verdict(brut, cle)
    assert (verdict.ok, verdict.motif) == (False, MOTIFS_ECART[ecart])


@pytest.mark.parametrize("barre", [True, False], ids=["début cité", "début nu"])
def test_le_debut_de_signature_dit_laquelle_a_ete_constatee(barre, cle):
    """Deux signatures du domaine : seule compte celle que le constat désigne."""
    faible = _signee(_message(), cle[0], barre, length=True)
    deux = _signee(faible, cle[0], barre)

    un_echec = "dkim=fail header.d=syndic.test"
    assert _verdict(deux, cle, f"{PASSE} header.b={_debut(deux)}; {un_echec}").ok
    assert not _verdict(deux, cle, f"{PASSE} header.b={_debut(faible)}; {un_echec}").ok
    #  Rien ne dit laquelle : toutes doivent tenir.
    assert not _verdict(deux, cle, f"{PASSE}; {un_echec}").ok


@pytest.mark.parametrize("barre", [True, False], ids=["début cité", "début nu"])
def test_une_signature_illisible_ne_se_confond_pas_avec_la_bonne(barre, cle):
    bonne = _signee(_message(), cle[0], barre)
    brut = b"DKIM-Signature: v=1; v=1; d=syndic.test\r\n" + bonne
    assert _verdict(brut, cle, f"{PASSE} header.b={_debut(bonne)}").ok
    assert not _verdict(brut, cle, PASSE).ok


@pytest.mark.parametrize("citer", ['"{}"', "{}"], ids=["cité", "nu"])
@pytest.mark.parametrize("debut, ecart", [("KWz/6RUt", None), ("Ab/c12+x", "partielle")])
def test_un_debut_fixe_designe_sa_signature(citer, debut, ecart):
    """Aucune clé ici : deux signatures écrites, l'une complète, l'autre bornée (`l=`)."""
    commun = b"v=1; a=rsa-sha256; d=syndic.test; h=from:subject; "
    entetes = [
        (b"DKIM-Signature", commun + b"b=KWz/6RUt0123"),
        (b"DKIM-Signature", commun + b"l=12; b=Ab/c12+x0123"),
    ]
    constat = f"{PASSE} header.b={citer.format(debut)}; dkim=fail header.d=syndic.test"
    assert _signatures_constatees(entetes, constat) == [("syndic.test", ecart)]


# ── 3. Les trois parcours, de la boîte au dossier ─────────────────────────────
#
# Avec le constat tel qu'il arrive en production : il cite le début de la signature reçue.


def test_le_constat_reel_designe_la_signature_du_message(cle):
    brut = signer(_message(), "syndic.test", cle[0])
    assert resultats_dkim(_constat_reel(brut)) == [(True, "syndic.test", _debut(brut))]
    assert _debut(brut) != "VCjE1XXA"


def test_la_reponse_du_syndic_redirigee_entre_au_dossier(scene, relever, cle, monkeypatch):
    session, ticket, syndic, _cs = scene
    brut = signer(
        _message(syndic.email, f"Re: Affaire #{ticket.numero} - Porte"), "syndic.test", cle[0]
    )
    dns_du_site(monkeypatch, dns_redirection(cle))
    ligne = relever(rediriger(brut, cle, constat=_constat_reel(brut)))
    assert ligne.decision == ACCEPTE, ligne.motif
    #  La ligne que le conseil lit dans Courriels, mot pour mot.
    assert ligne.motif == (
        "ajouté au fil du dossier — signé par syndic.test, "
        "constaté par mail.ovh.net avant la redirection"
    )
    assert "Nous intervenons jeudi." in _evolutions(session, ticket)[-1].contenu


@pytest.mark.parametrize("delegue", [True, False])
def test_la_reponse_d_un_signataire_delegue_redirigee(delegue, scene, relever, cle, monkeypatch):
    session, ticket, syndic, _cs = scene
    signataire = "cabinet.hebergeur.test"
    if delegue:
        session.merge(ConfigSite(cle=CLE_DELEGATIONS, valeur=f"syndic.test = {signataire}"))
        session.commit()
    brut = signer(
        _message(syndic.email, f"Re: Affaire #{ticket.numero} - Porte"), signataire, cle[0]
    )
    dns_du_site(monkeypatch, dns_redirection(cle, signataire=signataire))
    try:
        ligne = relever(rediriger(brut, cle, constat=_constat_reel(brut, signataire)))
    finally:
        if delegue:
            session.delete(session.get(ConfigSite, CLE_DELEGATIONS))
            session.commit()
    assert (ligne.decision == ACCEPTE) is delegue, ligne.motif
    assert len(_evolutions(session, ticket)) == int(delegue)


def test_un_fil_transfere_par_le_conseil_redirige_ouvre_son_dossier(
    monde, relever, cle, monkeypatch
):
    session, _ticket, syndic, cs, objet = monde
    domaine = cs.email.rpartition("@")[2]
    corps = _fil(syndic.email, objet).replace("\n", "\r\n") + ".\r\n.fin\r\n"
    brut = signer(_message(cs.email, f"TR: RE: {objet}", corps), domaine, cle[0])
    dns_du_site(monkeypatch, dns_redirection(cle, signataire=domaine))
    ligne = relever(rediriger(brut, cle, constat=_constat_reel(brut, domaine)))
    assert ligne.decision == ACCEPTE, ligne.motif
    [affaire] = _affaires(session, objet)
    assert session.exec(
        select(TicketEvolution).where(TicketEvolution.ticket_id == affaire.id)
    ).all()
