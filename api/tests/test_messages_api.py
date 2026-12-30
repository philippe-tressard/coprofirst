"""Les refus de l'API en deux langues, par un catalogue à clés françaises (#3297).

Lot 2 du chantier bilingue (#3291). Chaque refus que l'API lève se lit dans
`utils/messages_api.json` : sa phrase française — telle que le code l'écrit, gabarit
compris (`{libelle} introuvable`) —, son anglais, et un `code` stable que la réponse
porte à côté du `detail`. Le gestionnaire d'`HTTPException` (`erreurs_globales`)
reconnaît la phrase levée et la rend dans la langue de la réponse.

Ce que ce fichier tient :

1. chaque `detail` levé dans `app/` — et chaque texte passé aux portes qui en lèvent
   (`ou_404`, `exiger_moderateur`…) — est au catalogue, avec son anglais ; le reste
   (`str(exc)`, une variable) est déclaré, sous un plafond qui ne fait que baisser ;
2. le catalogue est sain : codes uniques, mêmes valeurs `{…}` dans les deux langues,
   et chaque terme de copropriété traduit comme le glossaire le dit (`utils/glossaire`) ;
3. chaque table de libellés a son anglais (une table neuve se déclare ici) ;
4. aucune régression : en français, le `detail` est celui d'aujourd'hui, à l'octet ;
   l'anglais ne vient que du CHOIX du compte, jamais de l'en-tête de l'appareil tant que
   les clients ne rendent pas l'anglais (`utils/langue.langue_des_reponses`).
"""

from __future__ import annotations

import ast
import importlib
import re

import pytest
from fastapi import HTTPException

from app.utils import langue, messages_api
from tests import aides_glossaire
from tests.aides_messages_api import arguments_des_portes, details_leves, relais_des_portes
from tests.aides_sources_exceptions import SOURCES_DES_EXCEPTIONS
from tests.aides_sources_refus import SOURCES_DES_MOTIFS
from tests.aides_sources import modules_app

# ── 1. Chaque refus levé est au catalogue ──────────────────────────────────────

#: Les `detail` que le code calcule ailleurs : le texte ne se lit qu'à l'exécution.
#: Chacun est une dette du chantier (#3291) : le message vient d'une exception levée
#: plus loin (`str(exc)`), d'une variable, ou d'une valeur saisie. Le gestionnaire le
#: traduit quand même s'il le reconnaît au catalogue. Une entrée qui ne sert plus fait
#: échouer le test ; le plafond ne fait que baisser (`standards/05` §2).
DYNAMIQUES: dict[str, str] = {
    #  Le registre répond à une INSTALLATION — un programme (`inscription/client`), sans
    #  langue de compte ni `Accept-Language` : la réponse est toujours française, et le
    #  client la relaie dans `RegistreInjoignable` (#3514).
    "registre/gardes.py:illisible": "refus du registre à une installation (`_REFUS`)",
    "registre/gardes.py:trop_gros": "refus du registre à une installation (`_REFUS`)",
    #  « Vigik », « Télécommande » : un `TypeAcces` passé à `ou_404` par attribut, que la
    #  lecture ne suit pas ; traduit à l'exécution par `textes`, comme `libelle_type_acces`.
    "routers/acces/parc.py:type_acces.libelle": "libellé d'un type d'accès, par attribut",
    "routers/admin/inscription.py:str(exc)": (
        "`RegistreInjoignable` : composé de ce que le registre distant a répondu (statut, son "
        "`detail`, nom d'une erreur réseau) ou d'une erreur gardée — texte étranger"
    ),
    #  `en_attente`, `ralentir`, `inconnu` : des CODES de protocole (RFC 8628) que l'app TV
    #  compare — jamais traduits (`test_refus_calcules_ailleurs_http.py`, #3514).
    "routers/ecrans.py:raison": "code de l'appairage d'une TV, lu par l'app",
    #  « Renseignez d'abord : » suivi d'une liste de longueur variable — titres des textes
    #  légaux et libellés des champs (`textes_legaux.champs.CHAMPS`, aussi rendus dans la page
    #  légale publique, où le français fait foi, #3303). L'écran les montre en français
    #  (`OngletLegal.svelte`, `lang="fr"`, arbitré par #3301) : seule l'enveloppe se traduirait.
    "routers/textes_legaux.py:str(e)": "`TexteIncomplet` : la liste de ce qui manque",
    #  `Resultat.motif` : le message d'une `ErreurLLM` (au catalogue, `SOURCES_DES_EXCEPTIONS`),
    #  ou « Réponse de l'assistant illisible : {exc} », son `exc` traduit (#3532) ; le repli
    #  est au catalogue. Tout se traduit à l'exécution, mais la lecture ne suit ni l'attribut
    #  ni le `str(exc)` que rend `production._rediger` (#3514) : la clé reste déclarée.
    "routers/tickets/synthese.py:resultat.motif or \"L'assistant n'a pas rendu de synthèse\"": (
        "motif rendu par l'assistant"
    ),
}

