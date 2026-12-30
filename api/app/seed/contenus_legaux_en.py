"""Mentions légales et politique de confidentialité — la version ANGLAISE du gabarit (#3303).

🔴 **Servie seulement telle que Philippe l'a relue et acceptée** (#3303) : la porte est
`utils/textes_legaux/traductions.TRADUCTIONS_RELUES`, par empreinte. C'est une
traduction de COURTOISIE : la version française (`contenus_legaux.py`) fait foi, et rien ne
dit jamais qu'un juriste a relu celle-ci.

Il traduit le gabarit français tel qu'il est composé, et se compose des mêmes constantes :
une durée, un délai ou un nom de licence recopié en clair divergerait au premier
changement de la purge. 🔒 `test_textes_legaux_langues.py` exige les mêmes champs, les
mêmes balises et les mêmes nombres que le français : une puce ajoutée au français sans sa
traduction le fait échouer. Une retouche du français referme aussi la porte d'une
traduction relue (son empreinte change) : la traduire, puis la faire relire.

La marque « À RENSEIGNER » reste écrite en français : elle s'adresse à l'administrateur de
la copropriété, et le constat de relecture la compte (`champs.A_RENSEIGNER`).
"""

from app.seed import contenus_legaux_accord as accord
from app.seed import contenus_legaux_anonyme as anonyme
from app.seed import contenus_legaux_appareils as appareils
from app.seed import contenus_legaux_arrivee as arrivee
from app.seed.contenus_legaux_depart import DATE_AU_JOURNAL_EN, DEPART_DE_LA_RESIDENCE_EN
from app.seed import contenus_legaux_vente as vente
from app.seed.contenus_legaux_assistant import A_RENSEIGNER_EN, ASSISTANT_EN
from app.seed.contenus_legaux_conservation import CODE_CONNEXION_APP_EN, JETONS_RAFRAICHISSEMENT_EN
from app.seed.contenus_legaux_conservation_donnees import CONSERVATION_DONNEES_EN
from app.seed.contenus_legaux_bases import (
    BASES_LEGALES_EN,
    COURRIELS_EN,
    LISTE_DES_DROITS_EN,
    OPPOSITION_EN,
)
from app.seed.contenus_legaux_cookies import COOKIES_EN
from app.seed.contenus_legaux_destinataires import (
    CONSERVATION_BAUX_EN,
    CONSERVATION_HISTORIQUE_LOCATIONS_EN,
    LEURS_DROITS_EN,
    PERSONNES_SANS_COMPTE_EN,
)
from app.seed.contenus_legaux_durees import DUREES_ANNONCEES_EN
from app.seed.contenus_legaux_notifications import NOTIFICATIONS_PUSH_EN
from app.seed.contenus_legaux_sauvegardes import (
    COPIES_HORS_SITE_GARDEES,
    EXPORTS_GARDES,
    SERVEUR_DE_SECOURS_EN,
    VERSIONS_SAUVEGARDE,
)
from app.seed.contenus_legaux_badges import (
    CONSERVATION_DEMANDES_DE_BADGE_EN,
    DEMANDES_DE_BADGE_EN,
)
from app.seed.contenus_legaux_materiel import (
    CLES_ET_MATERIEL_EN,
    CONSERVATION_CLES_ET_MATERIEL_EN,
    DETENTEURS_EN,
)
from app.seed.contenus_legaux_personnes_exterieures import (
    CONSERVATION_PERSONNES_EXTERIEURES_EN,
    PERSONNES_EXTERIEURES_EN,
)
from app.utils.courriel_journal import CONSERVATION_RELEVES_JOURS
from app.utils.dates_fr import duree_conservation
from app.utils.delais_rgpd import DELAI_TRAITEMENT_DEMANDE_JOURS
from app.utils.erreurs_navigateur import CONSERVATION_JOURS as CONSERVATION_MESURES_JOURS
from app.utils.maintenance import CONSERVATION_COURRIELS_JOURS
from app.utils.plateforme import (
    DEPOT_SOURCE,
    LICENCE_SPDX,
    LICENCE_URL,
    NOM_PLATEFORME,
    SITE_PLATEFORME,
)
from app.utils.purge_comptes.regles import (
    DELAI_ATTENTE_MOIS,
    DELAI_AVANT_SUPPRESSION_JOURS,
    DELAI_REFUS_JOURS,
    INACTIVITE_ANS,
)
from app.utils.purge_notifications import CONSERVATION_JOURS as CONSERVATION_NOTIFICATIONS_JOURS
from app.utils.remontees_bug.contrat import CONSERVATION_JOURS as CONSERVATION_SIGNALEMENTS_JOURS
from app.utils.push.appareils import ABANDON_JOURS
from app.utils.telemetry_aggregation import (
    RETENTION_DAILY_JOURS,
    RETENTION_EVENEMENTS_JOURS,
    RETENTION_MONTHLY_JOURS,
)

