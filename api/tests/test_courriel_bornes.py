"""Ce qu'un courriel reçu peut coûter à vérifier (`courriel_bornes`)."""

from __future__ import annotations

import pytest

from app.utils import courriel_bornes as bornes
from app.utils.courriel_authenticite import (
    NON_VERIFIE,
    VerificationReportee,
    constat_de_redirection,
    verifier_expediteur,
)
from tests.aides_dkim import SELECTEUR, cle, dns, dns_redirection, rediriger, signer  # noqa: F401

_CLE = SELECTEUR + b"._domainkey."


def _message(de: str = "gestion@syndic.test") -> bytes:
    return (
        f"From: {de}\r\nTo: affaire@exemple.test\r\nSubject: Essai\r\n"
        "Date: Mon, 28 Sep 2026 16:37:00 +0200\r\nMessage-ID: <e@exemple.test>\r\n\r\nJeudi.\r\n"
    ).encode()


def _en_tete(domaine: str) -> bytes:
    """Une signature bien formée, et fausse."""
    return (
        f"DKIM-Signature: v=1; a=rsa-sha256; c=relaxed/relaxed; d={domaine}; s=s1; "
        "h=from:to; bh=AAAA; b=AAAA\r\n"
    ).encode()


class _Dns:
    def __init__(self, repondre=lambda _n: None):
        self.demandes: list[bytes] = []
        self._repondre = repondre

    def __call__(self, nom, *_a, **_k):
        self.demandes.append(nom)
        return self._repondre(nom)


def test_le_nombre_de_signatures_verifiees_est_borne(monkeypatch):
    import dkim

    verifiees: list[int] = []
    vrai = dkim.DKIM.verify

    def verify(self, idx=0, dnsfunc=None):
        verifiees.append(idx)
        return vrai(self, idx=idx, dnsfunc=dnsfunc)

    monkeypatch.setattr(dkim.DKIM, "verify", verify)
    brut = b"".join(_en_tete(f"tiers{i}.test") for i in range(40)) + _message()
    ok, *_ = verifier_expediteur(brut, dnsfunc=_Dns())
    assert not ok
    assert len(verifiees) == bornes.SIGNATURES_MAX


def test_la_signature_de_l_expediteur_se_verifie_la_premiere(cle):  # noqa: F811
    """Quarante signatures de tiers au-dessus d'elle ne l'évincent pas."""
    signe = signer(_message(), "syndic.test", cle[0])
    brut = b"".join(_en_tete(f"tiers{i}.test") for i in range(40)) + signe
    ok, motif, _de = verifier_expediteur(brut, dnsfunc=dns({_CLE + b"syndic.test.": cle[1]}))
    assert ok, motif


def test_une_chaine_de_sceaux_trop_longue_ne_se_lit_pas(cle, monkeypatch):  # noqa: F811
    """Un vrai sceau : lu sous la borne, et sans demander une seule clé au-dessus."""
    redirige = rediriger(signer(_message(), "syndic.test", cle[0]), cle)
    resolveur = _Dns(dns_redirection(cle))
    assert constat_de_redirection(redirige, dnsfunc=resolveur) is not None
    assert resolveur.demandes
    resolveur.demandes.clear()
    monkeypatch.setattr(bornes, "SCEAUX_MAX", 0)
    assert constat_de_redirection(redirige, dnsfunc=resolveur) is None
    assert resolveur.demandes == []


def test_une_cle_ne_se_demande_qu_une_fois_par_message():
    resolveur = _Dns(lambda n: b"cle de " + n)
    lire = bornes.cles_du_message(resolveur)
    assert [lire(b"a"), lire(b"a", timeout=5), lire(b"b")] == [b"cle de a"] * 2 + [b"cle de b"]
    assert resolveur.demandes == [b"a", b"b"]


def test_passe_son_temps_le_message_recoit_un_verdict_pas_un_report(monkeypatch):
    instant = [0.0]
    monkeypatch.setattr(bornes.time, "monotonic", lambda: instant[0])

    def lentement(_nom):
        instant[0] += bornes.CLES_MAX_S * 0.6

    resolveur = _Dns(lentement)
    brut = b"".join(_en_tete(f"t{i}.test") for i in range(5)) + _message()
    ok, motif, de = verifier_expediteur(brut, dnsfunc=resolveur)
    assert (ok, motif, de) == (False, bornes.TROP_LONGUE, "gestion@syndic.test")
    assert len(resolveur.demandes) == 2


def test_un_dns_en_panne_chez_un_tiers_ne_reporte_pas_le_message():
    def en_panne(_nom):
        raise VerificationReportee("DNS injoignable")

    ok, *_ = verifier_expediteur(_en_tete("tiers.test") + _message(), dnsfunc=_Dns(en_panne))
    assert not ok
    with pytest.raises(VerificationReportee):
        verifier_expediteur(_en_tete("syndic.test") + _message(), dnsfunc=_Dns(en_panne))


def test_un_report_se_reprend_un_jour_puis_rend_son_verdict(monkeypatch):
    from app import contexte

    contexte.etat("courriels_reportes").clear()
    instant = [0.0]
    monkeypatch.setattr(bornes.time, "monotonic", lambda: instant[0])

    def reporter():
        raise VerificationReportee("DNS injoignable")

    for heures in (0, 1, 23):
        instant[0] = heures * 3600.0
        with pytest.raises(VerificationReportee):
            bornes.ou_renoncer(reporter, b"message")
    with pytest.raises(VerificationReportee):
        bornes.ou_renoncer(reporter, b"un autre")
    instant[0] = 24 * 3600.0
    assert bornes.ou_renoncer(reporter, b"message") == (
        False,
        bornes.TROP_LONGUE,
        NON_VERIFIE.expediteur,
    )
    assert bornes.ou_renoncer(lambda: "verdict", b"message") == "verdict"
    instant[0] = 80 * 3600.0
    with pytest.raises(VerificationReportee):
        bornes.ou_renoncer(reporter, b"neuf")
    assert len(contexte.etat("courriels_reportes")) == 1, "les anciens reports s'oublient"
