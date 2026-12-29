"""Instance partagée du rate limiter (slowapi), et les limites par **intention**.

## Pourquoi des constantes, et pas des chaînes dans les décorateurs (#1027)

Les onze limites du projet étaient des chaînes littérales posées route par
route : `"5/minute"` cinq fois, `"3/minute"` deux fois… Un littéral répété ne dit
pas *pourquoi* il vaut cinq, donc personne ne sait s'il faut le suivre en posant
une nouvelle route — et deux routes de même nature finissent avec deux plafonds
différents sans que ce soit une décision.

`.claude/skills/security-audit` recopiait par ailleurs le tableau de ces valeurs.
Une liste recopiée diverge à la première route ajoutée : la skill renvoie
désormais ici.

## Deux constantes peuvent partager une valeur — c'est le but

`LIMITE_SESSION` et `LIMITE_PREFERENCE` valent toutes deux `10/minute`
aujourd'hui. Ce n'est pas une duplication à fusionner : ce sont deux
intentions distinctes, qui doivent pouvoir **divergrer** le jour où l'une des
deux se révèle mal réglée. Les fusionner reviendrait à décider d'avance qu'elles
bougeront ensemble.

⚠️ Aucune valeur n'a été modifiée en introduisant ces noms : chaque route garde
exactement le plafond qu'elle avait. Renommer et rerégler sont deux gestes.
"""

import logging

from fastapi import HTTPException, Request
from limits import parse, parse_many
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.utils.reseau import reseau


#  🔴 PAR VISITEUR depuis #1300 (25/09/2026) : `get_remote_address` lit l'adresse
#  qu'uvicorn a établie (`--proxy-headers`, depuis ce que Caddy transmet). Avant,
#  toutes les requêtes portaient l'adresse de Caddy : un seul seau pour tout le
#  site, et un attaquant qui épuisait `/auth/login` bloquait tous les résidents.
#  Les valeurs ci-dessous n'ont pas changé : elles valent désormais par adresse.
#
#  Un visiteur IPv6 est son réseau, pas l'une de ses adresses (`utils/reseau`).
#
#  PAR ROUTE (`key_style="endpoint"`) : par défaut, slowapi compte par chemin reçu, et
#  une route à paramètre avait autant de plafonds que d'adresses. Mesuré avant de changer,
#  du 08 au 24/12/2026 (79 966 requêtes) : aucune route limitée à paramètre ne dépasse un
#  appel par minute, tous visiteurs confondus, et les fichiers, 25 — aucune valeur n'a
#  donc bougé. 🔒 `test_limite_par_route.py`.
def visiteur(request: Request) -> str:
    return reseau(get_remote_address(request))


limiter = Limiter(key_func=visiteur, key_style="endpoint")


def il_en_reste(limite: str, *cles: str, cout: int = 1) -> bool:
    """La limite de ces clés laisse-t-elle encore passer `cout` ? Ne compte rien."""
    if not limiter.enabled:
        return True
    return all(limiter.limiter.test(une, *cles, cost=cout) for une in parse_many(limite))


def compter(limite: str, *cles: str, cout: int = 1) -> bool:
    """Compte `cout` sous ces clés — un compte, un destinataire —, et rend `False` sans rien
    compter si la limite est atteinte. En mémoire, comme celles des routes : un redémarrage
    de l'API remet à zéro, et rien ne se garde de la personne."""
    if not limiter.enabled:
        return True
    if not il_en_reste(limite, *cles, cout=cout):
        return False
    for une in parse_many(limite):
        limiter.limiter.hit(une, *cles, cost=cout)
    return True


def oublier(limite: str, *cles: str) -> None:
    """Remet à zéro ce que ces clés ont compté."""
    for une in parse_many(limite):
        limiter.limiter.clear(une, *cles)


def compter_par_compte(limite: str, intention: str, compte_id: int, cout: int = 1) -> bool:
    """`compter`, par COMPTE : la même limite d'où qu'il se connecte."""
    from app import contexte  # différé : `contexte` précède les utilitaires

    return compter(limite, intention, contexte.courante().identifiant, str(compte_id), cout=cout)


def _sans_adresse_ni_chemin(ligne: logging.LogRecord) -> bool:
    """À chaque 429, slowapi écrit l'adresse du client et le chemin REÇU, jeton compris, et
    son journal remonte à celui de l'API : il n'en reste que la limite atteinte (#3900).
    🔒 `test_journal_acces.py`, sur le vrai slowapi."""
    if str(ligne.msg).startswith("ratelimit ") and ligne.args:
        ligne.msg, ligne.args = "Limite de débit atteinte : %s", ligne.args[:1]
    return True