PLAFOND_DYNAMIQUES = 7


@pytest.fixture(scope="module")
def leves():
    return details_leves() + arguments_des_portes()


def test_l_extraction_voit_les_refus(leves):
    """Le cas zéro : une portée cassée ne verrait rien, et tout serait « au catalogue »."""
    natures = {d.nature for d in leves}
    assert {"phrase", "gabarit", "nom", "dynamique"} <= natures
    assert sum(d.nature == "phrase" for d in leves) > 250


def test_le_relais_d_une_porte_se_voit():
    """Le cas zéro : `premier_ou_404` lève son `detail`, `exiger_objet_autorise` passe son
    `libelle` à `ou_404` ; un relais qui ne se verrait plus rendrait ces levées muettes."""
    relais = {rel for rel, _ in relais_des_portes()}
    assert {"utils/recuperer.py", "auth/deps.py", "auth/appartenance.py"} <= relais


def test_chaque_phrase_levee_est_au_catalogue(leves):
    absentes = sorted(
        {
            f"{d.rel}:{d.ligne} « {d.texte} »"
            for d in leves
            if d.nature in {"phrase", "gabarit"}
            and d.texte not in messages_api.catalogue().par_phrase
        }
    )
    assert not absentes, (
        "Refus absents de `utils/messages_api.json` — ajouter la phrase française "
        "(gabarit compris), son anglais et un code :\n  " + "\n  ".join(absentes)
    )


def test_chaque_nom_passe_aux_portes_a_son_anglais(leves):
    absents = sorted(
        {d.texte for d in leves if d.nature == "nom"} - set(messages_api.catalogue().textes)
    )
    assert not absents, f"Noms sans anglais dans `textes` du catalogue : {absents}"


def test_les_details_dynamiques_sont_declares_sous_plafond(leves):
    #  Une levée dont la règle est relue (`aides_sources_refus`) n'est plus une dette : ses
    #  phrases sont tenues par `test_refus_des_regles.py` (#3307) ; celle qui sert le message
    #  d'une exception relue (`aides_sources_exceptions`), par `test_refus_des_exceptions.py`.
    #  Une porte qui relaie son paramètre ne calcule rien : ses appels sont lus (#3523).
    relues = set(SOURCES_DES_MOTIFS) | set(SOURCES_DES_EXCEPTIONS)
    relais = relais_des_portes()
    trouves = {
        d.cle for d in leves if d.nature == "dynamique" and (d.rel, d.ligne) not in relais
    } - relues
    nouveaux = sorted(trouves - set(DYNAMIQUES))
    assert not nouveaux, (
        "`detail` calculé ailleurs : écrire la phrase (ou une f-string) au point de levée, "
        f"pour que le catalogue la tienne — sinon la déclarer dans DYNAMIQUES : {nouveaux}"
    )
    perimes = sorted(set(DYNAMIQUES) - trouves)
    assert not perimes, f"Entrées de DYNAMIQUES qui ne servent plus, à retirer : {perimes}"
    assert len(DYNAMIQUES) <= PLAFOND_DYNAMIQUES, "le plafond ne monte pas"
    assert len(DYNAMIQUES) == PLAFOND_DYNAMIQUES, "plafond à baisser à " + str(len(DYNAMIQUES))


# ── 2. Le catalogue est sain ────────────────────────────────────────────────────

_PARAMETRE = re.compile(r"\{([a-z_][a-z0-9_]*)\}")


def test_chaque_message_a_son_anglais_et_ses_valeurs():
    fautifs = []
    for message in messages_api.catalogue().messages:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", message.code):
            fautifs.append(f"{message.code} : code en minuscules, chiffres et _")
        if not message.anglais.strip():
            fautifs.append(f"{message.code} : anglais vide")
        if sorted(_PARAMETRE.findall(message.francais)) != sorted(
            _PARAMETRE.findall(message.anglais)
        ):
            fautifs.append(f"{message.code} : valeurs {{…}} différentes entre fr et en")
    assert not fautifs, "\n".join(fautifs)


def test_les_valeurs_traduites_sont_des_valeurs_du_gabarit():
    for message in messages_api.catalogue().messages:
        assert set(message.traduits) <= set(_PARAMETRE.findall(message.francais)), message.code


