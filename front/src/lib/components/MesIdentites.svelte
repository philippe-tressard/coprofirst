<!--
  Profil › Google et Apple (#3775, lot 2) — lier son compte, voir ses liens, en retirer un.

  C'est la voie de qui a DÉJÀ un compte : rien n'est obligatoire, le mot de passe reste
  valable, et aucun lien ne se fait sur la seule adresse de courriel. Lier redemande le mot
  de passe, mène chez le fournisseur, puis revient ici (`/auth/retour-identite`) ; un
  courriel confirme. Retirer ferme les autres sessions (`api/app/auth/identites_externes`).

  La section n'existe que là où l'installation sert un fournisseur — ou tant qu'il reste un
  lien à retirer. La forme est celle des passkeys : `ListeRetirable`.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import ChampMotDePasse from '#lib/components/ChampMotDePasse.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import ListeRetirable from '#lib/components/ListeRetirable.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { identites, type FournisseurIdentite, type IdentiteLiee } from '#lib/api/identites.ts';
	import { essayer } from '#lib/chargement.ts';
	import { fmtDateShort, fmtDatetime } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { partir } from '#lib/identites.ts';
	import { t } from '#lib/i18n/index.ts';

	let fournisseurs: FournisseurIdentite[] = [];
	let liste: IdentiteLiee[] = [];
	let chargement = true;
	let erreur = '';

	let ouvert = false;
	//  La saisie se vide d'un bloc à la fermeture : le mot de passe ne reste pas en mémoire.
	const SAISIE_VIDE = { motDePasse: '', fournisseur: '' };
	let saisie = { ...SAISIE_VIDE };
	let enCours = false;

	//  Un lien par service : ceux qui sont déjà liés ne se proposent plus.
	$: proposes = fournisseurs.filter((f) => !liste.some((lien) => lien.fournisseur === f.code));
	$: choisi = saisie.fournisseur || (proposes.length === 1 ? proposes[0].code : '');

	onMount(async () => {
		[fournisseurs] = await essayer(identites.fournisseurs(), []);
		[liste, erreur] = await essayer(identites.lister(), []);
		chargement = false;
	});

	function fermer() {
		ouvert = false;
		saisie = { ...SAISIE_VIDE };
	}

	async function lier() {
		enCours = true;
		try {
			partir(await identites.partirPourLier(choisi, saisie.motDePasse), 'liaison');
		} catch (e) {
			toast('error', messageErreur(e));
			enCours = false;
		}
	}

	const retrait = (lien: IdentiteLiee) => ({
		titre: $t('Retirer ce lien'),
		message: $t(
			'{nom} ne vous connectera plus à ce site. Vos autres appareils seront déconnectés, et vos TV et montres devront être appairées de nouveau.',
			{ nom: lien.nom },
		),
		succes: $t('Lien retiré'),
	});
</script>

{#if fournisseurs.length > 0 || liste.length > 0}
	<ListeRetirable
		titre={$t('Google et Apple')}
		intro={$t(
			'Liez votre compte Google ou Apple pour vous connecter sans saisir de mot de passe. C’est facultatif : votre mot de passe, si vous en avez un, reste valable.',
		)}
		libelleAjout={proposes.length === 1
			? $t('Lier mon compte {nom}', { nom: proposes[0].nom })
			: $t('Lier un compte')}
		ajoutOffert={proposes.length > 0}
		bind:ouvert
		{enCours}
		complet={saisie.motDePasse !== '' && choisi !== ''}
		onAjouter={lier}
		onFermer={fermer}
		bind:liste
		{chargement}
		{erreur}
		messageVide={$t('Aucun compte lié pour le moment.')}
		usage={(lien) =>
			lien.utilisee_le
				? $t('Dernière connexion : {date}', { date: fmtDatetime(lien.utilisee_le) })
				: $t('Pas encore utilisé')}
		ajout={(lien) => $t('lié le {date}', { date: fmtDateShort(lien.cree_le) })}
		libelleRetirer={(lien) => $t('Retirer le lien avec {nom}', { nom: lien.nom })}
		{retrait}
		onRetirer={identites.retirer}
	>
		<p class="aide">
			{$t(
				'Votre mot de passe est redemandé, puis la page du service s’ouvre pour confirmer. Un courriel vous prévient une fois le lien posé.',
			)}
		</p>
		{#if proposes.length > 1}
			<div class="field">
				<label for="identite-service">
					{$t('Compte à lier')}<EtoileRequis vide={!saisie.fournisseur} />
				</label>
				<select id="identite-service" bind:value={saisie.fournisseur} required>
					<option value="">{$t('-- Choisissez --')}</option>
					{#each proposes as f (f.code)}
						<option value={f.code}>{f.nom}</option>
					{/each}
				</select>
			</div>
		{/if}
		<ChampMotDePasse
			id="identite-mot-de-passe"
			libelle={$t('Mot de passe actuel')}
			bind:valeur={saisie.motDePasse}
			autocomplete="current-password"
		/>
	</ListeRetirable>
{/if}