_LIEN = 'target="_blank" rel="noopener noreferrer"'


def _duree(jours: int) -> str:
    return duree_conservation(jours, "\xa0", "en")


def _jours(nombre: int) -> str:
    """Un nombre de jours écrit tel quel, comme le français l'écrit (sans le ramener en mois)."""
    return f"{nombre}\xa0days"


_MARQUE_MODELE = (
    f"<p><em>Template text supplied with the {NOM_PLATEFORME} software, to be reviewed by "
    "a lawyer: the co-owners' legal entity reviews, completes and adapts it before "
    "committing to it.</em></p>"
)

_SYNDICAT = (
    "the <strong>co-owners' legal entity (syndicat des copropriétaires) of the "
    "[[copropriete]] residence</strong>, [[adresse_copropriete]]"
)

_MENTIONS = (
    _MARQUE_MODELE + "<h2>Publisher of the service</h2>"
    f"<p>This site is published by {_SYNDICAT}, represented by its managing agent (syndic), "
    "[[syndic]] ([[adresse_syndic]]).</p>"
    "<h2>Publication director (directeur de la publication)</h2>"
    "<p>The managing agent, [[syndic]], as the legal representative of the co-owners' "
    "legal entity.</p>"
    "<h2>Hosting provider</h2>"
    "<p>[[hebergeur]] — country where the data is stored: [[pays_donnees]].</p>"
    "<p>The service is operated, on behalf of the legal entity, by [[operateur]] "
    "([[adresse_operateur]], [[contact_operateur]]), its processor within the meaning of the "
    "GDPR — see the privacy policy.</p>"
    "<h2>Intellectual property</h2>"
    f'<p>This site is served by <a href="{SITE_PLATEFORME}" {_LIEN}>{NOM_PLATEFORME}</a>, '
    "<strong>free software</strong> distributed under the "
    f'<a href="{LICENCE_URL}" {_LIEN}>GNU Affero General Public License, version 3 or later</a> '
    f"({LICENCE_SPDX}). Anyone may use, study, modify and redistribute it, including for "
    "commercial purposes, provided they publish their modifications under the same licence — "
    "including when they run it as an online service. Its "
    f'<a href="{DEPOT_SOURCE}" {_LIEN}>source code</a> is published; that of the version in '
    "service can be reached from the footer of every page.</p>"
    "<p>Content published in the application remains the property of its respective "
    "authors.</p>"
    "<h2>Liability</h2>"
    "<p>The publisher strives to provide accurate and up-to-date information. It cannot be "
    "held liable for errors or omissions in the information published.</p>"
    "<h2>Contact</h2>"
    "<p>For any question about the site, its content or your data: [[contact]]. Registered "
    "residents may also write from the application's messaging.</p>"
)

