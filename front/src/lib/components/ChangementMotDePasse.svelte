<!--
  Changer son mot de passe — extrait de `routes/(app)/profil/+page.svelte` le
  14/08/2026, au fil de l'eau : la page dépassait 800 lignes et le contrôle de
  modularité refuse qu'un fichier déjà au-dessus de 500 grossisse (rang 1 §4).

  C'est le bloc le plus autonome de cette page : trois champs, un appel, aucun
  état partagé avec le reste du profil. Il ne reçoit aucune prop — il n'a besoin
  de rien de son parent, et c'est précisément ce qui le rendait extractible.

  Depuis le 15/08/2026 (issue #344), la saisie elle-même — libellé, œil,
  robustesse, Verr. Maj. — appartient à `ChampMotDePasse.svelte`, partagé avec
  les trois écrans d'authentification. Il ne reste ici que ce qui est propre au
  profil : l'enchaînement des trois champs, la validation croisée et l'appel.

  Depuis #3019, l'écran du mot de passe temporaire le reprend tel quel : `integre`
  le pose dans la carte de la page (ni carte ni titre à lui), `apresChangement` dit
  ce qui suit un changement réussi — un geste en prop, pas en `on:` (Svelte 4).

  Un compte sans mot de passe (Google, Apple, #3775) n'a rien à modifier : `MotDePasseActuel`
  lui envoie le lien pour en choisir un.
-->
<script lang="ts">
	import ChampMotDePasse from './ChampMotDePasse.svelte';
	import MotDePasseActuel from './MotDePasseActuel.svelte';
	import {
		LONGUEUR_MAX_MOT_DE_PASSE,
		LONGUEUR_MIN_MOT_DE_PASSE,
		motDePasseTropLong,
	} from '#lib/mots-de-passe.ts';
	import { auth as authApi } from '#lib/api/index.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { toast } from './Toast.svelte';
	import { currentUser } from '#lib/stores/auth.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Posé dans la carte d'une page : ni carte ni titre propres. */
	export let integre = false;
	/** Ce qui suit un changement réussi ; sans lui, un toast et les champs vidés. */
	export let apresChangement: (() => void | Promise<void>) | null = null;

	let pwdActuel = '';
	let pwdNouv = '';
	let pwdConf = '';
	let savingPwd = false;

	/* La divergence entre les deux saisies est connue dès la frappe. L'annoncer
	   au clic, par un message d'erreur, faisait payer un aller-retour complet
	   pour une information déjà disponible — on ne signale qu'une fois la
	   confirmation entamée, pour ne pas crier sur un champ encore vide. */
	$: confirmationDivergente = pwdConf.length > 0 && pwdNouv !== pwdConf;

	/* Ce qui reste à faire, dit dans l'ordre où l'utilisateur remplit — un
	   bouton désactivé sans explication laisse chercher (`standards/11` §3). */
	$: aideAction =
		pwdActuel.length === 0
			? $t('Saisissez d’abord votre mot de passe actuel.')
			: pwdNouv.length < LONGUEUR_MIN_MOT_DE_PASSE
				? $t('Le nouveau mot de passe doit faire {n} caractères au minimum.', {
						n: LONGUEUR_MIN_MOT_DE_PASSE,
					})
				: motDePasseTropLong(pwdNouv)
					? $t('Le mot de passe ne doit pas dépasser {n} caractères.', {
							n: LONGUEUR_MAX_MOT_DE_PASSE,
						})
					: pwdNouv !== pwdConf
						? $t('Les deux saisies du nouveau mot de passe doivent être identiques.')
						: '';
	$: formulaireValide = aideAction === '';

	async function changePassword() {
		// Garde conservée : la soumission reste atteignable à la touche Entrée.
		if (pwdNouv !== pwdConf) {
			toast('error', $t('Les mots de passe ne correspondent pas.'));
			return;
		}
		savingPwd = true;
		try {
			await authApi.changePassword({
				mot_de_passe_actuel: pwdActuel,
				nouveau_mot_de_passe: pwdNouv,
			});
			pwdActuel = '';
			pwdNouv = '';
			pwdConf = '';
			toast('success', $t('Mot de passe modifié'));
			if (apresChangement) await apresChangement();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			savingPwd = false;
		}
	}
</script>

{#if $currentUser?.sans_mot_de_passe}
	<section class="card carte-mot-de-passe">
		<h2 class="section-title">{$t('Choisir un mot de passe')}</h2>
		<MotDePasseActuel id="pwd-actuel" />
	</section>
{:else}
	<section class:card={!integre} class="carte-mot-de-passe">
		{#if !integre}
			<h2 class="section-title">{$t('Modifier le mot de passe')}</h2>
			<p class="section-aide">
				{$t('Il vous faut votre mot de passe actuel, puis le nouveau saisi deux fois.')}
			</p>
		{/if}

		<form on:submit|preventDefault={changePassword}>
			<MotDePasseActuel id="pwd-actuel" bind:valeur={pwdActuel} />

			<!-- Les deux saisies du nouveau mot de passe forment un bloc : le liseré
		     dit qu'elles se répondent, plutôt que trois champs de même poids. -->
			<div class="bloc-nouveau">
				<ChampMotDePasse
					id="pwd-nouv"
					libelle={$t('Nouveau mot de passe')}
					bind:valeur={pwdNouv}
					autocomplete="new-password"
					longueurMini={LONGUEUR_MIN_MOT_DE_PASSE}
					robustesse
				/>
				<ChampMotDePasse
					id="pwd-conf"
					libelle={$t('Confirmation')}
					bind:valeur={pwdConf}
					autocomplete="new-password"
					longueurMini={LONGUEUR_MIN_MOT_DE_PASSE}
					erreur={confirmationDivergente ? $t('Cette saisie diffère du nouveau mot de passe.') : ''}
				/>
			</div>

			<div class="form-actions">
				{#if aideAction && !savingPwd}
					<p class="aide">{aideAction}</p>
				{/if}
				<button
					type="submit"
					class="btn btn-primary"
					disabled={savingPwd || !formulaireValide}
					aria-busy={savingPwd}
				>
					{#if savingPwd}<span class="spinner" aria-hidden="true"></span>{/if}
					{savingPwd ? $t('Modification…') : $t('Modifier le mot de passe')}
				</button>
			</div>
		</form>
	</section>
{/if}

<style>
	/*  `.section-title` : la charte porte tout (composants.css). Retiree le 28/08/2026 (#607). */
	.section-aide {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin-bottom: 1rem;
		line-height: 1.4;
	}

	.bloc-nouveau {
		border-left: 3px solid var(--color-border);
		padding-left: 0.85rem;
		margin-bottom: 1rem;
	}
	/* Le dernier champ du bloc ne pousse pas : la marge est portée par le bloc. */
	.bloc-nouveau > :global(.field:last-child) {
		margin-bottom: 0;
	}

	/*  La charte porte l'alignement, l'ecart et la marge ; seuls
    `align-items` et `flex-wrap` sont propres a cette rangee (#607, 28/08/2026). */
	.form-actions {
		align-items: center;
	}
	/*  Seul le placement reste ici : l'aide partage sa ligne avec le bouton et le
	    pousse à droite. La typographie vient de la charte depuis le 09/09/2026 —
	    elle y était recopiée avec .8rem au lieu de .78, valeur que personne
	    n'avait choisie. */
	.aide {
		margin-right: auto;
	}

	/* Sur un téléphone, l'aide et le bouton s'empilent : le bouton prend toute
	   la largeur plutôt que de se tasser dans un coin (`standards/11` §10). */
	@media (max-width: 480px) {
		.form-actions {
			gap: 0.6rem;
		}
		.aide {
			margin-right: 0;
			width: 100%;
		}
		.form-actions .btn {
			width: 100%;
			justify-content: center;
		}
	}
	.carte-mot-de-passe {
		margin-bottom: 1.5rem;
	}
</style>