def test_une_longue_phrase_ne_passe_pas_par_les_gabarits():
    longue = "x" * (messages_api.LONGUEUR_MAX_GABARIT + 1) + " introuvable"
    assert messages_api.traduire(longue, "en") == (longue, None)


def test_aucune_phrase_ni_aucun_code_en_double():
    brut = messages_api.lire_catalogue()
    phrases = [m["fr"] for m in brut["messages"].values()]
    assert len(phrases) == len(set(phrases)), "une phrase française a deux codes"
    assert all(texte.strip() for texte in brut["textes"].values())


#: Les phrases où un mot du glossaire ne désigne pas sa notion — tranché ici, daté.
GLOSSAIRE_HORS_NOTION: dict[str, str] = {
    "Lot trop grand : {affaires} > {lot_max}.": "un lot de visites (batch), pas un lot (#3297)",
    "« {libelle} » ne se désactive pas : c'est un courriel que l'application doit toujours "
    "pouvoir envoyer (sécurité d'un compte, message au syndic, préavis avant effacement).": (
        "le verbe « pouvoir », pas un pouvoir d'AG (#3344, 11/12/2026)"
    ),
    #  La pastille « qui la lit » nomme « Bailleurs » les mandataires (#1311) : la notion est
    #  « letting agent », pas le copropriétaire bailleur (#3349, 11/12/2026).
    "Bailleurs": "les mandataires de la pastille de lecture, pas des bailleurs (#3349)",
    "Bailleurs (mandataires)": "les mandataires de la pastille de lecture (#3349)",
    #  Les notions tranchées par #3362, portées au glossaire par #3368 (12/12/2026).
    "Cet objet ne se transmet pas par courriel.": (
        "un contenu transmis par lien (actualité, dossier), pas un objet remis (#3368)"
    ),
    "Ce site est servi par {plateforme}, un logiciel libre distribué sous la {licence} "
    "(<strong>{spdx}</strong>) : chacun peut l'utiliser, le modifier et le redistribuer, y "
    "compris à titre commercial, à condition de publier ses modifications sous la même "
    "licence. Le présent document et les contenus publiés dans l'application restent la "
    "propriété de leurs auteurs.": "la locution « à titre », pas un titre (#3368)",
    "Réponse du modèle sans objet JSON.": "un objet JSON, pas la mention « sans objet » (#3532)",
}


def _paires() -> list[tuple[str, str]]:
    """Chaque phrase française du catalogue et son anglais — toutes les sections : les
    refus, la cloche (#3298), et les textes (libellés des tables)."""
    paires = [
        (m.francais, m.anglais)
        for section in messages_api.SECTIONS
        for m in messages_api.catalogue(section).messages
    ]
    return paires + list(messages_api.catalogue().textes.items())


def test_chaque_terme_de_copropriete_suit_le_glossaire():
    """Un terme du glossaire se traduit par SA traduction, ou sa forme courte (#3291,
    #3344). Les termes longs se lisent d'abord : « copropriétaire occupant » masque
    « copropriétaire » dans la même phrase."""
    fautifs = [
        f"« {fr} » → « {en} » : {faute}"
        for fr, en in _paires()
        if fr not in GLOSSAIRE_HORS_NOTION
        for faute in aides_glossaire.fautes_de_terme(fr, en)
    ]
    assert not fautifs, "\n".join(fautifs)


#: Les phrases où une traduction retirée désigne une autre notion — tranché ici, daté.
RETIREES_HORS_NOTION: dict[str, str] = {}


def test_aucune_traduction_retiree():
    """Glossaire v2 (#3344) : « council » seul, « fob », « lobby », « survey »… ne
    s'écrivent plus, même quand la phrase française ne dit pas le terme."""
    fautifs = [
        f"« {fr} » → « {en} » : {', '.join(formes)}"
        for fr, en in _paires()
        if fr not in RETIREES_HORS_NOTION
        if (formes := aides_glossaire.formes_retirees(en))
    ]
    assert not fautifs, "\n".join(fautifs)


def test_les_exceptions_au_glossaire_servent_encore():
    phrases = {
        m.francais
        for section in messages_api.SECTIONS
        for m in messages_api.catalogue(section).messages
    }
    assert set(GLOSSAIRE_HORS_NOTION) <= phrases
    assert set(RETIREES_HORS_NOTION) <= {fr for fr, _ in _paires()}


# ── 3. Les tables de libellés ──────────────────────────────────────────────────

