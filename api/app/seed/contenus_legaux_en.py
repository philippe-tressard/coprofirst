"""Mentions légales et politique de confidentialité — BROUILLON ANGLAIS du gabarit (#3303).

🔴 **Jamais servi tant qu'un juriste ne l'a pas relu** (décision de Philippe, 09/12/2026,
#3291) : la porte est `utils/textes_legaux/traductions.TRADUCTIONS_RELUES`, vide à la
livraison. La version française (`contenus_legaux.py`) fait foi.

Il traduit le gabarit français tel qu'il est composé, et se compose des mêmes constantes :
une durée, un délai ou un nom de licence recopié en clair divergerait au premier
changement de la purge. 🔒 `test_textes_legaux_langues.py` exige les mêmes champs, les
mêmes balises et les mêmes nombres que le français : une puce ajoutée au français sans sa
traduction le fait échouer. Une retouche du français referme aussi la porte d'une
traduction relue (son empreinte change) : la traduire, puis la faire relire.

La marque « À RENSEIGNER » reste écrite en français : elle s'adresse à l'administrateur de
la copropriété, et le constat de relecture la compte (`champs.A_RENSEIGNER`).
"""

from app.config import Settings
from app.seed.contenus_legaux_conservation_donnees import CONSERVATION_DONNEES_EN
from app.seed.contenus_legaux_sauvegardes import (
    COPIES_HORS_SITE_GARDEES,
    EXPORTS_GARDES,
    SERVEUR_DE_SECOURS_EN,
    VERSIONS_SAUVEGARDE,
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

_A_RENSEIGNER = "<strong>À RENSEIGNER</strong>"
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
    "<h2>Director of publication</h2>"
    "<p>The managing agent, [[syndic]], as the legal representative of the co-owners' "
    "legal entity.</p>"
    "<h2>Host</h2>"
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
    "<li><strong>Residence data:</strong> associated unit(s), block, share of common "
    "parts (tantièmes).</li>"
    "<li><strong>Usage data:</strong> tickets submitted, messages exchanged, documents "
    "downloaded.</li>"
    "<li><strong>Technical data:</strong> authentication tokens (HttpOnly cookies), login "
    "date; and, if you add a <strong>passkey</strong> to your account, its public key, the "
    "name you give it and the date it was last used. Your fingerprint, your face or your "
    "device's code <strong>never leave the device</strong>: the site never receives them.</li>"
    "<li><strong>Photos and attachments:</strong> images and documents you upload to a "
    "ticket, a news item, a classified ad or a contract. Shooting metadata (EXIF, including "
    "geolocation) is <strong>removed</strong> on upload.</li>"
    "<li><strong>Photos of the basements:</strong> the co-owners' council may upload photos of "
    "the basements and of their spaces to the unit plan. Only the co-owners' council and the "
    "administrators see them. They are taken so as to avoid number plates and people, but are "
    "not blurred. They are kept until the co-owners' council removes them, which deletes the "
    "file. You can ask for the removal of a photo showing your vehicle or yourself by writing "
    "to the address given in point 1.</li>"
    "<li><strong>Access devices:</strong> Vigik access fobs and car park remote controls, with "
    "their holder and the unit they are attached to.</li>"
    "<li><strong>Internal audience measurement (telemetry):</strong> pages viewed and "
    "actions performed, linked to your account. It is used to know which screens are used, "
    "and for nothing else: it feeds no advertising and does not leave the application. You "
    "can <strong>refuse</strong> it and <strong>erase</strong> your history from "
    "<em>My profile</em>, section <em>Your rights (GDPR)</em>.</li>"
    "<li><strong>Technical errors encountered on screen:</strong> the type of error and the "
    "page where it occurs, counted per day <strong>without being linked to your "
    f"account</strong> and kept for {_duree(CONSERVATION_MESURES_JOURS)}. They are used to "
    "fix failures nobody reports. Refusing audience measurement also stops them.</li>"
    "<li><strong>Screen display times:</strong> the time taken to open the site, to move "
    "from one screen to another and to display its data, per page, measured in your browser "
    "<strong>without being linked to your account</strong> and kept for "
    f"{_duree(CONSERVATION_MESURES_JOURS)}. They are used to know which screens are slow. "
    "Refusing audience measurement also stops them.</li>"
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
    "They are used to know how the site and the application are used. Refusing audience "
    "measurement also stops them.</li>"
    "<li><strong>Forms opened and sent:</strong> for a few forms (creating a case, "
    "replying, voting, uploading a document), the number of times they are opened and then "
    "sent, counted per day <strong>without being linked to your account</strong> and "
    f"without anything you enter in them, kept for {_duree(CONSERVATION_MESURES_JOURS)}. It "
    "is used to spot forms that discourage. Refusing audience measurement also stops it.</li>"
    "<li><strong>Security log:</strong> refused logins, changes of password, address or "
    "role, bans and decisions on an account, with the <strong>identifier</strong> of the "
    "account concerned — never its address or a password. It is used to trace the origin "
    "of suspicious access. It is written in the server's technical logs, which are renewed "
    "by size and at each update of the application.</li>"
    "<li><strong>People without an account:</strong> a landlord co-owner may record the "
    "identity of their tenant (surname, first name, e-mail address, telephone) for a lease, "
    "whether or not that tenant has an account; the legal entity's administration keeps the "
    "contact details of the managing agent's staff and of the contractors' contacts, and the "
    "co-owners' council those of the <strong>outside participants</strong> present at a "
    "co-owners' council / managing agent meeting (first name, surname, company, position "
    "and, if given, telephone and e-mail address). "
    "These people have the same rights as account holders (point\xa06).</li>"
    + PERSONNES_EXTERIEURES_EN
    + "</ul>"
)