logging.getLogger("slowapi").addFilter(_sans_adresse_ni_chemin)

#: Une requête qui soumet un **secret devinable** — mot de passe, jeton de
#: réinitialisation, jeton de vérification d'adresse. C'est la limite qui
#: transforme une attaque par force brute en attaque impraticable : c'est donc la
#: seule dont l'absence est un défaut de sécurité, et non une imprudence.
LIMITE_SECRET_EPROUVE = "5/minute"


def compter_tentative_secret(request: Request) -> None:
    """La limite des secrets, comptée sur la TENTATIVE qui éprouve un secret — 429 au-delà.

    Pour une route qui n'éprouve un secret que dans UN cas : le profil et la fiche d'un
    compte ne présentent le mot de passe de qui agit qu'à un changement d'adresse. Limiter
    la route entière bloquerait un administrateur qui corrige plusieurs fiches d'affilée,
    sans rien éprouver (décision du 23/11/2026, aucune régression) ; la tentative, elle,
    se compte par visiteur, comme le ferait `@limiter.limit(LIMITE_SECRET_EPROUVE)`.
    🔒 `test_limites_debit_auth.py` exige l'une ou l'autre forme.
    """
    if limiter.enabled and not limiter.limiter.hit(
        parse(LIMITE_SECRET_EPROUVE), "tentative_secret", visiteur(request)
    ):
        raise HTTPException(429, "Trop de tentatives : réessayez dans une minute.")


#: Le **défi** d'une passkey (`auth/passkeys_defis`, #3775) : public pour la connexion, et
#: il ÉCRIT une ligne. Aucun secret ne s'y éprouve — le défi ne vaut rien sans la clé
#: privée de l'appareil — : la limite borne la table, que chaque tirage vide de ses défis
#: échus. Une personne en tire un par tentative ; dix par minute laissent recommencer.
LIMITE_DEFI_PASSKEY = "10/minute;60/hour"

#: Une requête qui présente la **clé partagée** des tâches planifiées des nœuds
#: (`auth/cle_maintenance`). La clé n'est pas devinable comme un mot de passe : ce
#: plafond borne une rafale et la rend visible (429), sans gêner les scripts — un nœud
#: en envoie quelques-unes par passage (rapport, battement, purges), chacun sous sa
#: propre adresse. Réglé sur cette cadence, pas sur celle d'un humain.
LIMITE_CLE_PARTAGEE = "30/minute"

#: Une requête qui **fait partir un courriel** vers une adresse que l'appelant
#: choisit. Sans limite, la route sert de relais d'expédition gratuit — et c'est
#: la réputation du domaine qui paie.
LIMITE_COURRIEL_DECLENCHE = "3/minute"

#: Un courriel qu'un RÉSIDENT fait partir vers une adresse qu'il saisit — la
#: transmission d'une affaire (#1357). La limite ci-dessus, plus un plafond à
#: l'heure : trois par minute tenus une heure feraient 180 envois.
LIMITE_PARTAGE_COURRIEL = "3/minute;20/hour"

#: Le même geste, compté par COMPTE : changer de réseau n'en rend pas davantage. Une personne
#: transmet un lien de temps en temps — aucun en trois mois de relevé — ; cinquante par jour couvrent une assemblée générale.
LIMITE_PARTAGE_PAR_COMPTE = "20/hour;50/day"

#: Les courriels qu'une demande ANONYME fait partir vers un même compte : mot de passe oublié,
#: vérification d'adresse. Relevé sur trois mois (29/12/2026) : au plus quatre en une heure pour
#: une même personne. Au-delà, rien ne part, la réponse est la même, et le dernier lien
#: envoyé vaut toujours : il vit au moins la fenêtre d'une heure. D'où PAS de plafond au jour,
#: qui priverait la personne de tout lien parce qu'un autre en a demandé pour elle.
LIMITE_COURRIEL_PAR_DESTINATAIRE = "10/hour"

#: Les changements d'adresse demandés pour un même compte : chacun écrit à deux adresses.
LIMITE_CHANGEMENT_ADRESSE = "10/day"

#: Les mots de passe ratés sur une même adresse, par réseau (`auth/essais_connexion`). On en
#: rate deux ou trois avant de demander un lien ; vingt laissent une famille s'y reprendre.
LIMITE_ESSAIS_PAR_ADRESSE = "20/hour"

#: Une requête qui manipule une **session** sans éprouver de secret : rotation de
#: jeton, déconnexion.
LIMITE_SESSION = "10/minute"