#: Les tables de libellés du serveur : `(module, nom)`. Les ÉNUMÉRATIONS gardent leurs
#: valeurs françaises, identifiants ; seuls les libellés ont un anglais.
TABLES_DE_LIBELLES: tuple[tuple[str, str], ...] = (
    ("app.utils.types_acces", "LIBELLES_STATUT_COMMANDE"),
    ("app.utils.demandes_acces.suivi", "LIBELLES_SUIVI"),
    ("app.utils.echeance_affaire", "LIBELLES_ETAT"),
    ("app.utils.canaux_audience", "_LIBELLES"),
    ("app.utils.canaux_audience", "_LIBELLES_APPAREIL"),
    ("app.utils.reglages_carte", "LIBELLE_ACCES"),
    ("app.utils.fusion_conciliation", "_LIBELLES"),
    ("app.utils.roles_libelles", "LIBELLES_ROLE"),
    ("app.utils.roles_libelles", "LIBELLES_STATUT"),
    ("app.utils.roles_libelles", "LIBELLES_STATUT_COURT"),
    ("app.utils.libelles_lot", "_LIBELLES"),
    ("app.utils.categories_ticket", "LIBELLES_CATEGORIE"),
    ("app.utils.categories_ticket", "LIBELLES_PRIORITE"),
    ("app.utils.visibility.socle", "LIBELLES_PUBLIC_CIBLE"),
    ("app.utils.nature_affaire", "LIBELLES_NATURE"),
    ("app.utils.plan.niveaux", "LIBELLES_NATURE"),
    ("app.utils.plan.signes", "LIBELLES_SIGNE"),
    ("app.utils.plan.mes_niveaux", "_LIBELLES"),
    ("app.utils.badges_fil", "LIBELLES_BADGE_ANNONCE"),
    ("app.utils.badges_fil", "LIBELLES_BADGE_IDEE"),
    ("app.utils.badges_fil", "LIBELLES_BADGE_FIL"),
    ("app.utils.libelles_fiche", "LIBELLES_LIEN"),
    ("app.utils.libelles_fiche", "LIBELLES_STATUT_BAIL"),
    ("app.utils.libelles_fiche", "LIBELLES_STATUT_ACCES"),
    ("app.utils.libelles_fiche", "LIBELLES_STATUT_DELEGATION"),
)

_NOM_DE_TABLE = re.compile(r"^_?[A-Z_]*LIBELLES?(_[A-Z_]+)?$")


def test_chaque_libelle_a_son_anglais():
    textes = messages_api.catalogue().textes
    absents = sorted(
        {
            f"{module}.{nom} : « {valeur} »"
            for module, nom in TABLES_DE_LIBELLES
            for valeur in getattr(importlib.import_module(module), nom).values()
            if valeur is not None and valeur not in textes
        }
    )
    assert not absents, "Libellés sans anglais (`textes` du catalogue) :\n  " + "\n  ".join(absents)


def test_une_table_de_libelles_neuve_se_declare():
    """Toute table `LIBELLES_*` au niveau d'un module de `app/` est dans TABLES_DE_LIBELLES."""
    declarees = {(m.removeprefix("app."), n) for m, n in TABLES_DE_LIBELLES}
    trouvees = set()
    for module in modules_app():
        for noeud in module.arbre.body:
            cible = (
                noeud.target
                if isinstance(noeud, ast.AnnAssign)
                else (noeud.targets[0] if isinstance(noeud, ast.Assign) else None)
            )
            if (
                isinstance(cible, ast.Name)
                and _NOM_DE_TABLE.match(cible.id)
                and isinstance(noeud.value, ast.Dict)
            ):
                nom_module = module.rel.removesuffix(".py").replace("/", ".")
                trouvees.add((nom_module, cible.id))
    assert len(trouvees) >= 10, "la portée ne voit plus les tables"
    assert trouvees == declarees, (
        f"à déclarer : {sorted(trouvees - declarees)} ; disparues : {sorted(declarees - trouvees)}"
    )


def test_les_libelles_se_lisent_dans_les_deux_langues():
    from app.utils.categories_ticket import libelle_categorie, libelle_priorite
    from app.utils.roles_libelles import libelle_role, libelle_statut

    assert libelle_categorie("panne") == "Panne"
    assert libelle_categorie("panne", "en") == "Fault"
    assert libelle_priorite("haute", "en") == "High"
    assert libelle_role("conseil_syndical", "en") == "Co-owners' council"
    assert libelle_statut("locataire") == "Locataire"
    assert libelle_statut("locataire", "en") == "Tenant"


# ── 4. La réponse : français à l'octet, anglais au choix du compte ──────────────


