/**
 * **Les homonymes admis** du catalogue anglais — une même traduction pour deux sources
 * françaises, déclarée avec sa raison (`lib-homonymes.mjs`, #3358). Relevé le 11/12/2026 :
 * la liste ne fait que BAISSER — une entrée qui cesse de servir est refusée, une entrée
 * neuve se défend en revue. « Site manager » (Gestionnaire du site / Chef de chantier) n'y
 * est pas : il a été tranché (« Website administrator »). Les sept « à trancher » en sont sortis
 * le 11/12/2026 (#3362, décision de Philippe) : Panne → Fault, Titre → Heading, Ordre →
 * Position, Relecture → Legal review, Signalement → Issue, Évolution → Update, l'objet remis
 * au locataire → Handover item. « Titre » s'est ensuite partagé (#3382, 13/12/2026) : « Title »
 * pour une affaire ou un contrat, « Heading » pour une rubrique ou une consigne
 * (`catalogue-contextes.mjs`).
 */

/** Deux tournures, une notion (« Déconnexion », « Se déconnecter »). */
const SYNONYMES = 'synonymes';
/** La forme courte d'un même mot (« Bât. », « CS », « Suivi affaires »). */
const FORME_COURTE = 'forme courte';
/** Deux écritures du même texte (apostrophe droite ou typographique). */
const TYPOGRAPHIE = 'typographie';
/** Le nom et le verbe d'un même geste, que l'anglais dit d'un mot (« Archives », « Archiver »). */
const NOM_ET_VERBE = 'nom et verbe';
/** L'accord en genre du français, que l'anglais ne marque pas (« Il », « Elle » → « It »). */
const ACCORD = 'accord en genre';