_COLLECTE = (
    "<h2>2. Data collected</h2><ul>"
    "<li><strong>Identification data:</strong> surname, first name, e-mail address, telephone "
    "(optional).</li>"
    "<li><strong>Residence data:</strong> associated unit(s) (lots), block, co-ownership "
    "shares (tantièmes).</li>"
    "<li><strong>Usage data:</strong> tickets submitted, messages exchanged, documents "
    "downloaded.</li>"
    "<li><strong>Technical data:</strong> authentication tokens (HttpOnly cookies), login "
    "date; and, if you add a <strong>passkey</strong> to your account, its public key, the "
    "name you give it and the date it was last used. Your fingerprint, your face or your "
    "device's code <strong>never leave the device</strong>: the site never receives them.</li>"
    + appareils.APPAREILS_RELIES_EN
    + "<li><strong>Photos and attachments:</strong> images and documents you upload to a "
    "ticket, a news item, a classified ad or a contract. Photo metadata (EXIF, including "
    "geolocation) is <strong>removed</strong> on upload.</li>"
    "<li><strong>Photos of the basements:</strong> the co-owners' council (conseil syndical) may "
    "upload photos of the basements and of their parking spaces to the unit plan. Only the "
    "co-owners' council and the administration see them. They are taken so as to avoid number "
    "plates and people, but are "
    "not blurred. They are kept until the co-owners' council removes them, which deletes the "
    "file. You can ask for the removal of a photo showing your vehicle or yourself by writing "
    "to the address given in point 1.</li>"
    "<li><strong>Access devices:</strong> Vigik access fobs and car park remote controls, with "
    "their holder and the unit they are attached to.</li>"
    + CLES_ET_MATERIEL_EN
    + DEMANDES_DE_BADGE_EN
    + "<li><strong>Internal audience measurement (telemetry):</strong> "
    + anonyme.COLLECTE_EN
    + " no advertising and does not leave the application. You "
    "can <strong>refuse</strong> it and <strong>erase</strong> your history from "
    "<em>My profile</em>, section <em>Your rights (GDPR)</em>.</li>"
    "<li><strong>Technical errors encountered on screen:</strong> the type of error and the "
    "page where it occurs, counted per day <strong>without being linked to your "
    f"account</strong> and kept for {_duree(CONSERVATION_MESURES_JOURS)}. They are used to "
    "fix failures nobody reports.</li>"
    "<li><strong>Screen display times:</strong> the time taken to open the site, to move "
    "from one screen to another and to display its data, per page, measured in your browser "
    "<strong>without being linked to your account</strong> and kept for "
    f"{_duree(CONSERVATION_MESURES_JOURS)}. They are used to know which screens are slow.</li>"
    "<li><strong>Notification that brings you here:</strong> when you open the site from an "
    "e-mail or from the residence's WhatsApp group, the link carries that channel — and, "
    "for an e-mail, its type —, never your address or your identity. It is attached to the "
    "page viewed, like the rest of the audience measurement linked to your account, and "
    f"kept for {_duree(RETENTION_EVENEMENTS_JOURS)}. It is used to know which notifications "
    "bring people in. Refusing audience measurement also stops it.</li>"
    "<li><strong>Access used and type of device:</strong> for each page viewed, whether you "
    "opened it from the website or from the application (iPhone, Android), and the type of "
    "device: phone, tablet, computer, television, watch — never the device model, its "
    "system version or an identifier specific to it. They are attached to the page viewed, "
    "like the rest of the audience measurement linked to your account, and kept with it. "
    "They are used to know how the site and the application are used. If you refuse, "
    "they are only counted per day, without being linked to your account or to the page.</li>"
    "<li><strong>Forms opened and sent:</strong> for a few forms (creating a case, "
    "replying, voting, uploading a document), the number of times they are opened and then "
    "sent, counted per day <strong>without being linked to your account</strong> and "
    f"without anything you enter in them, kept for {_duree(CONSERVATION_MESURES_JOURS)}. It "
    "is used to spot forms that discourage.</li>"
    "<li><strong>Security log:</strong> refused logins, changes of password, address or "
    "role, bans and decisions on an account, with the <strong>identifier</strong> of the "
    f"account concerned — never its address or a password.{DATE_AU_JOURNAL_EN} "
    "It is used to trace the origin of suspicious access. It is written in the server's "
    "technical logs, which are rotated by size and at each update of the application.</li>"
    + PERSONNES_SANS_COMPTE_EN.replace(
        LEURS_DROITS_EN, vente.ACHETEUR_SANS_COMPTE_EN + LEURS_DROITS_EN
    )
    + PERSONNES_EXTERIEURES_EN
    + vente.VENTE_D_UN_LOT_EN
    + arrivee.ARRIVEE_RECENTE_EN
    + "</ul>"
)