#: Le **contrôle d'accès à un fichier**, que Caddy appelle une fois par fichier
#: servi.
#:
#: 🔴 Le plafond est large **par nécessité mesurée**, pas par prudence vague :
#: une galerie de vingt photos produit vingt appels en quelques secondes, et un
#: plafond de session (10/minute) aurait fait disparaître les images d'une page
#: chargée — une panne d'affichage causée par un durcissement de sécurité, et
#: attribuée à tout sauf à lui. Il protège encore d'un balayage massif, qui se
#: compte en milliers.
LIMITE_CONTROLE_FICHIER = "300/minute"

#: La **lecture de ses propres données** par un compte connecté : son profil, ses
#: demandes. Appelée à chaque chargement d'écran, parfois plusieurs fois.
LIMITE_LECTURE_AUTHENTIFIEE = "60/minute"

#: L'**export** ou l'**effacement** des données personnelles d'un compte — sa
#: télémétrie (`routers/auth_telemetrie.py`). Une intention de conformité, pas de
#: sécurité : ces routes rendent ou détruisent des données au porteur de la
#: session, et une rafale coûte cher au serveur. Retirée le 02/10/2026 avec
#: l'identifiant de la télémétrie (#1545), rétablie le même jour avec lui.
LIMITE_DONNEES_PERSONNELLES = "5/minute"

#: La **recherche d'une personne** parmi les comptes — un bailleur qui cherche son
#: locataire (#2153). Elle se lance au clic, jamais à la frappe : vingt par
#: minute ne gênent personne, et bornent un balayage alphabétique de l'annuaire.
#: La DÉSIGNATION du compte trouvé — créer ou corriger un bail — porte la même
#: intention (claude-config#656) : vingt baux posés ou corrigés par minute restent
#: hors d'atteinte d'un bailleur.
LIMITE_RECHERCHE_DE_PERSONNES = "20/minute"

#: Le **dépôt d'un fichier** par un compte connecté — photo, pièce jointe, avatar
#: (#2164). Chaque dépôt occupe le disque et la mémoire du Raspberry Pi le temps
#: d'être lu ; trente par minute couvrent largement l'ajout de photos à une
#: affaire, et bornent un remplissage.
LIMITE_TELEVERSEMENT = "30/minute"

#: Ce qu'un compte dépose dans une journée : le nombre de fichiers, et les mégaoctets écrits.
#: Mesuré sur toute la vie du site (29/12/2026) : au plus 8 fichiers et 6 Mo pour un même
#: compte dans une même journée. Soixante fois plus de fichiers, et cent soixante fois plus de
#: place ; la relève des courriels et les tâches de fond n'y comptent pas.
LIMITE_FICHIERS_PAR_COMPTE = "500/day"
LIMITE_MEGAOCTETS_PAR_COMPTE = "1000/day"

#: Les demandes de badge d'un compte : chacune sonne et écrit à tout le conseil. Une seule en
#: deux mois d'usage ; vingt par heure laissent un bailleur en faire une par lot.
LIMITE_COMMANDE_ACCES = "20/hour"

#: Rendre un lot, le retirer, commenter un bail (#4055) : des gestes rares, dont chacun laisse
#: une ligne gardée trois ans, et dont le premier sonne la cloche du bailleur.
LIMITE_COMMENTAIRE_LOCATION = "10/minute"

#: Le basculement d'une **préférence** du compte.
LIMITE_PREFERENCE = "10/minute"

#: Une **collecte** que le navigateur émet tout seul et qui ÉCRIT en base : la
#: mesure d'audience (`POST /telemetry/collect`), publique.
#:
#: 🔴 Elle s'appelait `LIMITE_JOURNAL` et valait `60/minute`, sans plafond
#: journalier : avec 50 événements par appel, 3 000 lignes par minute et par
#: adresse, sur un Raspberry Pi (#1597, 02/10/2026). Le client du
#: site envoie un lot toutes les 30 secondes au plus, plus un au changement
#: d'onglet : 10 par minute reste hors d'atteinte d'une visite, et 500 par jour
#: couvre plus de quatre heures d'usage continu. Au-delà, ce n'est pas le site
#: qui envoie.
LIMITE_COLLECTE_AUDIENCE = "10/minute;500/day"

#: Une **lecture publique**, sans secret ni écriture : la liste des bâtiments que
#: le formulaire d'inscription affiche. La limite n'y protège rien d'autre que le
#: serveur, d'où un plafond large.
LIMITE_LECTURE_PUBLIQUE = "60/minute"

