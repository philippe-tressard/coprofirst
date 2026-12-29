"""Version anglaise des modèles de `seed/emails/comptes.py` (#3298).

Les courriels du compte et de son accès : invitation, vérification, mot de passe oublié,
validation, inactivité et suppression. Mêmes codes, mêmes variables Jinja, même mise en
forme : seul le texte lisible change. Les termes de copropriété suivent le glossaire
(`utils/glossaire`).
"""

from app.seed.emails.fragments import GRIS, bonjour, bouton, titre

#: code → (objet, corps HTML), en anglais.
MODELES: dict[str, tuple[str, str]] = {
    "reinitialisation_mdp": (
        "Reset your password — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Resetting your password</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 24px">A password reset was requested for your account. Click the button below to choose a new password.</p>'
        '<p style="text-align:center;margin:0 0 16px"><a href="{{ lien }}" style="display:inline-block;background:#C9983A;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Reset my password</a></p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">This link is valid for <strong>1 hour</strong>. If you did not make this request, please ignore this email.</p>',
    ),
    "verification_email": (
        "Verify your email address — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Verifying your email address</h2>'
        '<p style="margin:0 0 12px">Hello {{ prenom }},</p>'
        '<p style="margin:0 0 24px">Click the button below to confirm your email address.</p>'
        '<p style="text-align:center;margin:0 0 16px"><a href="{{ lien }}" style="display:inline-block;background:#C9983A;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Verify my address</a></p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">This link is valid for <strong>{{ expire_heures }} hours</strong>. If you did not make this request, please ignore this message.</p>',
    ),
    "adresse_changement_avis": (
        "Change of address requested for your account — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Change of address requested</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px">A request has been made to change the address of your account on <strong>{{ residence.nom }}</strong> to <strong>{{ nouvelle_adresse }}</strong>.'
        "{% if par_un_administrateur %} It comes from a site administrator.{% endif %}</p>"
        '<p style="margin:0 0 12px">Nothing changes until this change is confirmed through the link sent to the new address: until then, you keep signing in with the address that receives this message.</p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">If you did not make this request, change your password straight away and let the co-owners’ council know.</p>',
    ),
    "passkey_ajoutee_avis": (
        "A passkey was added to your account — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Passkey added to your account</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px">A passkey named <strong>{{ passkey_nom }}</strong> has just been added to your account on <strong>{{ residence.nom }}</strong>. It lets you sign in without a password, using the face, fingerprint or passcode of the device that holds it.</p>'
        '<p style="margin:0 0 12px">If this was you, there is nothing to do: your password remains valid.</p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">If you did not add it, sign in, remove this passkey from your profile, change your password and inform the co-owners’ council.</p>',
    ),
    "television_appairee_avis": (
        "A TV was paired with your account — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">TV paired with your account</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px">A TV named <strong>{{ television_nom }}</strong> has just been paired with your account on <strong>{{ residence.nom }}</strong>. It shows your alerts, the Feed and the Community, as you see them, and cannot change anything.</p>'
        '<p style="margin:0 0 12px">If this was you, there is nothing to do.</p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">If you did not pair it, sign in, remove this TV from your profile, change your password and inform the co-owners’ council.</p>',
    ),
    "identite_externe_ajoutee_avis": (
        "{{ fournisseur }} is linked to your account — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">{{ fournisseur }} is linked to your account</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px">A <strong>{{ fournisseur }}</strong> account has just been linked to your account on <strong>{{ residence.nom }}</strong>. It lets you sign in without a password.</p>'
        '<p style="margin:0 0 12px">If this was you, there is nothing to do.</p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">If you did not link it, sign in, remove it from your profile, change your password and inform the co-owners’ council.</p>',
    ),
    "delegation_ouverte_avis": (
        "Someone can read the site on your behalf — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Someone can read the site on your behalf</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px"><strong>{{ aidant.affiche }}</strong> stated that they help you, and the co-owners’ council approved their account on <strong>{{ residence.nom }}</strong>. They can now read what is addressed to you and what concerns your units. They do not act in your name.</p>'
        '<p style="margin:0 0 12px">If this is what you want, there is nothing to do.</p>'
        '<p style="text-align:center;margin:0 0 16px"><a href="{{ app.url }}/delegations" style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">See my delegations</a></p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">You can end this at any time: open your delegations and choose “Revoke”, or inform the co-owners’ council.</p>',
    ),
    "role_donne_avis": (
        "An account has been given the {{ role.libelle }} role — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">{{ personne.affiche }} has been given the {{ role.libelle }} role</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px"><strong>{{ acteur.affiche }}</strong> has just given the <strong>{{ role.libelle }}</strong> role to <strong>{{ personne.affiche }}</strong> on <strong>{{ residence.nom }}</strong>.</p>'
        '<p style="margin:0 0 12px">If this was planned, there is nothing to do.</p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">Otherwise, remove this role in Admin, under the Users tab, and tell the person who gave it: someone else may be using their account.</p>',
    ),
    "moyens_d_entree_avis": (
        "Your password has been reset — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Your password has been reset</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px">Your password on <strong>{{ residence.nom }}</strong> has just been reset. The following can still open your account without it:</p>'
        '<ul style="margin:0 0 12px;padding-left:20px">{% for moyen in moyens %}<li><strong>{{ moyen }}</strong></li>{% endfor %}</ul>'
        '<p style="margin:0 0 12px">For each line, say whether you keep it or remove it. You will also be asked the next time you sign in.</p>'
        '<p style="text-align:center;margin:0 0 16px"><a href="{{ app.url }}/auth/moyens-d-entree" style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Keep or remove</a></p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">If you did not ask for this reset, someone may be reading your emails: change your email password and inform the co-owners’ council.</p>',
    ),
    "passkeys_lien_de_secours": (
        "Remove the passkeys from your account — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Remove the passkeys from your account</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 24px">You said you lost the device that holds the passkey of your administrator account on <strong>{{ residence.nom }}</strong>. This link removes all its passkeys and signs out all your devices; when you next sign in with your password, you will register a new passkey.</p>'
        '<p style="text-align:center;margin:0 0 16px"><a href="{{ lien }}" style="display:inline-block;background:#C9983A;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Remove my passkeys</a></p>'
        '<p style="margin:0;font-size:13px;color:#5A6070">This link is valid for <strong>30 minutes</strong> and can be used once. If you did not make this request, someone knows your password: change it straight away and let the co-owners’ council know.</p>',
    ),
    "compte_en_attente": (
        "New account request — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">New account request</h2>'
        '<p style="margin:0 0 12px">A new resident would like to join the residence:</p>'
        '<table role="presentation" style="margin:0 0 20px;border-left:4px solid #C9983A;padding-left:16px"><tr><td>'
        '<p style="margin:0 0 4px;font-weight:600;font-size:16px">{{ utilisateur.affiche }}</p>'
        '<p style="margin:0;color:#5A6070">{{ utilisateur.email }}</p>'
        "</td></tr></table>"
        '<p style="text-align:center;margin:0"><a href="{{ app.url }}/admin" style="display:inline-block;background:#1E3A5F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Approve the account</a></p>',
    ),
    "compte_active": (
        "Your account is active — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Your account is active!</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 24px">Your account on <strong>{{ residence.nom }}</strong> is now active. You can now use all the services of your residence.</p>'
        '<p style="text-align:center;margin:0"><a href="{{ app.url }}" style="display:inline-block;background:#3D6B4F;color:#ffffff;font-weight:600;font-size:15px;padding:12px 32px;border-radius:6px;text-decoration:none">Open the application</a></p>',
    ),
    "compte_refuse": (
        "Your account request — {{ residence.nom }}",
        '<h2 style="margin:0 0 16px;font-family:Georgia,serif;font-size:20px;color:#1E3A5F">Account request not accepted</h2>'
        '<p style="margin:0 0 12px">Hello {{ destinataire.prenom }},</p>'
        '<p style="margin:0 0 12px">Your request to create an account on <strong>{{ residence.nom }}</strong> could not be accepted.</p>'
        '<p style="margin:0;color:#5A6070">If you think this is a mistake, please contact the co-owners’ council.</p>',
    ),
    "compte_inactif_avertissement": (
        "Your account will be deleted for lack of use — {{ residence.nom }}",
        titre("Your account is going to be deleted")
        + bonjour("en")
        + '<p style="margin:0 0 12px">Your account on <strong>{{ residence.nom }}</strong> '
        "has not been used since {{ derniere_activite }}.</p>"
        '<p style="margin:0 0 12px">As the site’s privacy policy states, '
        "an account with no sign-in for two years is deleted, along with the data linked "
        "to it. Yours will be deleted <strong>from {{ date_suppression }}</strong>.</p>"
        '<p style="margin:0 0 24px">To keep it, <strong>simply sign in</strong> '
        "before that date: the deletion is then cancelled.</p>"
        + bouton("{{ app.url }}/auth/connexion", "Sign in", marge="0 0 16px")
        + f'<p style="margin:0;font-size:13px;color:{GRIS}">Forgotten your password? The '
        "sign-in page lets you choose a new one. If you no longer wish to use this account, "
        "you do not need to do anything.</p>",
    ),
    "suppression_compte_demandee": (
        "Your account deletion request — {{ residence.nom }}",
        titre("Deletion request received")
        + bonjour("en")
        + '<p style="margin:0 0 12px">We have received your request to delete '
        "your account on <strong>{{ residence.nom }}</strong>. The residence’s "
        "administration will process it within <strong>{{ delai_jours }} days</strong> at most.</p>"
        '<p style="margin:0 0 12px">Until it has been processed, you can withdraw it '
        "from your <strong>Profile</strong>.</p>"
        f'<p style="margin:0;font-size:13px;color:{GRIS}">If you did not make '
        "this request, withdraw it, change your password straight away and let the "
        "co-owners’ council know.</p>",
    ),
    "suppression_compte_effectuee": (
        "Your account has been deleted — {{ residence.nom }}",
        titre("Your account has been deleted")
        + bonjour("en")
        + '<p style="margin:0 0 12px">As you requested, your account on '
        "<strong>{{ residence.nom }}</strong> and your personal data have been erased. "
        "What you wrote in the residence’s community life remains, without your "
        "name.</p>"
        f'<p style="margin:0;font-size:13px;color:{GRIS}">For any question about your '
        "data, the site’s privacy policy says whom to write to.</p>",
    ),
    "compte_ferme_echeance": (
        "Your account is closed — {{ residence.nom }}",
        titre("Your account is closed")
        + bonjour("en")
        + '<p style="margin:0 0 12px">As announced after your departure, your account on '
        "<strong>{{ residence.nom }}</strong> was closed on "
        "<strong>{{ date_fermeture }}</strong>. You can no longer sign in to it.</p>"
        f'<p style="margin:0;color:{GRIS}">A mistake? {{% if contact %}}Write to '
        "{{ contact }}.{% else %}Tell the co-owners’ council.{% endif %}</p>",
    ),
}