_FINALITES = (
    "<h2>3. Purposes and legal bases</h2><ul>"
    + BASES_LEGALES_EN.replace(*DETENTEURS_EN)
    + COURRIELS_EN
    + "<li><strong>Reviews of the application</strong> — a review (rating, title, text) can be "
    "read by its author and by the co-owners' council. If it has at least 4 "
    "stars and its author <strong>expressly</strong> agrees — Yes or No, with no default "
    "answer —, it can also be read by every account of the co-owned building and may appear on "
    "the <strong>software's presentation website</strong>, once selected by the website "
    "administrator, with the first name, the initial of the surname and the role of its author, "
    "and nothing else — basis: consent (Article\xa06(1)(a)), which can be withdrawn at any time "
    "from the Feedback tab. The review is deleted with its author's account.</li>"
    + anonyme.BASE_EN
    + "</ul>"
)

_DESTINATAIRES = (
    "<h2>4. Recipients</h2><p>Each person reads only what their role opens to them:</p><ul>"
    "<li><strong>the co-owners' council and the administrator</strong> access the data needed "
    "to manage the co-owned building;</li>"
    "<li><strong>the other accounts of the co-owned building</strong> can read your name, and "
    "what you publish for them: a case, with your name and your block; a news item, with "
    "your name; a classified ad, with your name and your e-mail address, unless you untick "
    "that option; a reply or a comment, with your name, your block and your capacity "
    "(co-owner, tenant…); a review you agreed to publish. They also read the announcement "
    "of your arrival if it is published (name, block, floor if given, and the name of the "
    "previous occupant). The co-owners' council may publish it for a new tenant, even without "
    "an account (name and block only). When you arrive, it may also send a welcome message to "
    "the residence's messaging group (name and block only), unless you ask it not to. "
    "They also read the directory of the co-owners' council (name, block, floor, "
    "photo) and that of the managing agent, with its contact details;</li>"
    "<li><strong>your tenant</strong> reads your name, your e-mail address and your telephone "
    "number; a co-owner who records a lease can find a tenant's account by name or by "
    "address, the address being shown to them only in masked form;</li>"
    "<li><strong>a delegation</strong> lets the carer read what the person they help "
    "reads.</li></ul><p>Outside these cases, your e-mail address and your telephone number are "
    "shown "
    "to no other resident. The operator named in point 1 and the hosting provider have only technical "
    "access to them, solely to run the service. The data is neither given nor sold to third "
    "parties, nor commercially exploited, nor used for advertising purposes.</p>"
    "<p>This sentence refers to <strong>giving or selling</strong> data and to its "
    "<strong>commercial exploitation</strong>: there is none. It does not mean that no data "
    "leaves the application — the <strong>technical "
    "processors</strong> named below receive some, solely to run the service.</p>"
    "<p><strong>Hosting and routing.</strong> The data is stored by [[hebergeur]] — country "
    f"where the data is stored: [[pays_donnees]]. {A_RENSEIGNER_EN} if a technical "
    "intermediary (CDN, proxy, DNS resolver) relays connections: name it and say where it "
    "operates from, or remove this sentence. A relay outside the EU processes at least the "
    "visitors' IP addresses, and keeping silent about it would make this paragraph "
    "inaccurate. If it terminates the encryption of connections (HTTPS) before relaying them "
    "to the server, it also sees their content pass through — pages, documents sent or "
    "downloaded, login cookies —, and the paragraph must say so.</p>"
)

