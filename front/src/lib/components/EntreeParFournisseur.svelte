<!--
  « Continuer avec Google », « Continuer avec Apple » (#3775, lot 2) — à la connexion et à
  l'inscription, où c'est le même geste : un compte déjà lié s'ouvre, une personne inconnue
  s'inscrit sans mot de passe à choisir.

  Les boutons viennent de ce que l'installation SERT : aucun sans réglage, ni en démo. Une
  liste qu'on n'a pas pu lire n'en montre aucun : le mot de passe reste, juste au-dessus.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import LogoFournisseur from '#lib/components/LogoFournisseur.svelte';
	import { identites, type FournisseurIdentite } from '#lib/api/identites.ts';
	import { essayer } from '#lib/chargement.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { partir } from '#lib/identites.ts';
	import { t } from '#lib/i18n/index.ts';

	export let desactive = false;
	/**  Le refus se dit là où l'écran dit les siens. */
	export let onErreur: (message: string) => void;

	let fournisseurs: FournisseurIdentite[] = [];
	let enCours = '';

	onMount(async () => {
		[fournisseurs] = await essayer(identites.fournisseurs(), []);
	});

	async function continuer(code: string) {
		onErreur('');
		enCours = code;
		try {
			//  Le bouton reste occupé : la page s'en va.
			partir(await identites.partirPourEntrer(code), 'connexion');
		} catch (e) {
			onErreur(messageErreur(e, $t('Erreur de connexion')));
			enCours = '';
		}
	}
</script>

<!--  Le retour arrière du navigateur rend la page telle qu'on l'a quittée : bouton libéré. -->
<svelte:window on:pageshow={() => (enCours = '')} />

{#each fournisseurs as f (f.code)}
	<div class="btn-wrapper autre-entree">
		<button
			class="btn btn-outline"
			type="button"
			disabled={desactive || enCours !== ''}
			aria-busy={enCours === f.code}
			on:click={() => continuer(f.code)}
		>
			<LogoFournisseur code={f.code} />
			{enCours === f.code ? $t('Connexion…') : $t('Continuer avec {nom}', { nom: f.nom })}
		</button>
	</div>
{/each}
