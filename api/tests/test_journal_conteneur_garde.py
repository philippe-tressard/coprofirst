"""La copie gardée du journal de l'API n'a jamais une ligne du journal de sécurité (#3945).

Docker efface le journal d'un conteneur avec lui, et chaque MEP recrée l'API : la porte
du démarrage (`demarrer_conteneurs`) en garde donc une copie, trente jours au plus
(`scripts/lib/lib-journal-conteneur.sh`). La politique de confidentialité servie dit,
elle, que le journal de sécurité vit dans des journaux techniques « qui se renouvellent
par taille et à chaque mise à jour de l'application » (`JOURNAL_SECURITE`). La copie
l'exclut par son LOGGER, jamais par un motif de texte — décision du 23/12/2026 : changer
le texte servi revient à Philippe.

Ce test produit les lignes comme en production : le vrai `journaliser_securite`, le
format lu dans `main.py` (`basicConfig`), une trace d'exception, et le préfixe que
`docker logs --timestamps` ajoute. Puis il les passe au vrai filtre, en bash. Un format
de `main.py` qui déplacerait le nom du logger, ou un logger de sécurité renommé, rend
ce test rouge au lieu de laisser fuir le journal dans la copie.
"""

from __future__ import annotations

import ast
import io
import logging
import subprocess

from app.utils import journal_securite
from tests.conftest import racine_depot

LIB = "scripts/lib/lib-journal-conteneur.sh"
HORODATAGE_DOCKER = "2026-12-23T07:48:58.680072164Z"


def _format_de_main() -> str:
    """Le `format=` de `basicConfig` dans `main.py` — lu, jamais recopié."""
    arbre = ast.parse((racine_depot() / "api/app/main.py").read_text(encoding="utf-8"))
    for noeud in ast.walk(arbre):
        if isinstance(noeud, ast.Call) and getattr(noeud.func, "attr", "") == "basicConfig":
            for mot in noeud.keywords:
                if mot.arg == "format":
                    return ast.literal_eval(mot.value)
    raise AssertionError("cas zéro : `basicConfig(format=…)` introuvable dans main.py")


def _journal_comme_en_production() -> str:
    """Les lignes que `docker logs --timestamps hostachy_api` rendrait."""
    tampon = io.StringIO()
    sortie = logging.StreamHandler(tampon)
    sortie.setFormatter(logging.Formatter(_format_de_main()))
    noms = ("hostachy.api", "hostachy.requetes", journal_securite._logger.name)
    loggers = [logging.getLogger(nom) for nom in noms]
    avant = [(lg.level, lg.propagate) for lg in loggers]
    for lg in loggers:
        lg.addHandler(sortie)
        lg.setLevel(logging.DEBUG)
        lg.propagate = False
    try:
        logging.getLogger("hostachy.api").info("démarrage de l'application")
        journal_securite.journaliser_securite("connexion_refusee", cible_id=4242)
        try:
            raise ValueError("suite-de-la-trace-de-securite")
        except ValueError:
            journal_securite._logger.exception("securite trace acteur=-")
        logging.getLogger("hostachy.requetes").warning(
            "Requête lente GET /tickets/{ticket_id} 200 3.4 s"
        )
        try:
            raise ValueError("suite-d-une-erreur-ordinaire")
        except ValueError:
            logging.getLogger("hostachy.api").exception("erreur ordinaire")
    finally:
        for lg, (niveau, propage) in zip(loggers, avant):
            lg.removeHandler(sortie)
            lg.setLevel(niveau)
            lg.propagate = propage
    lignes = tampon.getvalue().splitlines() + ["INFO:     Application startup complete."]
    return "".join(f"{HORODATAGE_DOCKER} {ligne}\n" for ligne in lignes)


def _filtrer(journal: str) -> str:
    rendu = subprocess.run(
        ["bash", "-c", f'source "{racine_depot() / LIB}" && filtrer_journal'],
        input=journal,
        capture_output=True,
        text=True,
        check=True,
    )
    return rendu.stdout


def test_la_copie_n_a_aucune_ligne_du_journal_de_securite():
    journal = _journal_comme_en_production()
    #  Cas zéro : sans filtre, le journal de sécurité est bien là — sinon le test ne prouve rien.
    assert "connexion_refusee" in journal and "suite-de-la-trace-de-securite" in journal

    copie = _filtrer(journal)

    assert "connexion_refusee" not in copie
    assert "cible=4242" not in copie
    assert "suite-de-la-trace-de-securite" not in copie, "la suite d'une trace suit son logger"
    for ligne in copie.splitlines():
        champs = ligne.split()
        assert not (len(champs) > 4 and champs[4] == journal_securite._logger.name), ligne


def test_la_copie_garde_tout_le_reste():
    copie = _filtrer(_journal_comme_en_production())
    for attendu in (
        "démarrage de l'application",
        "Requête lente GET /tickets/{ticket_id}",
        "suite-d-une-erreur-ordinaire",
        "Application startup complete.",
    ):
        assert attendu in copie, attendu


def test_le_logger_exclu_est_celui_du_journal_de_securite():
    """Le filtre et le module s'accordent sur le NOM : un renommage d'un seul côté fuirait."""
    lib = (racine_depot() / LIB).read_text(encoding="utf-8")
    assert f"JOURNAUX_LOGGERS_EXCLUS:-{journal_securite._logger.name}}}" in lib
