"""Le libellé d'un bâtiment se sert dans la langue du lecteur (#3392).

`libelle_batiment` composait « Bât. A » pour tous : un lecteur anglais lisait « Bât. A »
dans ses lots, son compte, les accès du conseil, quand le site écrit lui-même « Block A »
(`'Bât. {numero}'`, catalogue du front). Le terme est celui du glossaire (`batiment` →
« block »). En français, rien ne change.
"""

from __future__ import annotations

from types import SimpleNamespace

from sqlmodel import Session, select

from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import (
    Batiment,
    Copropriete,
    RoleUtilisateur,
    TypeLien,
    UserLot,
    Utilisateur,
)
from app.utils.batiments import libelle_batiment, libelle_batiment_ou
from app.utils.glossaire import TERMES
from tests.aides_http import base_http, client_http


def test_le_libelle_en_anglais_suit_le_glossaire():
    assert TERMES["batiment"].en == "block"
    assert libelle_batiment(SimpleNamespace(numero="A"), langue="en") == "Block A"
    assert libelle_batiment(SimpleNamespace(numero="1", lettre_rcp="D"), langue="en") == (
        "Block 1 (D)"
    )


def test_le_francais_ne_change_pas():
    assert libelle_batiment(SimpleNamespace(numero="A"), langue="fr") == "Bât. A"
    assert libelle_batiment(SimpleNamespace(numero="1", lettre_rcp="D"), langue="fr") == (
        "Bât. 1 (D)"
    )


def test_sans_batiment_rien_dans_aucune_langue():
    assert libelle_batiment(None, langue="en") == ""
    assert libelle_batiment_ou(None, None, langue="en") is None
    assert libelle_batiment_ou(SimpleNamespace(numero=" "), "—", langue="en") == "—"


def _poser(moteur, ident: int) -> None:
    with Session(moteur) as s:
        copro = Copropriete(nom="Test", adresse="1 rue Test")
        s.add(copro)
        s.flush()
        bat = Batiment(copropriete_id=copro.id, numero="A")
        s.add(bat)
        s.flush()
        lot = Lot(
            numero="15",
            type=TypeLot.appartement,
            nature=NatureLot.logement,
            batiment_id=bat.id,
            etage=2,
        )
        s.add(lot)
        s.flush()
        s.add(UserLot(user_id=ident, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=True))
        s.commit()


def _lu(langue: str) -> tuple[str, str]:
    """(`batiment_nom` de Mes lots, `batiment_nom` du compte)."""
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident, langue=langue)
        _poser(moteur, ident)
        with Session(moteur) as s:
            user = s.get(Utilisateur, ident)
            user.batiment_id = s.exec(select(Batiment.id)).first()
            s.add(user)
            s.commit()
        return (
            http.get("/lots/mes-lots").json()[0]["batiment_nom"],
            http.get("/auth/me").json()["batiment_nom"],
        )


def test_mes_lots_et_mon_compte_nomment_le_batiment_dans_la_langue():
    assert _lu("en") == ("Block A", "Block A")
    assert _lu("fr") == ("Bât. A", "Bât. A")


def test_changer_de_langue_au_profil_rend_deja_la_nouvelle():
    """La réponse du changement parle la langue choisie : la requête avait retenu l'ancienne
    à l'authentification (`retenir_le_compte`), le compte lu décide (#3392)."""
    with base_http() as moteur:
        http, ident = client_http(moteur, RoleUtilisateur.résident, langue="fr")
        _poser(moteur, ident)
        with Session(moteur) as s:
            user = s.get(Utilisateur, ident)
            user.batiment_id = s.exec(select(Batiment.id)).first()
            s.add(user)
            s.commit()
        assert http.patch("/auth/me", json={"langue": "en"}).json()["batiment_nom"] == "Block A"