_TIERS = (
    "<p><strong>Third-party services that receive data.</strong> Seven functions pass "
    "information through a third-party service when they are enabled — which the "
    "administrator decides case by case:</p><ul>"
    "<li><strong>Broadcast on an instant messaging service</strong> — when a publication is "
    "broadcast to the residence's group, its title, its text and, where applicable, "
    "<strong>a photo</strong> are sent to the service hosting that group (WhatsApp, a Meta "
    "service). That service's terms then apply to the message. "
    f"{A_RENSEIGNER_EN} whether this broadcast is active on this instance, and to which "
    "group.</li>"
    + ASSISTANT_EN
    + "<li><strong>E-mail routing</strong> — notifications are sent through an e-mail "
    "sending service, which therefore processes the recipient's address and the content of "
    f"the message. {A_RENSEIGNER_EN}: which one.</li>"
    "<li><strong>E-mail reception</strong> — replies to notifications and e-mails forwarded "
    "to the site arrive in a mailbox hosted by an e-mail provider, which the application "
    "checks regularly; that service keeps the messages received according to its own "
    f"rules. {A_RENSEIGNER_EN}: which one.</li>"
    + NOTIFICATIONS_PUSH_EN
    + "<li><strong>Bug reports to the publisher</strong> — a service off by default, which the "
    "administration can enable. When a case in the “Bug” category is created, its title and "
    "description, the name of the residence, the software version, the <strong>role</strong> "
    "of its author (resident, co-owners' council…), its date, its link and the number of its "
    "attachments are sent to the <strong>publisher of the CoproFirst software</strong>, which "
    "records them in a private repository hosted by <strong>GitHub, Inc.</strong> (United "
    "States), to analyse and fix the defect. To sort the issues received and prepare bug "
    "fixes, the publisher has each of them, replies included, read by a language model from "
    "<strong>Anthropic "
    "PBC</strong> (United States), separate from the co-owned building's writing assistant; "
    "Anthropic processes this text under its own terms. <strong>Neither the author's name nor "
    "address, "
    "nor the attachments</strong> are sent; the description is sent as it was written: do not "
    "put personal data in it. Of the attached images, only a <strong>description</strong> "
    "goes, written by the site's AI assistant when the administration has enabled that use, "
    "with the instruction not to copy any name or contact details into it. The publisher may "
    "ask you a question in the case; "
    "<strong>the replies you write there</strong> are sent to them in the same way, without "
    "your name. The issue is <strong>deleted from the repository "
    f"{_duree(CONSERVATION_SIGNALEMENTS_JOURS)} after its creation</strong>, or "
    "earlier at your request to the site's administration.</li>"
    "<li><strong>Sign in with Google or Apple</strong> — offered if the operator of the server "
    "has enabled it, never mandatory. If you choose it, your browser opens the page of "
    "<strong>Google</strong> or <strong>Apple</strong>, which learns that you are signing in to "
    "this site and when, and processes this information under its own rules. This site receives "
    "an <strong>identifier</strong>, which it keeps with your account along with the date of the "
    "link and the date it was last used; and your <strong>e-mail address</strong>, used only to "
    "pre-fill the registration form. Your Google or Apple password is never sent to it, and it "
    "asks for neither your photo nor your contacts. During this round trip, your browser keeps "
    "a technical code, deleted afterwards. You can remove this link from your profile; it is "
    "deleted with your account.</li></ul>"
)

