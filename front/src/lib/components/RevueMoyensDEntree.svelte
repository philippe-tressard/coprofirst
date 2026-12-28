<!--
  Les passkeys et les comptes liés, une ligne chacun : garder ou retirer. Rien n'est coché
  d'avance, et le bouton attend une réponse par ligne : un défaut répondrait à la place de la
  personne. Le mot de passe est redemandé (`api/app/auth/moyens_d_entree.py`).
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import MotDePasseActuel from '#lib/components/MotDePasseActuel.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { identites } from '#lib/api/identites.ts';
	import { moyensDEntree, type MoyenDEntree } from '#lib/api/moyens-d-entree.ts';
	import { passkeys } from '#lib/api/passkeys.ts';
	import { fmtDatetime } from '#lib/date.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let entrer: () => void | Promise<void>;

	type Ligne = MoyenDEntree & { cle: string; nom: string; utilisee_le: string | null };

	let lignes: Ligne[] = [];
	let reponses: Record<string, 'garder' | 'retirer'> = {};
	let motDePasse = '';
	let chargement = true;
	let erreur = '';
	let enCours = false;

	const ligne = (
		genre: MoyenDEntree['genre'],
		moyen: { id: number; nom: string; utilisee_le: string | null },
	): Ligne => ({
		genre,
		id: moyen.id,
		cle: `${genre}-${moyen.id}`,
		nom: moyen.nom,
		utilisee_le: moyen.utilisee_le,
	});

	async function charger() {
		chargement = true;
		try {
			//  Les deux ou rien : répondre sur la moitié de la liste serait refusé.
			const [cles, liens] = await Promise.all([passkeys.lister(), identites.lister()]);
			lignes = [
				...cles.map((cle) => ligne('passkey', cle)),
				...liens.map((lien) => ligne('identite', lien)),
			];
			erreur = '';
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	}

	onMount(charger);

	$: complet = motDePasse !== '' && lignes.every((l) => reponses[l.cle]);

	const choisies = (reponse: 'garder' | 'retirer') =>
		lignes.filter((l) => reponses[l.cle] === reponse).map(({ genre, id }) => ({ genre, id }));

	async function repondre() {
		if (!complet) return;
		enCours = true;
		try {
			await moyensDEntree.repondre({
				mot_de_passe: motDePasse,
				garder: choisies('garder'),
				retirer: choisies('retirer'),
			});
			toast('success', $t('Vos réponses sont enregistrées.'));
			await entrer();
		} catch (e) {
			toast('error', messageErreur(e));
			await charger();
		} finally {
			enCours = false;
		}
	}
</script>

<p class="auth-consigne">
	{$t(
		'Votre mot de passe a été réinitialisé. Voici ce qui ouvre encore votre compte sans lui : gardez ce que vous reconnaissez, retirez le reste.',
	)}
</p>

<EtatListe {chargement} {erreur} vide={lignes.length === 0} compact>
	<form on:submit|preventDefault={repondre}>
		<ul class="liste-lignes">
			{#each lignes as l (l.cle)}
				{@const titre =
					l.genre === 'passkey'
						? $t('Passkey « {nom} »', { nom: l.nom })
						: $t('Compte {nom}', { nom: l.nom })}
				<li>
					<div class="moyen">
						<span class="nom">{titre}</span>
						<small class="aide">
							{l.utilisee_le
								? $t('Dernière connexion : {date}', { date: fmtDatetime(l.utilisee_le) })
								: l.genre === 'passkey'
									? $t('Pas encore utilisée')
									: $t('Pas encore utilisé')}
						</small>
					</div>
					<div role="radiogroup" aria-label={titre} class="reponses">
						<label>
							<input type="radio" name={l.cle} value="garder" bind:group={reponses[l.cle]} />
							{$t('Garder')}
						</label>
						<label>
							<input type="radio" name={l.cle} value="retirer" bind:group={reponses[l.cle]} />
							{$t('Retirer')}
						</label>
					</div>
				</li>
			{/each}
		</ul>
		<p class="aide consequence">
			{$t(
				'Retirer une ligne déconnecte vos autres appareils ; vos TV et montres devront être appairées de nouveau.',
			)}
		</p>
		<MotDePasseActuel
			id="revue-mot-de-passe"
			libelle={$t('Votre nouveau mot de passe')}
			bind:valeur={motDePasse}
		/>
		<div class="btn-wrapper">
			<button class="btn btn-primary" disabled={!complet || enCours} aria-busy={enCours}>
				{$t('Enregistrer')}
			</button>
		</div>
	</form>
</EtatListe>

<style>
	.moyen {
		flex: 1 1 12rem;
		display: grid;
		gap: 0.15rem;
	}
	.consequence {
		margin-bottom: 1rem;
	}
	.reponses {
		display: flex;
		gap: 0.25rem;
	}
	/*  Toute l'étiquette se touche, à hauteur de pouce. */
	.reponses label {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		min-height: 2.75rem;
		padding: 0 0.5rem;
		cursor: pointer;
	}
</style>