_FINALITES = (
    "<h2>3. Purposes and legal bases</h2><ul>"
    "<li><strong>Management of the co-owned building</strong> — basis: legitimate interest "
    "(Art.\xa06-1-f).</li>"
    "<li><strong>Authentication and security</strong> — basis: legitimate interest "
    "(Art.\xa06-1-f).</li>"
    "<li><strong>Communication between residents and the co-owners' council</strong> — basis: "
    "performance of a contract (Art.\xa06-1-b).</li>"
    "<li><strong>Transactional e-mails</strong> — basis: legitimate interest / consent.</li>"
    "<li><strong>Reviews of the application</strong> — a review (rating, title, text) can be "
    "read by its author and by the co-owners' council (conseil syndical). If it has at least 4 "
    "stars and its author <strong>expressly</strong> agrees — Yes or No, with no default "
    "answer —, it can also be read by every account of the co-owned building and may appear on "
    "the <strong>software's presentation website</strong>, once selected by the website "
    "administrator, with the first name, the initial of the surname and the role of its author, "
    "and nothing else — basis: consent (Art.\xa06-1-a), which can be withdrawn at any time "
    "from the Reviews tab. The review leaves with its author's account.</li>"
    "<li><strong>Internal audience measurement</strong> — basis: legitimate interest "
    "(Art.\xa06-1-f) in knowing which screens are used and by whom; you can object to it "
    "and erase your history from your profile (Art.\xa017 and\xa021).</li></ul>"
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
    "an account (name and block only), and may then send it to the residence's messaging "
    "group. They also read the directory of the co-owners' council (name, block, floor, "
    "photo) and that of the managing agent, with its contact details;</li>"
    "<li><strong>your tenant</strong> reads your name, your e-mail address and your "
    "telephone; a co-owner who records a lease can find a tenant's account by name or by "
    "address, of which they only see a masked form;</li>"
    "<li><strong>a delegation</strong> lets the carer read what the person they help "
    "reads.</li></ul><p>Outside these cases, your e-mail address and your telephone are shown "
    "to no other resident. The operator named in point 1 and the host have only technical "
    "access to them, solely to run the service. The data is neither sold to third parties, "
    "nor marketed, nor used for advertising purposes.</p>"
    "<p>This sentence refers to <strong>sale</strong> and <strong>marketing</strong>: there "
    "is none. It does not mean that no data leaves the application — the <strong>technical "
    "processors</strong> named below receive some, solely to run the service.</p>"
    "<p><strong>Hosting and routing.</strong> The data is stored by [[hebergeur]] — country "
    f"where the data is stored: [[pays_donnees]]. {_A_RENSEIGNER} if a technical "
    "intermediary (CDN, proxy, DNS resolver) relays connections: name it and say where it "
    "operates from, or remove this sentence. A relay outside the EU processes at least the "
    "visitors' IP addresses, and keeping silent about it would make this paragraph "
    "inaccurate. If it terminates the encryption of connections (HTTPS) before relaying them "
    "to the server, it also sees their content pass through — pages, documents sent or "
    "downloaded, login cookies —, and the paragraph must say so.</p>"
)