_CONSERVATION = (
    "<h2>5. Retention period</h2><ul><li>Account data: an account that can log in and "
    f"remains <strong>{INACTIVITE_ANS}\xa0years without logging in</strong> receives a "
    "warning by e-mail, then it is <strong>deleted "
    f"{DELAI_AVANT_SUPPRESSION_JOURS}\xa0days later</strong> with the data attached to it, "
    "unless it has logged in again in the meantime. Administration accounts are not deleted "
    f"automatically; a refused account is deleted <strong>{DELAI_REFUS_JOURS} days</strong> "
    f"after the refusal, a deactivated account <strong>{INACTIVITE_ANS} years</strong> after "
    "its deactivation, and a registration left unanswered by the administration "
    f"<strong>{DELAI_ATTENTE_MOIS} months</strong> after the request — without a warning by "
    "e-mail, since none of these accounts can log in. Deleting an account, automatically or "
    "on request, does not delete what it contributed to community life — cases and their "
    "follow-up, documents, rules, polls and votes, ideas, Community replies, contractor "
    "ratings: these remain with the co-owned building, the person's name being replaced by "
    "“Previous resident”. Their classified ads, delegations and requests go with the account. "
    "What each person "
    "wrote is not changed. A name or an e-mail address may therefore remain, for example in a "
    "signature, a title, a summary, the announcement of an arrival, the line “Mail reçu de …” "
    "(“E-mail received from …”) of some e-mails, or on a "
    "case opened in the person's name. To have a passage that identifies you removed, write to the address "
    "given in point\xa01.</li>"
    + JETONS_RAFRAICHISSEMENT_EN
    + CODE_CONNEXION_APP_EN
    + "<li>Backups: a copy of the database and of the uploaded files is made every day, and "
    f"each server keeps the <strong>{VERSIONS_SAUVEGARDE}\xa0most recent</strong> — a number "
    "the administration can set —, then replaces them. Full exports of the co-owned "
    "building, made at the administration's request, keep only the "
    f"<strong>{EXPORTS_GARDES}\xa0most recent</strong>, and the off-site copy that the "
    "person in charge of the site takes of the backups, the "
    f"<strong>{COPIES_HORS_SITE_GARDEES}\xa0most recent</strong> by default. Data deleted "
    "from the application remains in these copies until they are replaced.</li>"
    + SERVEUR_DE_SECOURS_EN
    + "</ul><ul>"
    "<li>Audience measurement: detailed events "
    f"<strong>{_duree(RETENTION_EVENEMENTS_JOURS)}</strong>; then, for "
    f"<strong>{_duree(RETENTION_DAILY_JOURS)}</strong>, only the months in which your "
    "account visited — neither page nor time —, and aggregates without an account, per day "
    f"for {_duree(RETENTION_DAILY_JOURS)} and per month for "
    f"{_duree(RETENTION_MONTHLY_JOURS)}. Erasure requested from your profile is immediate "
    "and covers everything.</li>"
    "<li>Day of your last visit: <strong>a single day</strong>, neither page nor time, to "
    "spot accounts that no longer visit; erased after "
    f"<strong>{duree_conservation(RETENTION_DAILY_JOURS, ' ', 'en')}</strong> without a "
    "visit. " + accord.VISITE_EN + " erasure requested from "
    "your profile removes it too.</li>"
    "<li>History of e-mails sent: kept "
    f"<strong>{_duree(CONSERVATION_COURRIELS_JOURS)}</strong> to keep track of notifications, "
    "then <strong>deleted automatically</strong>. Earlier erasure can be obtained on request "
    "at the address in point\xa01.</li>"
    + DUREES_ANNONCEES_EN
    + "<li>Log of replies received by e-mail: sender's address, subject, date and outcome — "
    "added to the case, refused, set aside or to be filed —, <strong>never the text of the "
    "message</strong>, except for an authenticated message from a known correspondent that "
    "cannot be matched to any case: it is kept in full, attachments included, until the "
    "co-owners' council "
    "files it in a case or sets it aside, then erased. Kept "
    f"<strong>{CONSERVATION_RELEVES_JOURS} days</strong> to check that a reply was indeed "
    "received, then <strong>deleted automatically</strong>.</li>"
    "<li>Application notifications: a <strong>read</strong> notification is kept "
    f"<strong>{_jours(CONSERVATION_NOTIFICATIONS_JOURS)}</strong> after its creation, then "
    "<strong>deleted automatically</strong>; an unread notification remains until you read "
    "or delete it. A phone's registration for notifications is removed at logout, "
    f"{appareils.SESSIONS_FERMEES_EN}, when your account is deactivated or deleted, and after "
    f"<strong>{_jours(ABANDON_JOURS)}</strong> without the "
    "application renewing it. The access that lets the phone read the latest alert is erased "
    f"with this registration; it stops working no later than {_jours(ABANDON_JOURS)} after it "
    "was created, and is then erased.</li>"
    + CONSERVATION_BAUX_EN
    + CONSERVATION_HISTORIQUE_LOCATIONS_EN.removesuffix("</li>")
    + vente.BAIL_D_UN_LOT_VENDU_EN
    + "</li>"
    + vente.CONSERVATION_VENTES_EN
    + arrivee.CONSERVATION_ARRIVEE_EN
    + DEPART_DE_LA_RESIDENCE_EN
    + CONSERVATION_PERSONNES_EXTERIEURES_EN
    + CONSERVATION_CLES_ET_MATERIEL_EN
    + CONSERVATION_DEMANDES_DE_BADGE_EN
    + CONSERVATION_DONNEES_EN
    + "</ul>"
)