def test_traduire_une_phrase_et_un_gabarit():
    assert messages_api.traduire("Accès refusé", "fr") == ("Accès refusé", "acces_refuse")
    assert messages_api.traduire("Accès refusé", "en") == ("Access denied", "acces_refuse")
    texte, code = messages_api.traduire("Lot introuvable", "en")
    assert (texte, code) == ("Unit not found", "libelle_introuvable")
    texte, _ = messages_api.traduire("Le lot B-12 n'est pas le vôtre", "en")
    assert texte == "Unit B-12 is not yours"


def test_une_phrase_inconnue_passe_telle_quelle():
    assert messages_api.traduire("Une phrase que personne n'a écrite", "en") == (
        "Une phrase que personne n'a écrite",
        None,
    )


def test_une_valeur_saisie_ne_se_traduit_pas():
    """Seule une valeur que le message déclare texte du code (`traduits`) se traduit :
    un prestataire nommé « Cave » reste « Cave » (#3291, les contenus saisis)."""
    texte, _ = messages_api.traduire("Le prestataire « Cave » est archivé", "en")
    assert texte == "The contractor “Cave” is archived"
    texte, _ = messages_api.traduire("Le prestataire « Plomberie Exemple » est archivé", "en")
    assert texte == "The contractor “Plomberie Exemple” is archived"


def test_un_refus_hors_catalogue_garde_sa_forme():
    """Une phrase inconnue — ou un `detail` qui n'est pas une phrase — n'a pas de `code`."""
    from app.erreurs_globales import corps_du_refus

    assert corps_du_refus(HTTPException(400, "Inconnue"), "en") == {"detail": "Inconnue"}
    assert corps_du_refus(HTTPException(422, [{"msg": "x"}]), "en") == {"detail": [{"msg": "x"}]}
    objet = {"code": "ajout_intervenant", "message": "Accès refusé"}
    assert corps_du_refus(HTTPException(409, objet), "en") == {
        "detail": {"code": "ajout_intervenant", "message": "Access denied"}
    }


def test_la_langue_des_reponses_suit_le_choix_puis_l_appareil():
    """Le choix du compte prime ; sans choix admis, l'appareil ; sans appareil, le français
    (#3301)."""
    assert langue.langue_des_reponses(None, None) == "fr"
    assert langue.langue_des_reponses(None, "en-GB,en;q=0.9") == "en"
    assert langue.langue_des_reponses("fr", "en-GB,en;q=0.9") == "fr"
    assert langue.langue_des_reponses("en", "fr") == "en"
    assert langue.langue_des_reponses("de", "de-DE") == "fr"


def test_chaque_gabarit_formule_est_au_catalogue():
    """`formuler` retombe sur le français sans un mot (#3298) : ce test dit ce qui manquerait
    au catalogue — chaque appel à gabarit littéral, dans la section qu'il nomme (`courriels`
    par défaut, `documents` pour un PDF, #3339), et les libellés d'intention."""
    from app.utils.email.gabarit import INTENTIONS

    appeles = {("courriels", libelle) for libelle, _fond, _couleur in INTENTIONS.values()}
    for module in modules_app(minimum=100):
        for noeud in ast.walk(module.arbre):
            if (
                isinstance(noeud, ast.Call)
                and getattr(noeud.func, "id", None) in ("formuler", "formuler_selon_nombre")
                and noeud.args
                and isinstance(noeud.args[0], ast.Constant)
            ):
                #  `formuler_selon_nombre(singulier, pluriel, n, langue, section)` : deux
                #  gabarits, et la section un cran plus loin (#3392).
                selon_nombre = noeud.func.id == "formuler_selon_nombre"
                gabarits = [a.value for a in noeud.args[: 2 if selon_nombre else 1]]
                rang_section = 4 if selon_nombre else 2
                section = "courriels"
                if len(noeud.args) > rang_section:
                    section = getattr(noeud.args[rang_section], "value", None)
                for mot in noeud.keywords:
                    if mot.arg == "section":
                        section = getattr(mot.value, "value", None)
                #  Une section passée par une variable se relit à la main : la nommer.
                assert section in messages_api.SECTIONS, (
                    f"{module.rel}:{noeud.lineno} : section de `formuler` illisible"
                )
                appeles.update((section, gabarit) for gabarit in gabarits)
    assert len(appeles) >= 10, f"relevé trop maigre : {sorted(appeles)}"
    manquants = sorted(
        (section, gabarit)
        for section, gabarit in appeles
        if gabarit not in messages_api.catalogue(section).par_phrase
    )
    assert not manquants, f"gabarits absents de leur section du catalogue : {manquants}"