_ASSISTANT = (
    "<li><strong>Writing assistant (language model)</strong> — when a member of the co-owners' "
    "council asks for a rewording or for the summary of a contract, the text concerned — "
    "and, for a contract, the <strong>content of the attached documents</strong> — is sent "
    f"to the configured language model service. {_A_RENSEIGNER}: which one, and from which "
    "country it operates. When a <strong>question about the co-ownership "
    "rules</strong> is asked — by a member of the co-owners' council, or by a co-owner if "
    "the administrator allows it —, the question and the full text of the co-ownership rules "
    "uploaded by the administrator — which may name the parties to notarial deeds — are "
    "sent, never the name of the person asking or of the person it concerns. The question "
    "and its answer remain in the application with the name of their author, readable only "
    "by them, the co-owners' council and the administrator; they enter the FAQ only once "
    "reviewed by the co-owners' council, without an author, and remain nameless when their author's "
    "account is deleted. To protect the people named in the deeds, the administrator may "
    "enter their names in the list of <strong>protected names</strong>: a quotation from the "
    "co-ownership rules shows these names to the administration only. This list is readable "
    "by the administration only, is sent to no service, and is kept, like the text of the "
    "co-ownership rules, until the administrator changes or clears it. "
    "The <strong>general meeting decisions</strong> validated by the "
    "administrator — the resolutions alone, without the attendance sheet or the names of "
    "the voters — are sent with the co-ownership rules. To obtain them, the administrator may have "
    "the assistant <strong>transcribe the minutes of a meeting</strong>, automatically for "
    "recent minutes: the minutes are then sent in full, names included if they contain any, "
    "and their transcription is read by the questions only once reviewed and validated by "
    "the administrator. The same text of the co-ownership rules is sent when the co-owners' council "
    "or the administrator asks the assistant to <strong>read the division schedule (état "
    "descriptif de division)</strong> to fill in the units workshop — without the name of "
    "the person asking; the resulting table (units, type, level, shares) enters the "
    "property records only once reviewed and applied by them. When the co-owners' council or "
    "the administrator asks the assistant to <strong>summarise the open cases</strong>, or to "
    "propose the title and description of a <strong>merger of related cases</strong>, each "
    "case concerned is sent — number, category, scope, title, dates, status, description and "
    "dated thread of its follow-ups and messages, and, for a merger, the names of the "
    "attachments —, people referred to by their role, without the messages reserved for the "
    "co-owners' council or the content of the attachments; the text of the messages is sent "
    "as it was written. The summary is shown under the case's title, in the co-owners' "
    "council's report and in the reminder e-mail to the managing agent; the proposed merger "
    "is reviewed before it is confirmed. Nothing is sent if the "
    "assistant is disabled. Three transmissions are automatic, each only if the administration "
    "enables its use. The first: the <strong>reply received by e-mail</strong> on a case — "
    "without the message it quotes — is sent to remove the signature, the legal notices and "
    "the blank lines; the text received is kept as is in the case. The same applies to "
    "<strong>forwarded e-mails</strong> sent by a member of the co-owners' council to the "
    "cases address: each message of the thread is sent separately, then filed with its "
    "author's name, address and date in a case reserved for the co-owners' council. The second: "
    "the <strong>summary of a closed case</strong> in the maintenance log — once the case "
    "is resolved or cancelled, its title, description, dated follow-ups and reminders and "
    "its messages not reserved for the co-owners' council, without attachments or internal "
    "notes, people referred to by their role — and, when the equipment has already been the "
    "subject of at least two other cases resolved on the same scope within 24 months, their "
    "number and closing date, never their content —, are sent to draft a report, which the "
    "co-owners' council reviews and validates before the case's other readers see it. The "
    "third: the <strong>images attached to a “Bug” case</strong> or to a reply from its "
    "author, when bug reports to the publisher are enabled, are sent as they are — with what "
    "they show, names included if any — to draft a description of them (screen, message "
    "displayed), with the instruction not to copy any name or contact details into it; only "
    "this description goes to the publisher, the images stay in the case.</li>"
)

