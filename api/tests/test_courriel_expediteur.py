"""L'expéditeur d'un courriel reçu : une adresse, lue une fois (`utils/courriel_expediteur`).

Le vérificateur d'authenticité le lit sur l'en-tête brut et le rend avec son verdict ; la
relève, les transferts, le journal et le classement emploient cette valeur-là. Les messages
de ce fichier sont signés pour de bon (`aides_dkim`) ; les adresses sont fictives.
"""

from __future__ import annotations

import ast
import random
import re
import time
from email.header import Header
from email.utils import format_datetime, parseaddr

import dkim
import pytest
from sqlmodel import select

from app.models.courriel import CourrielReleve
from app.utils import courriel_authenticite, courriel_boite, horloge
from app.utils import courriel_expediteur as ce
from app.utils.courriel_authenticite import NON_VERIFIE, Authenticite, verifier_expediteur
from app.utils.courriel_ingestion import REFUSE, examiner
from app.utils.courriel_transfert import compte_a_l_adresse
from tests.aides_courriel import (  # noqa: F401 — `imap_actif` et `scene` sont des fixtures
    _evolutions,
    _notifs,
    imap_actif,
    scene,
)
from tests.aides_dkim import cle  # noqa: F401 — fixture
from tests.aides_sources import modules_app

SYNDIC = "gestion@syndic.test"
TIERS = "tiers@ailleurs.test"


def _encode(nom: str, charset: str = "utf-8") -> str:
    return Header(nom, charset).encode()


def _message(*expediteurs: str, sujet: str = "Re: dossier", champ: str = "From") -> bytes:
    lignes = "".join(f"{champ}: {de}\r\n" for de in expediteurs)
    return (
        f"{lignes}To: affaire@exemple.test\r\nSubject: {sujet}\r\n"
        f"Date: {format_datetime(horloge.maintenant())}\r\nMessage-ID: <essai@exemple.test>\r\n"
        "\r\nNous intervenons jeudi.\r\n"
    ).encode()


def _signe(message: bytes, cle, domaine: str) -> tuple[bytes, object]:
    """Le message signé par `domaine`, et le DNS qui publie sa clé."""
    nom = f"s1._domainkey.{domaine}.".encode()
    signe = dkim.sign(message, b"s1", domaine.encode(), cle[0]) + message
    return signe, lambda n, timeout=5: cle[1] if n == nom else None


# ── 1. Les formes courantes se lisent ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("en_tete", "attendu"),
    [
        (SYNDIC, SYNDIC),
        (f"<{SYNDIC}>", SYNDIC),
        (f"Gestion Syndic <{SYNDIC}>", f"Gestion Syndic <{SYNDIC}>"),
        (f'"Gestion Syndic" <{SYNDIC}>', f"Gestion Syndic <{SYNDIC}>"),
        (f'"Lambert, Élise" <{SYNDIC}>', f'"Lambert, Élise" <{SYNDIC}>'),
        (f"Élise Lambert <{SYNDIC}>", f"Élise Lambert <{SYNDIC}>"),
        (f"{_encode('Élise Lambert')} <{SYNDIC}>", f"Élise Lambert <{SYNDIC}>"),
        (f"{_encode('Élise Lambert', 'iso-8859-1')} <{SYNDIC}>", f"Élise Lambert <{SYNDIC}>"),
        #  Mail pour Windows encode le nom entre guillemets.
        (f'"{_encode("Élise Lambert")}" <{SYNDIC}>', f"Élise Lambert <{SYNDIC}>"),
        #  La virgule d'un nom ENCODÉ ne sépare pas deux personnes.
        (f"{_encode('Lambert, Élise')} <{SYNDIC}>", f'"Lambert, Élise" <{SYNDIC}>'),
        (f"{SYNDIC} (Gestion Syndic)", f"Gestion Syndic <{SYNDIC}>"),
        (f"Gestion (agence nord) <{SYNDIC}>", f"Gestion <{SYNDIC}>"),
        #  Le nom affiché répète l'adresse.
        (f"{SYNDIC} <{SYNDIC}>", f'"{SYNDIC}" <{SYNDIC}>'),
        (f'"{SYNDIC}" <{SYNDIC}>', f'"{SYNDIC}" <{SYNDIC}>'),
        (f"'{SYNDIC}' <{SYNDIC}>", f"\"'{SYNDIC}'\" <{SYNDIC}>"),
        #  Un mot encodé qui laisse passer un « @ » : c'est du nom.
        (f"=?utf-8?q?agence@nord?= <{SYNDIC}>", f'"agence@nord" <{SYNDIC}>'),
        ("Gestion\r\n Syndic\r\n\t<" + SYNDIC + ">", f"Gestion Syndic <{SYNDIC}>"),
        ("G <Gestion.Nord+essai@Syndic.TEST>", "G <Gestion.Nord+essai@Syndic.TEST>"),
        #  Un ancien client coupe le nom d'une virgule sans guillemets : une seule adresse.
        (f"Lambert, Elise <{SYNDIC}>", f'"Lambert, Elise" <{SYNDIC}>'),
    ],
)
def test_une_forme_courante_se_lit(en_tete, attendu):
    assert ce.lire_expediteur(_message(en_tete)) == attendu


