<!--
  ChoixLangue.svelte — la langue de l'interface, dans le Profil (#3299, chantier #3291).

  Le choix vit sur le COMPTE (`langue`, `PATCH /auth/me`, #3296) : il suit l'utilisateur
  sur tous ses appareils, et le serveur l'applique dès la page suivante (`GET /langue`).
  Les langues se disent dans leur propre langue — « English » se lit de qui ne lit pas
  « Anglais ».

  Le choix recharge la page : la langue est posée au rendu serveur (`<html lang>`, le
  catalogue, les formats de date et de nombre), et une page rendue à moitié dans
  l'ancienne langue serait pire qu'un rechargement, que le geste rare rend acceptable.
  Aucune animation. Un refus remet la pastille où elle était, et le dit.

  « Suivre l'appareil » ne s'offre pas encore : tant que l'interrupteur `SUIVRE_L_APPAREIL`
  de `#lib/i18n` est éteint, qui n'a rien choisi voit le français, et la pastille
  « Français » le dit. Le lot qui l'allume (#3301) ajoute ici l'option « Automatique ».
-->
<script lang="ts">
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import { auth as authApi } from '#lib/api/index.ts';
	import { currentUser } from '#lib/stores/auth.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { estLangue, langue, t } from '#lib/i18n/index.ts';

	const OPTIONS = [
		{ val: 'fr', label: 'Français' },
		{ val: 'en', label: 'English' },
	] as const;

	//  Ce que la page affiche réellement : le choix du compte, sinon la langue appliquée.
	$: choix = $currentUser?.langue;
	$: enCompte = estLangue(choix) ? choix : $langue;
	let valeur = '';
	let applique = '';
	let suivie = '';
	let enCours = false;
	//  La pastille suit le compte — connu après le montage — tant qu'aucun choix n'est en route.
	$: if (enCompte !== suivie && !enCours) {
		suivie = enCompte;
		valeur = applique = enCompte;
	}

	//  Le choix part au GESTE — l'événement `change` du bouton radio, qui remonte jusqu'ici —,
	//  jamais d'un `$:` sur la valeur, qui le rejouerait à chaque retour du compte.
	async function choisir(e: Event) {
		const voulue = (e.target as HTMLInputElement).value;
		if (enCours || voulue === applique) return;
		enCours = true;
		const ok = await tenter(
			() => authApi.updateMe({ langue: voulue }),
			undefined,
			$t("La langue n'a pas pu être enregistrée"),
		);
		if (ok) {
			location.reload();
			return;
		}
		valeur = applique;
		enCours = false;
	}
</script>

<section class="card carte-langue" aria-busy={enCours}>
	<h2 class="section-title">{$t('Langue')}</h2>
	<div on:change={choisir}>
		<ChoixPastilles
			options={OPTIONS}
			bind:valeur
			tous={false}
			radio="langue"
			libelle={$t("Langue de l'interface")}
			defilante={false}
		/>
	</div>
	<p class="aide">
		{$t(
			'Ce choix vaut pour votre compte, sur tous vos appareils. Les textes rédigés par la copropriété restent dans leur langue.',
		)}
	</p>
	{#if valeur === 'en'}
		<p class="aide">
			{$t(
				'La traduction anglaise couvre pour l’instant le menu, le pied de page et les écrans de connexion ; les autres écrans suivront.',
			)}
		</p>
	{/if}
</section>

<style>
	/*  `.section-title`, `.aide` : la charte porte tout (composants.css). */
	.carte-langue {
		margin-bottom: 1.5rem;
	}
</style>