_TIERS = (
    "<p><strong>Third-party services that receive data.</strong> Seven functions pass "
    "information through a third-party service when they are enabled — which the "
    "administrator decides case by case:</p><ul>"
    "<li><strong>Broadcast on an instant messaging service</strong> — when a publication is "
    "broadcast to the residence's group, its title, its text and, where applicable, "
    "<strong>a photo</strong> are sent to the service hosting that group (WhatsApp, a Meta "
    "service). That service's terms then apply to the message. "
    f"{_A_RENSEIGNER} whether this broadcast is active on this instance, and to which "
    "group.</li>"
    + _ASSISTANT
    + "<li><strong>E-mail routing</strong> — notifications are sent through an e-mail "
    "sending service, which therefore processes the recipient's address and the content of "
    f"the message. {_A_RENSEIGNER}: which one.</li>"
    "<li><strong>E-mail reception</strong> — replies to notifications and e-mails forwarded "
    "to the site arrive in a mailbox hosted by a messaging service, which the application "
    "checks regularly; that service keeps the messages received according to its own "
    f"rules. {_A_RENSEIGNER}: which one.</li>"
    "<li><strong>Phone notifications (iOS and Android applications)</strong> — a service "
    "off by default, which the administration can enable. If you use the application and "
    "allow its notifications, your phone is registered with this site by the "
    "<strong>token</strong> assigned to it by its system's notification service — the Apple "
    "Push Notification service (APNs) for an iPhone, Google's Firebase Cloud Messaging (FCM) "
    "for an Android phone — and by an identifier drawn at random by the application. "
    "<strong>Only the alert for a news item marked urgent</strong> (leak, lift stuck) goes "
    "to your phone; any other notice stays in the application. To alert you, this site sends "
    f"this token and this identifier to the <strong>{NOM_PLATEFORME} notification "
    "relay</strong>, which forwards them to that service with a fixed text — “You have a new "
    "notification” —, the “urgent” level and <strong>nothing else</strong>: neither your "
    "name, nor the residence, nor the content of the notice, which the application then "
    "reads on this site. To show the title and first lines of the alert in the notification, "
    "the application reads them itself from this site, without going through Apple, Google or "
    f"{NOM_PLATEFORME}, using an access specific to your phone that only opens the latest "
    "alert. Depending on your phone's preview settings, these lines may appear on the lock "
    "screen. A watch paired with the phone repeats the notice, without receiving "
    "anything more. You can turn these notifications off in the phone's settings.</li>"
    "<li><strong>Bug reports to the publisher</strong> — a service off by default, which the "
    "administrator can enable. When a case in the “Bug” category is created, its title and "
    "description, the name of the residence, the software version, the <strong>role</strong> "
    "of its author (resident, co-owners' council…), its date, its link and the number of its "
    "attachments are sent to the <strong>publisher of the CoproFirst software</strong>, which "
    "records them in a private repository hosted by <strong>GitHub, Inc.</strong> (United "
    "States), to analyse and fix the defect. To sort the reports received and prepare bug "
    "fixes, the publisher has each of them, replies included, read by a language model from <strong>Anthropic "
    "PBC</strong> (United States), separate from the co-owned building's writing assistant; "
    "Anthropic processes this text under its own terms. <strong>Neither the author's name nor address, "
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
    "follow-up, documents, rules, polls and votes, ideas, Community answers, contractor "
    "ratings: they remain with the co-owned building, its name replaced by “Former "
    "resident”. Its classified ads, delegations and requests leave with it. The texts are "
    "not rewritten; to have a passage that identifies you removed, write to the address "
    "given in point\xa01.</li>"
    "<li>Refresh tokens: "
    + duree_conservation(Settings.model_fields["refresh_token_expire_days"].default, " ", "en")
    + " rolling.</li>"
    "<li>Backups: a copy of the database and of the uploaded files is made every day, and "
    f"each server keeps the <strong>{VERSIONS_SAUVEGARDE}\xa0most recent</strong> — a number "
    "the administration can set —, then replaces them. Full exports of the co-owned "
    "building, made at the administration's request, keep only the "
    f"<strong>{EXPORTS_GARDES}\xa0most recent</strong>, and the off-site copy that the "
    "site's manager takes of the backups, the "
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
    "visit. It is not kept if you refuse audience measurement, and erasure requested from "
    "your profile also prevails.</li>"
    "<li>History of e-mails sent: kept "
    f"<strong>{_duree(CONSERVATION_COURRIELS_JOURS)}</strong> to follow up notifications, "
    "then <strong>deleted automatically</strong>. Earlier erasure can be obtained on request "
    "at the address in point\xa01.</li>"
    "<li>Log of replies received by e-mail: sender's address, subject, date and outcome — "
    "added to the case, refused, set aside or to be filed —, <strong>never the text of the "
    "message</strong>, except for an authenticated message from a known correspondent that "
    "no case designates: it is kept in full, attachments included, until the co-owners' council "
    "files it — in a case or aside —, then erased. Kept "
    f"<strong>{CONSERVATION_RELEVES_JOURS} days</strong> to check that a reply was indeed "
    "received, then <strong>deleted automatically</strong>.</li>"
    "<li>Application notifications: a <strong>read</strong> notification is kept "
    f"<strong>{_jours(CONSERVATION_NOTIFICATIONS_JOURS)}</strong> after its creation, then "
    "<strong>deleted automatically</strong>; an unread notification remains until you read "
    "or delete it. A phone's registration for notifications is removed at logout, when the "
    f"account is deleted, and after <strong>{_jours(ABANDON_JOURS)}</strong> without the "
    "application renewing it. The access that lets the phone read the latest alert disappears "
    f"with this registration, and no later than {_jours(ABANDON_JOURS)} after it was "
    "created.</li>"
    "<li>Leases recorded by a landlord, with the tenant's identity entered in them: kept as "
    "long as the landlord's account exists, and deleted with it.</li>"
    "<li>Lease history: each action on a lease (creation, correction, end, deletion, items "
    "and access fobs handed over or returned) is kept with its author and date, as evidence "
    "in case of a dispute. The name, e-mail address, telephone and notes entered are not "
    "copied into it. The landlord, the co-owners' council and the tenant of the lease may "
    "read it. It is deleted three years after the end of the lease or its deletion, or after "
    "the last action recorded if later; deleting the lease or the landlord's account does not "
    "erase it earlier. An author's name disappears from it with their account.</li>"
    + CONSERVATION_PERSONNES_EXTERIEURES_EN
    + CONSERVATION_DONNEES_EN
    + "</ul>"
)