# ── 2. L'adresse est celle de la structure, jamais celle d'un nom ─────────────


@pytest.mark.parametrize(
    "en_tete",
    [
        f"{_encode(f'Gestion <{SYNDIC}>')} <{TIERS}>",
        f"{_encode(f'<{SYNDIC}>, é')} <{TIERS}>",
        f"{_encode(f'{SYNDIC},é')} <{TIERS}>",
        f'"Gestion <{SYNDIC}>" <{TIERS}>',
        f'"\\"Gestion\\" <{SYNDIC}>," <{TIERS}>',
        f"(<{SYNDIC}>) <{TIERS}>",
        f"{TIERS} (<{SYNDIC}>)",
        f"=?utf-8?q?{SYNDIC},?= <{TIERS}>",
    ],
)
def test_un_nom_affiche_ne_donne_jamais_l_adresse(cle, en_tete):
    brut, dns = _signe(_message(en_tete), cle, "ailleurs.test")
    verdict = verifier_expediteur(brut, dnsfunc=dns)
    assert verdict.ok, "signé par le domaine de sa seule adresse"
    assert parseaddr(verdict.expediteur)[1] == TIERS
    assert courriel_authenticite.domaine_de(verdict.expediteur) == "ailleurs.test"


@pytest.mark.parametrize(
    ("message", "motif"),
    [
        (_message(SYNDIC, TIERS), ce.PLUSIEURS),
        (_message(TIERS, SYNDIC), ce.PLUSIEURS),
        (_message(SYNDIC, SYNDIC), ce.PLUSIEURS),
        (b"FROM: " + TIERS.encode() + b"\r\n" + _message(SYNDIC), ce.PLUSIEURS),
        (_message(TIERS, sujet=f"Re\rFrom: {SYNDIC}"), ce.PLUSIEURS),
        (_message(f"{SYNDIC}, {TIERS}"), ce.PLUSIEURS),
        (_message(f"A <{SYNDIC}>, B <{TIERS}>"), ce.PLUSIEURS),
        (_message(f"{SYNDIC} <{TIERS}>"), ce.PLUSIEURS),
        (_message(f"<{TIERS}> {SYNDIC}"), ce.PLUSIEURS),
        (_message(), ce.ABSENT),
        (_message(""), ce.ILLISIBLE),
        (_message("Gestion Syndic"), ce.ILLISIBLE),
        (_message(f'"Gestion <{SYNDIC}>'), ce.ILLISIBLE),
        (_message(f"{_encode('gestion@é')}@syndic.test"), ce.ILLISIBLE),
        (_message(f"<{_encode('é')}@syndic.test>"), ce.ILLISIBLE),
        (_message(f"=?utf-8?q?{SYNDIC}?="), ce.ILLISIBLE),
        (_message(f"<@ailleurs.test:{SYNDIC}>"), ce.ILLISIBLE),
        (b" suite sans en-tete\r\n" + _message(SYNDIC), ce.ILLISIBLE),
        (_message("x" * 3_000 + f" <{SYNDIC}>"), ce.ILLISIBLE),
    ],
)
def test_un_message_qui_ne_designe_pas_une_personne_est_refuse_en_le_disant(cle, message, motif):
    for domaine in ("syndic.test", "ailleurs.test"):
        try:
            brut, dns = _signe(message, cle, domaine)
        except (dkim.DKIMException, IndexError):  # rien à signer : le message brut suffit
            brut, dns = message, lambda *_a, **_k: None
        assert verifier_expediteur(brut, dnsfunc=dns) == (False, motif, ce.EXPEDITEUR_INCONNU)


