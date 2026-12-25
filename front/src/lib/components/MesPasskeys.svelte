<!--
  Profil › Passkeys (#3775) — ajouter une passkey, voir les siennes, en retirer une.

  Une passkey ouvre la session par le geste de l'appareil (empreinte, visage, code) au
  lieu du mot de passe. Elle S'AJOUTE : le mot de passe reste valable, et rien n'oblige
  à en créer une (arbitré le 20/12/2026). L'ajout redemande le mot de passe — une
  session laissée ouverte ne suffit pas à poser un moyen durable d'entrer — et prévient
  par courriel ; le retrait ferme les autres sessions du compte (`api/app/auth/passkeys.py`).

  La forme est celle de `MesTelevisions`, écrite une fois dans `ListeRetirable` : le geste
  d'ajout, sa boîte de création, la liste en lignes et le retrait confirmé en rouge. Là
  où le navigateur ne propose pas les passkeys (hors HTTPS, navigateur ancien), l'écran
  le dit et garde la liste : on peut toujours retirer.

  L'administrateur inscrit après le lot 1b (#3775, `passkey_exigee`) se connecte avec sa
  passkey : l'écran le lui dit, et l'API refuse de retirer sa dernière. Sur l'écran
  d'enregistrement obligatoire (`exigee`), la boîte d'ajout est ouverte d'emblée, et
  `apresAjout` mène où l'on allait.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import AidePasskeys from '#lib/components/AidePasskeys.svelte';
	import ChampMotDePasse from '#lib/components/ChampMotDePasse.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import ListeRetirable from '#lib/components/ListeRetirable.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { passkeys as passkeysApi, type Passkey } from '#lib/api/passkeys.ts';
	import { essayer } from '#lib/chargement.ts';
	import { confirmerPuis } from '#lib/confirmation.ts';
	import { fmtDateShort, fmtDatetime } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { creerPasskey, messageAppareil, passkeysDisponibles } from '#lib/passkeys.ts';
	import { t } from '#lib/i18n/index.ts';
	import { currentUser } from '#lib/stores/auth.ts';

	/**  L'écran d'enregistrement obligatoire (`/auth/passkey-obligatoire`). */
	export let exigee = false;
	export let apresAjout: (() => void | Promise<void>) | undefined = undefined;

	let liste: Passkey[] = [];
	let chargement = true;
	let erreur = '';
	//  Lu au montage : il n'y a pas de fenêtre au rendu du serveur.
	let disponibles = false;

	let ouvert = exigee;
	//  La saisie se vide d'un bloc à la fermeture : le mot de passe ne reste pas en mémoire.
	const SAISIE_VIDE = { motDePasse: '', nom: '' };
	let saisie = { ...SAISIE_VIDE };
	let enCours = false;

	$: complet = saisie.motDePasse !== '' && saisie.nom.trim() !== '';

	onMount(async () => {
		disponibles = passkeysDisponibles();
		[liste, erreur] = await essayer(passkeysApi.lister(), []);
		chargement = false;
	});

	function fermer() {
		ouvert = false;
		saisie = { ...SAISIE_VIDE };
	}

	async function ajouter() {
		if (!complet) return;
		enCours = true;
		try {
			const options = await passkeysApi.defiAjout(saisie.motDePasse);
			const reponse = await creerPasskey(options);
			const passkey = await passkeysApi.ajouter({ nom: saisie.nom.trim(), reponse });
			liste = [...liste, passkey];
			toast(
				'success',
				$t('« {nom} » est enregistrée : elle vous connecte dès maintenant.', { nom: passkey.nom }),
			);
			fermer();
			await apresAjout?.();
		} catch (e) {
			toast('error', messageAppareil(e) ?? messageErreur(e));
		} finally {
			enCours = false;
		}
	}

	const retirer = (passkey: Passkey) =>
		confirmerPuis(
			{
				titre: $t('Retirer cette passkey'),
				message: $t(
					'« {nom} » ne vous connectera plus. Vos autres appareils seront déconnectés, et vos TV et montres devront être appairées de nouveau. Votre mot de passe reste valable.',
					{ nom: passkey.nom },
				),
				libelleConfirmer: $t('Retirer'),
				danger: true,
			},
			$t('Passkey retirée'),
			async () => {
				await passkeysApi.retirer(passkey.id);
				liste = liste.filter((x) => x.id !== passkey.id);
			},
		);
</script>

<ListeRetirable
	titre={$t('Passkeys')}
	intro={exigee
		? $t(
				'Votre compte d’administrateur se connecte avec une passkey : le geste de votre appareil — empreinte, visage ou code. Enregistrez-la maintenant ; elle vous sera demandée à chaque connexion.',
			)
		: $currentUser?.passkey_exigee
			? $t(
					'Votre compte d’administrateur se connecte avec une passkey. Gardez-en au moins une ; une seconde, sur un autre appareil, vous évite de dépendre d’un seul.',
				)
			: $t(
					'Une passkey vous connecte par le geste de votre appareil — empreinte, visage ou code — sans saisir votre mot de passe. Elle s’ajoute à votre mot de passe, qui reste valable : rien ne vous oblige à en créer une.',
				)}
	libelleAjout={$t('Ajouter une passkey')}
	ajoutOffert={disponibles}
	bind:ouvert
	{enCours}
	{complet}
	onAjouter={ajouter}
	onFermer={fermer}
	{liste}
	{chargement}
	{erreur}
	messageVide={$t('Aucune passkey pour le moment.')}
	usage={(passkey) =>
		passkey.utilisee_le
			? $t('Dernière connexion : {date}', { date: fmtDatetime(passkey.utilisee_le) })
			: $t('Pas encore utilisée')}
	ajout={(passkey) => $t('ajoutée le {date}', { date: fmtDateShort(passkey.cree_le) })}
	libelleRetirer={(passkey) => $t('Retirer la passkey {nom}', { nom: passkey.nom })}
	onRetirer={retirer}
>
	<svelte:fragment slot="mode-d-emploi">
		<AidePasskeys exigee={exigee || !!$currentUser?.passkey_exigee} />
	</svelte:fragment>

	<svelte:fragment slot="sans-ajout">
		{#if !chargement}
			<p class="aide">
				{$t(
					'Ce navigateur ne propose pas les passkeys à cette adresse : pour en ajouter une, ouvrez le site en HTTPS depuis un navigateur récent.',
				)}
			</p>
		{/if}
	</svelte:fragment>

	<p class="aide">
		{$t(
			'Votre mot de passe est redemandé, puis votre appareil vous propose de créer la passkey. Un courriel vous confirme l’ajout.',
		)}
	</p>
	<ChampMotDePasse
		id="passkey-mot-de-passe"
		libelle={$t('Mot de passe actuel')}
		bind:valeur={saisie.motDePasse}
		autocomplete="current-password"
	/>
	<div class="field">
		<label for="passkey-nom">
			{$t('Nom de la passkey')}<EtoileRequis vide={!saisie.nom.trim()} />
		</label>
		<input
			id="passkey-nom"
			type="text"
			bind:value={saisie.nom}
			maxlength="60"
			placeholder={$t('Gestionnaire de mon téléphone')}
			aria-describedby="passkey-nom-aide"
		/>
		<span class="aide" id="passkey-nom-aide">
			{$t(
				'Une étiquette pour la reconnaître dans la liste : elle ne choisit pas où la passkey est rangée.',
			)}
		</span>
	</div>
	<p class="aide">
		{$t(
			'N’ajoutez une passkey que sur un appareil qui est le vôtre : qui le déverrouille entre dans votre compte.',
		)}
	</p>
</ListeRetirable>