_DROITS_ET_COOKIES = (
    "<h2>6. Your rights</h2><p>Under the GDPR you have the rights of access (Article\xa015), "
    "rectification (Article\xa016), erasure (Article\xa017), "
    + vente.LIMITATION_EN
    + LISTE_DES_DROITS_EN
    + " and withdrawal of consent (Article\xa07(3)). To exercise them, write to the "
    "address given in point 1 — this channel must remain open even without an account, "
    "including after its deletion. Account holders may also use the application's "
    "messaging, export and erase their data from their profile, and "
    "<strong>delete their account</strong> there: erasure is immediate. From "
    "a version of the mobile app that does not offer this yet, the request is handled by the "
    f"residence's administration within {_jours(DELAI_TRAITEMENT_DEMANDE_JOURS)} at most. In "
    "the event of a dispute: the <strong>CNIL</strong> (the French data protection authority) — "
    "www.cnil.fr.</p>" + OPPOSITION_EN + COOKIES_EN
)

_POLITIQUE = (
    _MARQUE_MODELE + "<h2>1. Data controller</h2>"
    f"<p>The data controller is {_SYNDICAT}, represented by its managing agent (syndic), "
    "[[syndic]]. Any request concerning your data should be sent to [[contact]] — an address "
    "that can "
    "be reached <em>without an account</em>, because a right to erasure is often exercised "
    "after the account has been deleted.</p>"
    "<p><strong>Processor.</strong> The application is hosted and maintained on behalf of "
    "the legal entity by [[operateur]] ([[adresse_operateur]]), under a data processing "
    "agreement (Article\xa028 of the GDPR). The operator processes the data only on the "
    "legal entity's instructions and to run the service — backup, security, updates, "
    "restoration —, accesses it only when one of these operations requires it, and passes "
    "on to the legal entity any request from a data subject that reaches it.</p>"
    + _COLLECTE
    + _FINALITES
    + _DESTINATAIRES
    + _TIERS
    + _CONSERVATION
    + _DROITS_ET_COOKIES
)

DEFAULT_LEGAL_EN = {
    "mentions_legales": _MENTIONS,
    "politique_confidentialite": _POLITIQUE,
}