#: Un **document rendu en PDF** à la demande : une fiche, le manuel, un compte rendu. Un
#: rendu occupe un cœur du Raspberry Pi de deux à vingt secondes : à la main, on en ouvre
#: quelques-uns par minute ; vingt laissent le conseil imprimer une série de fiches. Combien
#: se rendent EN MÊME TEMPS, c'est `utils/tours` qui le dit.
#: 🔒 `tests/test_limite_rendu_pdf.py` l'exige de toute route qui atteint `html_to_pdf`.
LIMITE_RENDU_PDF = "20/minute"

#: Un appel qui **se facture** : le fournisseur d'IA (`utils.llm.demander`) —
#: synthèse de contrat, assistant de description, test de configuration.
#: Ailleurs une requête en trop coûte du CPU ; ici un double-clic, une tempête
#: de réessais, un onglet qui se recharge se lisent sur une facture (#1299).
#:
#: ⚠️ C'est un garde-BOUCLE, pas un plafond de dépense : il ne connaît ni le
#: prix d'un appel ni le solde. Le seul plafond qui vaille se pose sur le
#: compte du fournisseur. 10/minute reste hors d'atteinte d'un usage
#: légitime — une synthèse dure de quelques secondes à plusieurs minutes.
#: 🔒 `tests/test_limite_appel_facture.py` l'exige de TOUTE route qui atteint
#: `demander`, relevée dans le code.
LIMITE_APPEL_FACTURE = "10/minute"

#: Le CLASSEMENT à la main d'un courriel reçu (créer une affaire, verser au fil d'une
#: affaire ouverte) : il n'appelle le modèle que si l'usage est activé (mise en forme de
#: la réponse), mais c'est une décision du conseil par message, et un tri en enchaîne
#: plusieurs. Assez large pour ne jamais gêner un tri à la main, assez bas pour qu'une
#: rafale ne se paie pas (#3005, 24/11/2026).
LIMITE_CLASSEMENT_COURRIEL = "30/minute"

#: Une installation qui **s'inscrit au registre** de la référence (`registre/routeur.py`,
#: spec §4.11). Route publique, signée par la clé de l'installation : la limite
#: protège le registre d'un remplissage, pas un secret. Une installation légitime
#: s'inscrit une fois, et ne revient que pour mettre à jour son contact.
LIMITE_INSCRIPTION_INSTALLATION = "5/hour"

#: Une installation qui demande au **relais des notifications push** d'avertir un
#: appareil (`registre/relais.py`, #2494, #2789). Un envoi par appareil : une alerte à
#: toute une résidence en fait quelques centaines d'un coup. Le plafond protège le
#: relais d'un déluge ; `relais.PLAFOND_PAR_MINUTE` le double par installation.
LIMITE_RELAIS_PUSH = "600/minute"

#: Le relais des SIGNALEMENTS (`registre/relais_signalements.py`, #3734) : une réplique
#: relève toutes les dix minutes et ouvre quelques tickets par jour ; chaque geste coûte
#: un appel à GitHub. `relais_signalements.PLAFOND_PAR_MINUTE` le double par installation.
LIMITE_RELAIS_SIGNALEMENTS = "60/minute"

#: Une tentative d'**aiguillage** sur l'hôte commun d'une installation commune
#: (`installation_commune/routeur.py`, #1894) : code postal + nom, ou l'alias d'un
#: chemin `/<alias>`. Ni secret ni courriel, mais la règle « pas d'énumération »
#: (spec §4.1 bis, règle 5) : sans plafond, on essaierait les codes postaux et les
#: noms courants jusqu'à dresser la liste des copropriétés hébergées. Un résident
#: qui se trompe deux ou trois fois reste loin des deux seuils.
LIMITE_AIGUILLAGE = "10/minute;30/hour"

#: Un écran de hall qui **demande un appairage** (`POST /ecrans/appairage`, #2770) :
#: public, et il ÉCRIT une demande. Un écran légitime en demande une, et une autre
#: toutes les dix minutes si personne ne l'a confirmée ; le plafond à l'heure borne le
#: remplissage, et `appairage_ecran.DEMANDES_EN_COURS_MAX` la taille de la table.
LIMITE_APPAIRAGE = "5/minute;30/hour"

#: Un écran qui **interroge** pour savoir si son appairage est confirmé (#2770). Le
#: code d'appareil est un secret de 256 bits, que la limite ne protège pas : elle
#: protège le serveur. L'intervalle imposé est de 5 s (12 par minute) ; au-delà, le
#: serveur répond déjà `ralentir` (RFC 8628 §3.5).
LIMITE_INTERROGATION_APPAIRAGE = "30/minute"