export const HOMONYMES_ADMIS = {
	//  Le vocabulaire de la pastille de lecture (#3349) : l'intitulé court d'un public.
	'Owner-occupiers': FORME_COURTE, // ["Copropriétaires occupants","Occupants"]
	Landlords: FORME_COURTE, // ["Bailleurs","Copro-bailleurs"]
	'Letting agents': FORME_COURTE, // ["Bailleurs","Bailleurs (mandataires)"]
	'Sign out': NOM_ET_VERBE, // ["Déconnexion","Se déconnecter"]
	'Sign in': NOM_ET_VERBE, // ["Connexion","Se connecter"]
	'Resident co-owner': FORME_COURTE, // ["Copro. résident","Copropriétaire résident"]
	'Landlord co-owner': FORME_COURTE, // ["Copro. bailleur","Copropriétaire bailleur"]
	Company: SYNONYMES, // ["Compagnie","Entreprise","Société"]
	Block: FORME_COURTE, // ["Bât.","Bâtiment"]
	'Block {numero}': FORME_COURTE, // ["Bât. {numero}","Bâtiment {numero}"]
	Case: SYNONYMES, // ["Dossier","Ticket"]
	//  Le plan (#3990) : la légende développe l'abrégé français, inutile en anglais.
	Stairs: FORME_COURTE, // ["ESC : escalier","Escalier"]
	Lift: FORME_COURTE, // ["ASC : ascenseur","Ascenseur"]
	Remote: FORME_COURTE, // ["TC","Téléc."] — le tableau des badges et la gouttière d'une demande (#4370)
	'Vigik access fob': FORME_COURTE, // ["Badge Vigik","Vigik"]
	//  L'explication d'un lot (#3495) : « Ce logement » / « Cette place » contribue.
	'It contributes to service charges: {parts}.': ACCORD, // ["Elle contribue aux charges {parts}.","Il contribue aux charges {parts}."]
	'New case': SYNONYMES, // ["Nouveau ticket","Nouveau dossier"] — le fil garde son mot français (#3392)
	'All accounts': SYNONYMES, // ["Tous comptes","Tous les comptes"] — le filtre de l'écran et la ligne « Qui vient » du reporting (#3392)
	"Reply from the co-owners' council": FORME_COURTE, // ["Réponse du CS","Réponse du conseil syndical"]
	Approved: SYNONYMES, // ["Approuvée","Validé","Validée"]
	Archive: NOM_ET_VERBE, // ["Archiver","Archives"]
	Today: TYPOGRAPHIE, // ["Aujourd'hui","Aujourd’hui","Jour J"]
	"Co-owners' council": FORME_COURTE, // ["CS","Conseil syndical"]
	Email: SYNONYMES, // ["Courriel","E-mail"]
	'Loading error': FORME_COURTE, // ["Erreur chargement","Erreur de chargement"]
	"Co-owners' council area": FORME_COURTE, // ["Espace CS","Espace Conseil Syndical (CS)"]
	Closed: SYNONYMES, // ["Clôturé","Fermé"]
	Units: SYNONYMES, // ["Loti","Lots"]
	Open: NOM_ET_VERBE, // ["Ouvert","Ouvrir"]
	Contractor: SYNONYMES, // ["Intervenant","Prestataire"]
	Rejected: SYNONYMES, // ["Refusé","Rejetée"]
	Reply: NOM_ET_VERBE, // ["Répondre","Réponse"]
	Status: SYNONYMES, // ["Statut","État"]
	'Follow-up': SYNONYMES, // ["Suite","Suivi"]
	All: SYNONYMES, // ["Tous","Tout","Toutes"]
	Confirm: SYNONYMES, // ["Confirmer","Valider"]
	Deleted: SYNONYMES, // ["Suppression effectuée","Supprimé","Supprimée"]
	Minutes: SYNONYMES, // ["Compte rendu","Comptes rendus","Procès-verbal"]
	Scope: SYNONYMES, // ["Portée","Périmètre"]
	'Error while saving': TYPOGRAPHIE, // ["Erreur lors de l'enregistrement","Erreur lors de la sauvegarde","Erreur lors de l’enregistrement","Erreur à l’enregistrement"]
	'Error while creating': SYNONYMES, // ["Erreur lors de la création","Erreur à la création"]
	'Reason for refusal': FORME_COURTE, // ["Motif du refus","Motif refus"]
	Difficulties: FORME_COURTE, // ["Difficultés","Les difficultés"]
	'Suggested improvement': FORME_COURTE, // ["Amélioration suggérée","L'amélioration suggérée"]
	'General meeting': FORME_COURTE, // ["AG","Assemblée générale"]
	'Status:': SYNONYMES, // ["Statut :","État :"]
	'Co-ownership rules': FORME_COURTE, // ["Règlement","Règlement de copropriété"]
	'Writing…': FORME_COURTE, // ["Rédaction en cours…","Rédaction…"]
	Rating: SYNONYMES, // ["Notation","Note"]
	'Hall notice': SYNONYMES, // ["Affiche de hall","Annonce de hall"]
	'from {date}': SYNONYMES, // ["dès le {date}","à partir du {date}"]
	End: NOM_ET_VERBE, // ["Fin","Terminer"]
	'Financial year': FORME_COURTE, // ["Exercice","Exercice comptable"]
	'No rules added.': SYNONYMES, // ["Aucun règlement ajouté.","Aucune règle ajoutée."]
	'Cancel editing': SYNONYMES, // ["Annuler la correction","Annuler la modification"]
	Clear: FORME_COURTE, // ["Effacer","Effacer la saisie"]
	Location: SYNONYMES, // ["Lieu","Localisation"]
	'🏷️ Vigik access fob': FORME_COURTE, // ["🏷️ Badge Vigik","🏷️ Vigik"]
	Search: NOM_ET_VERBE, // ["Chercher","Recherche"]
	'Person helped': SYNONYMES, // ["Mandant","Personne aidée"]
	Settings: SYNONYMES, // ["Paramétrage","Réglages"]
	'Case tracking': FORME_COURTE, // ["Suivi dossiers","Suivi des dossiers"]
	'Periodic maintenance tracking': FORME_COURTE, // ["Suivi des entretiens périodiques","Suivi entretiens périodiques"]
	Refresh: SYNONYMES, // ["Actualiser","Rafraîchir"]
	Flat: FORME_COURTE, // ["Appartement","Appt."]
	'Units import': FORME_COURTE, // ["Import Lots","Lots import"]
	'The check could not run: {erreur}': TYPOGRAPHIE, // ["La vérification n’a pas pu s’exécuter : {erreur}","Le contrôle n’a pas pu s’exécuter : {erreur}"]
	Link: NOM_ET_VERBE, // ["Lien","Rattacher"]
	Size: SYNONYMES, // ["Format","Taille"]
	'{heure}:00': FORME_COURTE, // ["{heure} h","{heure} h 00"]
	'Set aside': NOM_ET_VERBE, // ["Écarter","Écarté"]
	//  Deux notions, tranché le 13/12/2026 (#3382) : un formulaire britannique intitule
	//  « Title » la civilité (Mr, Ms), et le titre d'une affaire, d'une annonce ou d'un contrat
	//  se dit « Title » au glossaire (`titre`). Ils ne se croisent jamais sur un même écran ;
	//  le titre d'une rubrique ou d'une consigne, lui, se dit « Heading » (`Titre|rubrique`).
	Title: 'deux notions que l’anglais dit d’un mot, jamais sur un même écran (#3382)', // ["Civilité","Titre"]
};