# ── 3. La forme rendue se relit à l'identique, partout ────────────────────────


@pytest.mark.parametrize(
    "nom",
    ["Élise", 'A "B" C', "A\\", "A, B", "a@b.test", "<a@b.test>", "x" * 400, "\u202eA\x00B", "="],
)
def test_la_forme_rendue_garde_la_meme_adresse(nom):
    longue = "a" * 60 + "@" + "b" * 60 + "." + "c" * 60 + ".syndic.test"
    for adresse in (SYNDIC, longue):
        rendu = ce.expediteur_de(f"{_encode(nom)} <{adresse}>") if nom.isprintable() else None
        rendu = rendu or ce._forme(nom, adresse)
        assert parseaddr(rendu)[1] == adresse
        assert len(rendu) <= ce.LONGUEUR_MAX and rendu.isprintable()


def test_l_expediteur_inconnu_ne_designe_aucun_compte(scene):
    session, *_ = scene
    assert parseaddr(ce.EXPEDITEUR_INCONNU) == ("", "")
    assert compte_a_l_adresse(session, ce.EXPEDITEUR_INCONNU) is None
    verdict = examiner({"To": "x@exemple.test", "In-Reply-To": "<a@exemple.test>"})
    assert (verdict.decision, verdict.expediteur) == (REFUSE, NON_VERIFIE.expediteur)


def test_un_en_tete_quelconque_rend_une_adresse_ou_un_refus():
    """Jamais une autre exception : la relève laisserait le message non lu et le reprendrait."""
    tirage = random.Random(4236)
    morceaux = ['"', "\\", "(", ")", "<", ">", ",", " ", SYNDIC, TIERS, "=?utf-8?b?", "=?x?q?=C3?="]
    morceaux += ["?=", "=?utf-16?b?AAA=?=", "\r\n", "\r\n ", "\r", "\x00", "é", "From: ", "'", "."]
    for _ in range(3_000):
        valeur = "".join(tirage.choices(morceaux, k=tirage.randint(0, 12)))
        for brut in (_message(valeur), valeur.encode()):
            try:
                assert parseaddr(ce.lire_expediteur(brut))[1].endswith((SYNDIC, TIERS)), valeur
            except ce.ExpediteurIllisible:
                pass