_DROITS_ET_COOKIES = (
    "<h2>6. Your rights</h2><p>Under the GDPR you have the rights of access (Art.\xa015), "
    "rectification (Art.\xa016), erasure (Art.\xa017), portability (Art.\xa020), objection "
    "(Art.\xa021) and withdrawal of consent (Art.\xa07-3). To exercise them, write to the "
    "address given in point 1 — this channel must remain open even without an account, "
    "including after its deletion. Account holders may also use the application's "
    "messaging, export and erase their data from their profile, and "
    "<strong>request the deletion of their account</strong> there, which the residence's "
    f"administration handles within {_jours(DELAI_TRAITEMENT_DEMANDE_JOURS)} at most. In "
    "the event of a dispute: <strong>CNIL</strong> (French data protection authority) — "
    "www.cnil.fr.</p>"
    "<h2>7. Cookies</h2><p>The application uses only technical cookies: the authentication "
    "cookies (<code>access_token</code>, <code>refresh_token</code>), set as "
    "<code>HttpOnly; Secure; SameSite=Strict</code>, and a <strong>display "
    "preference</strong> cookie (<code>theme</code>), which remembers on the device the "
    "theme chosen in the profile — automatic, light or dark. It is set only when you make "
    "that choice and contains nothing else; as a presentation preference you request, it "
    "is not subject to your consent. No advertising or tracking cookies.</p>"
)

_POLITIQUE = (
    _MARQUE_MODELE + "<h2>1. Data controller</h2>"
    f"<p>The data controller is {_SYNDICAT}, represented by its managing agent, [[syndic]]. "
    "Any request concerning your data should be sent to [[contact]] — an address that can "
    "be reached <em>without an account</em>, because a right to erasure is often exercised "
    "after the account has been deleted.</p>"
    "<p><strong>Processor.</strong> The application is hosted and maintained on behalf of "
    "the legal entity by [[operateur]] ([[adresse_operateur]]), under a data processing "
    "agreement (Art.\xa028 of the GDPR). The operator processes the data only on the "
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
