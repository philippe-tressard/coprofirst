<!--
  La carte « Informations personnelles » du profil : la photo, l'identité, le
  contact, l'étage de mes logements, la société et la fonction — et leur
  enregistrement.

  Sortie de la page le 20/12/2026 : les champs y passaient en grille par paires
  (e-mail et téléphone, société et fonction, demandé à l'écran) et la page
  franchissait le plafond de 500 lignes. Le composant qui saisit ces valeurs est
  celui qui sait les lire et les écrire ; la page ne lui passe que ses lots, qui
  lui reviennent à jour (l'étage d'un lot s'y enregistre).
-->
<script lang="ts">
	import ImageUpload from '#lib/components/ImageUpload.svelte';
	import ChampsEtage from '#lib/components/ChampsEtage.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import ChampAdresseCompte from '#lib/components/ChampAdresseCompte.svelte';
	import {
		auth as authApi,
		uploads as uploadsApi,
		type MonLot,
		type User,
	} from '#lib/api/index.ts';
	import { currentUser, setUser } from '#lib/stores/auth.ts';
	import { adresseChangee, annonceLienEnvoye } from '#lib/comptes.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Mes lots, chargés par la page ; rendus à jour après l'enregistrement. */
	export let lots: MonLot[] = [];

	let prenom = '';
	let nom = '';
	let telephone = '';
	/**  L'étage de CHAQUE lot, par identifiant — `Lot.etage`, donc une donnée de
	 *   PATRIMOINE, distincte de l'étage où l'on vit : un bailleur a un lot au 4ᵉ et
	 *   habite ailleurs. Écrite par son occupant depuis le 09/09/2026 (#835) —
	 *   c'est lui qui sait à quel étage il vit. */
	let etagesLot: Record<number, number | null> = {};
	$: etagesLot = Object.fromEntries(lots.map((l) => [l.id, l.etage ?? null]));
	let champsEtage: ChampsEtage;
	let societe = '';
	let fonction = '';
	let email = '';
	/** Exigé seulement si l'adresse change (#1549) — puis vidé, jamais gardé. */
	let motDePasseAdresse = '';
	let saving = false;
	let uploadingAvatar = false;

	//  L'initialisation suit le STORE, pas le montage : le layout `(app)` peuple
	//  `currentUser` dans SON `onMount`, après celui des enfants (signalé le
	//  14/08/2026 : un rechargement direct laissait les champs blancs, et
	//  « Enregistrer » aurait écrasé les vraies valeurs). Le drapeau évite
	//  d'écraser une saisie en cours quand `setUser` réassigne.
	let champsInitialises = false;
	$: if ($currentUser && !champsInitialises) {
		champsInitialises = true;
		initialiserDepuis($currentUser);
	}

	function initialiserDepuis(u: User) {
		prenom = u.prenom ?? '';
		nom = u.nom ?? '';
		telephone = u.telephone ?? '';
		societe = u.societe ?? '';
		fonction = u.fonction ?? '';
		email = u.email ?? '';
	}

	async function saveProfile() {
		saving = true;
		//  🔴 Une autre adresse n'est qu'une DEMANDE (#1549) : le serveur éprouve le
		//  mot de passe, envoie le lien à la nouvelle adresse et l'avis à l'actuelle,
		//  qui reste celle du compte jusqu'au clic. L'écran le dit, au lieu
		//  d'annoncer « mis à jour » une adresse qui ne l'est pas encore.
		const emailChanged = adresseChangee(email, $currentUser?.email);
		const annonce = emailChanged ? annonceLienEnvoye(email) : $t('Profil mis à jour');
		await tenter(async () => {
			const updated = await authApi.updateMe({
				prenom,
				nom,
				telephone: telephone || null,
				//  Vidée, elle s'efface : une valeur `null` serait ignorée (#4130).
				societe: societe.trim(),
				fonction: fonction || null,
				...(emailChanged ? { email, mot_de_passe_actuel: motDePasseAdresse } : {}),
			});
			//  Les DEUX étages s'écrivent dans le composant qui les saisit : `Lot.etage`
			//  est une autre table avec une autre règle d'accès (#835), et l'étage
			//  personnel part par `PATCH /auth/me` — lequel prévient le gestionnaire du
			//  site quand la saisie contredit le lot.
			lots = await champsEtage.enregistrerEtagesDeLots();
			setUser((await champsEtage.enregistrerEtagePersonnel()) ?? updated);
			//  Le champ revient à l'adresse du compte — toujours l'ancienne — et le
			//  mot de passe ne reste pas dans la page.
			email = updated.email ?? email;
			motDePasseAdresse = '';
		}, annonce);
		saving = false;
	}

	async function handleAvatarChange(e: CustomEvent<File>) {
		uploadingAvatar = true;
		await tenter(
			async () => {
				const { url } = await uploadsApi.avatar(e.detail);
				const updated = { ...$currentUser!, photo_url: url };
				setUser(updated);
			},
			$t('Photo de profil mise à jour'),
			$t('Erreur lors de l’envoi du fichier'),
		);
		uploadingAvatar = false;
	}

	/** Sans confirmation : la retirer est aussi simple que l'ajouter (#4351). */
	async function retirerAvatar() {
		uploadingAvatar = true;
		await tenter(async () => {
			await uploadsApi.retirerAvatar();
			setUser({ ...$currentUser!, photo_url: undefined });
		}, $t('Photo de profil retirée'));
		uploadingAvatar = false;
	}
</script>

<h2 class="section-title">{$t('Informations personnelles')}</h2>

<div class="avatar-profil">
	<ImageUpload
		currentUrl={$currentUser?.photo_url}
		placeholder="👤"
		label={$t('Changer la photo')}
		shape="circle"
		previewSize="100px"
		uploading={uploadingAvatar}
		onRetirer={retirerAvatar}
		on:change={handleAvatarChange}
	/>
</div>

<form on:submit|preventDefault={saveProfile}>
	<!--  Une seule grille, par paires (20/12/2026, demandé à l'écran) : prénom
	      et nom, e-mail et téléphone, société et fonction. Sur grand écran, un
	      champ court étiré sur toute la carte éloignait sa valeur de son
	      libellé, et deux grilles entre des champs isolés donnaient deux
	      interlignes. Une colonne sur téléphone (`.form-grid-2`, `normes.css`). -->
	<div class="form-grid form-grid-2">
		<div class="field">
			<label for="p-prenom">{$t('Prénom')}<EtoileRequis vide={!prenom} /></label>
			<input id="p-prenom" type="text" bind:value={prenom} required autocomplete="given-name" />
		</div>
		<div class="field">
			<label for="p-nom">{$t('Nom')}<EtoileRequis vide={!nom} /></label>
			<input id="p-nom" type="text" bind:value={nom} required autocomplete="family-name" />
		</div>
		<!--  Le mot de passe et l'aide qu'un changement d'adresse fait paraître
		      restent sous l'adresse, dans SA colonne : le téléphone ne bouge pas. -->
		<div class="cellule-pile">
			<ChampAdresseCompte
				id="p-email"
				bind:adresse={email}
				adresseActuelle={$currentUser?.email ?? ''}
				bind:motDePasse={motDePasseAdresse}
			/>
		</div>
		<div class="field">
			<label for="p-tel">{$t('Téléphone')}</label>
			<input
				id="p-tel"
				type="tel"
				bind:value={telephone}
				placeholder="+33 6 00 00 00 00"
				autocomplete="tel"
			/>
		</div>
		<!--  L'étage d'un logement se lit à côté de lui, dans une colonne, et non
		      à l'autre bout de la carte ; la seconde colonne reste vide. -->
		<div class="cellule-pile">
			<ChampsEtage bind:this={champsEtage} bind:etagesLot {lots} />
		</div>
		<div class="field debut-de-ligne">
			<label for="p-societe">{$t('Société')}</label>
			<input
				id="p-societe"
				type="text"
				bind:value={societe}
				placeholder={$t('Ex : Agence Dupont, Cabinet ABC…')}
				autocomplete="organization"
			/>
		</div>
		<div class="field">
			<label for="p-fonction">{$t('Fonction')}</label>
			<input
				id="p-fonction"
				type="text"
				bind:value={fonction}
				placeholder={$t('Ex : Gestionnaire, Mandataire…')}
				autocomplete="organization-title"
			/>
		</div>
	</div>
	<div class="form-actions">
		<button type="submit" class="btn btn-primary" disabled={saving}>
			{saving ? $t('Enregistrement…') : $t('Enregistrer')}
		</button>
	</div>
</form>

<style>
	.avatar-profil {
		display: flex;
		justify-content: center;
		margin-bottom: 1.25rem;
	}
	/*  Une cellule de la grille qui porte un composant à plusieurs blocs (champ,
	    mot de passe, aide) : ils s'empilent avec l'écart de la grille, celle-ci
	    ayant retiré la marge de `.field` (`champs.css`). */
	.cellule-pile {
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
		min-width: 0;
	}
	/*  Société et fonction vont ensemble : la paire ouvre sa ligne au lieu de
	    combler la place laissée à côté de l'étage. */
	.debut-de-ligne {
		grid-column: 1;
	}
</style>