def test_la_lecture_reste_immediate():
    for motif in ('"\\', "(", '"', "a@", "a.", "=?", "<", " ,"):
        debut = time.process_time()
        with pytest.raises(ce.ExpediteurIllisible):
            ce.lire_expediteur(_message(motif * 40_000))
        with pytest.raises(ce.ExpediteurIllisible):
            ce.lire_expediteur(_message(motif * (1_900 // len(motif))))
        assert time.process_time() - debut < 1


# ── 4. De la boîte au journal ─────────────────────────────────────────────────


@pytest.fixture()
def relever(scene, imap_actif, monkeypatch):
    """Relève une boîte d'un seul message ; rend la ligne du journal."""
    session, *_ = scene
    avant = set(session.exec(select(CourrielReleve.id)).all())

    def geste(brut: bytes) -> CourrielReleve:
        class _Boite:
            def __getattr__(self, _nom):
                return lambda *_a, **_k: ("OK", [b"1"])

            def fetch(self, *_a):
                return ("OK", [(b"1", brut)])

        monkeypatch.setattr(courriel_boite.imaplib, "IMAP4_SSL", lambda *_a, **_k: _Boite())
        courriel_boite.relever()
        session.expire_all()
        [ligne] = [r for r in session.exec(select(CourrielReleve)).all() if r.id not in avant]
        return ligne

    yield geste
    for ligne in session.exec(select(CourrielReleve)).all():
        if ligne.id not in avant:
            session.delete(ligne)
    session.commit()


def _dns_du_site(monkeypatch, dns):
    reel = courriel_boite.verifier_expediteur
    monkeypatch.setattr(
        courriel_boite, "verifier_expediteur", lambda brut, **k: reel(brut, **k | {"dnsfunc": dns})
    )


def test_deux_expediteurs_sur_un_dossier_previennent_le_conseil(scene, relever):
    session, ticket, syndic, cs = scene
    ligne = relever(_message(syndic.email, TIERS, sujet=f"Re: Affaire #{ticket.numero} - Porte"))
    assert (ligne.decision, ligne.motif) == (REFUSE, ce.PLUSIEURS)
    assert ligne.expediteur == ce.EXPEDITEUR_INCONNU
    assert _evolutions(session, ticket) == []
    assert ce.PLUSIEURS in _notifs(session, cs)[-1].corps


def test_deux_expediteurs_sans_dossier_se_lisent_au_journal_sans_alerte(scene, relever):
    session, _ticket, syndic, cs = scene
    avant = len(_notifs(session, cs))
    ligne = relever(_message(syndic.email, TIERS, sujet="TR: Bonjour"))
    assert (ligne.decision, ligne.motif) == (REFUSE, ce.PLUSIEURS)
    assert len(_notifs(session, cs)) == avant


def test_une_reponse_du_syndic_au_nom_encode_entre_au_fil(scene, relever, cle, monkeypatch):
    session, ticket, syndic, _cs = scene
    message = _message(
        f"{_encode('Lambert, Élise')} <{syndic.email}>",
        sujet=f"Re: Affaire #{ticket.numero} - Porte",
    )
    brut, dns = _signe(message, cle, "syndic.test")
    _dns_du_site(monkeypatch, dns)
    ligne = relever(brut)
    assert ligne.decision == "accepte", ligne.motif
    assert ligne.expediteur == f'"Lambert, Élise" <{syndic.email}>'
    assert "Lambert, Élise" in _evolutions(session, ticket)[-1].contenu


def test_un_expediteur_sans_compte_est_refuse_en_le_disant(scene, relever, cle, monkeypatch):
    session, ticket, syndic, _cs = scene
    message = _message(
        f"{_encode(f'É <{syndic.email}>')} <{TIERS}>",
        sujet=f"Re: Affaire #{ticket.numero} - Porte",
    )
    brut, dns = _signe(message, cle, "ailleurs.test")
    _dns_du_site(monkeypatch, dns)
    ligne = relever(brut)
    assert ligne.decision == REFUSE and "n'a pas de compte" in ligne.motif
    assert parseaddr(ligne.expediteur)[1] == TIERS
    assert _evolutions(session, ticket) == []


# ── 5. Personne d'autre ne relit l'en-tête ────────────────────────────────────

#: Ce qui nomme `From` sans lire l'expéditeur du message reçu, avec sa raison.
AUTRES_EMPLOIS = {
    "utils/courriel_authenticite.py": "la signature couvre-t-elle cet en-tête ?",
    "utils/courriel_decodage.py": "l'en-tête d'un message JOINT, réécrit en texte cité",
    "utils/courriel_fil.py": "la ligne « De : » d'un message cité dans le corps",
}


def _nomme_from(noeud) -> bool:
    valeur = noeud.value if isinstance(noeud, ast.Constant) else None
    if isinstance(valeur, bytes):
        valeur = valeur.decode("latin-1")
    return isinstance(valeur, str) and re.fullmatch(r"(x-)?from(:\s*)?", valeur, re.I) is not None


def test_personne_ne_relit_l_en_tete_de_l_expediteur():
    lecteurs = {
        str(m.rel).replace("\\", "/")
        for m in modules_app(minimum=100)
        if any(_nomme_from(n) for n in ast.walk(m.arbre))
    }
    assert lecteurs == {"utils/courriel_expediteur.py", *AUTRES_EMPLOIS}, (
        "L'expéditeur d'un courriel reçu se lit dans `Authenticite.expediteur`, jamais dans "
        "l'en-tête ; un autre emploi du mot se déclare dans AUTRES_EMPLOIS, avec sa raison."
    )


def test_seul_le_verificateur_lit_l_expediteur():
    appelants = {
        str(m.rel).replace("\\", "/")
        for m in modules_app(minimum=100)
        for n in ast.walk(m.arbre)
        if isinstance(n, ast.ImportFrom)
        and any(a.name in {"lire_expediteur", "expediteur_de"} for a in n.names)
    }
    assert appelants == {"utils/courriel_authenticite.py"}


def test_les_autres_en_tetes_ne_portent_pas_l_expediteur():
    import email

    message = email.message_from_bytes(_message(SYNDIC, champ="FROM", sujet=_encode("Été")))
    assert ce.autres_en_tetes(message)["Subject"] == "Été"
    assert not {c for c in ce.autres_en_tetes(message) if c.lower() == "from"}
    assert Authenticite(True, "x").expediteur == ce.EXPEDITEUR_INCONNU
