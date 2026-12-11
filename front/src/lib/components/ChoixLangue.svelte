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

  « Automatique » rend le choix à l'appareil (#3301) : le compte ne retient aucune langue
  (`langue` vide, `NULL` en base), et la page prend celle du navigateur ou de l'appareil
  — le français s'il ne dit rien d'admis. C'est l'état de qui n'a jamais rien choisi.
-->
<script lang="ts">
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import { auth as authApi } from '#lib/api/index.ts';
	import { currentUser } from '#lib/stores/auth.ts';
	import { tenter } from '#lib/erreurs.ts';
	import { LANGUES, LANGUES_AFFICHEES, estLangue, langue, t } from '#lib/i18n/index.ts';

	/** La pastille de qui laisse l'appareil décider : le compte n'enregistre aucune langue. */
	const AUTOMATIQUE = 'auto';

	//  « Automatique » se dit dans la langue de la page ; une langue, dans la sienne.
	//  Un drapeau devant chaque langue, le globe devant « Automatique » (Philippe, 10/12/2026).
	$: options = [
		{ val: AUTOMATIQUE, label: $t('Automatique'), icone: 'globe' },
		...LANGUES.map((l) => ({
			val: l,
			label: LANGUES_AFFICHEES[l].nom,
			drapeau: LANGUES_AFFICHEES[l].drapeau,
		})),
	];

	//  Le choix du compte, sinon « Automatique » : rien de choisi, l'appareil décide.
	$: choix = $currentUser?.langue;
	$: enCompte = estLangue(choix) ? choix : AUTOMATIQUE;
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
			//  `''` rend le choix à l'appareil (`utils/langue.choix_a_enregistrer`).
			() => authApi.updateMe({ langue: voulue === AUTOMATIQUE ? '' : voulue }),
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
			{options}
			bind:valeur
			tous={false}
			radio="langue"
			libelle={$t("Langue de l'interface")}
			defilante={false}
		/>
	</div>
	<p class="aide">
		{$t(
			'Ce choix vaut pour votre compte, sur tous vos appareils. Les textes rédigés par la copropriété restent dans leur langue, sauf les consignes de l’arrivant quand le conseil syndical les a traduites.',
		)}
	</p>
	{#if valeur === AUTOMATIQUE}
		<p class="aide">
			{$t('« Automatique » suit la langue de votre appareil (actuellement : {langue}).', {
				langue: LANGUES_AFFICHEES[$langue].nom,
			})}
		</p>
	{/if}
</section>

<style>
	/*  `.section-title`, `.aide` : la charte porte tout (composants.css). */
	.carte-langue {
		margin-bottom: 1.5rem;
	}
</style>
