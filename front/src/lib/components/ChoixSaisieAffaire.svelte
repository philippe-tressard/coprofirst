<!--
  ChoixSaisieAffaire.svelte — la saisie d'une affaire, Essentielle ou Complète,
  dans le Profil (#2595, 08/11/2026).

  Deux entrées : « Essentielle » (cochée tant qu'on n'a rien choisi, pour tout le
  monde) et « Complète ». Le défaut se calcule côté serveur
  (`UserRead.saisie_affaire_effective`) : la phrase d'aide dit ce qui s'applique
  AUJOURD'HUI, elle ne le dérive pas. Le titre n'est écrit qu'une fois : celui de la
  carte ; le groupe de pastilles garde son nom accessible, sans le répéter à l'écran.

  Le choix vit sur le COMPTE, pour tous les appareils — au contraire du thème
  (cookie) : la saisie ne doit pas différer entre le téléphone et l'ordinateur.

  Il s'applique sur-le-champ, comme le décor des fêtes : le compte en mémoire
  change d'abord, puis la requête part ; un refus remet le choix où il était.
-->
<script lang="ts">
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import { currentUser } from '#lib/stores/auth.ts';
	import {
		enregistrerSaisie,
		LIBELLE_MODE,
		OPTIONS_SAISIE,
		type ChoixSaisie,
	} from '#lib/saisie-affaire.ts';
	import { t } from '#lib/i18n/index.ts';

	$: choisi = ($currentUser?.saisie_affaire_effective ?? 'essentielle') as ChoixSaisie;
	$: effectif = $currentUser?.saisie_affaire_effective ?? 'essentielle';
	//  Le libellé et l'aide se traduisent au rendu ; la valeur (`val`) part telle quelle.
	$: options = OPTIONS_SAISIE.map((o) => ({ ...o, label: $t(o.label), desc: $t(o.desc) }));

	//  `valeur` suit les pastilles ; `vu` est ce qui a déjà été relu du compte ou envoyé.
	let valeur = '';
	let vu = '';
	$: valeur = vu = choisi;

	/*  Pas de boucle : `vu` est posé AVANT l'envoi, donc la condition tombe aussitôt ; un refus
	    ramène la pastille au compte. Le contrôle ne voit pas que `enregistrerSaisie` est externe. */
	/* eslint-disable svelte/infinite-reactive-loop */
	$: if (valeur !== vu) {
		vu = valeur;
		void enregistrerSaisie(valeur as ChoixSaisie).then((ok) => {
			if (!ok) valeur = vu = choisi;
		});
	}
	/* eslint-enable svelte/infinite-reactive-loop */
</script>

{#if $currentUser}
	<section class="card carte-saisie">
		<h2 class="section-title">{$t('Saisie d’une affaire')}</h2>
		<ChoixPastilles
			{options}
			bind:valeur
			tous={false}
			radio="saisie-affaire"
			libelle={$t('Saisie d’une affaire')}
			defilante={false}
			avecDetail
		/>
		<p class="aide" aria-live="polite">
			{$t(
				'{mode} aujourd’hui. En saisie essentielle, les autres sections se rangent dans « Plus de détails », avec leur valeur par défaut. Ce choix vaut pour votre compte, sur tous vos appareils.',
				{ mode: $t(LIBELLE_MODE[effectif === 'complete' ? 'complete' : 'essentielle']) },
			)}
		</p>
	</section>
{/if}

<style>
	/*  `.section-title`, `.aide` : la charte porte tout (composants.css). */
	.carte-saisie {
		margin-bottom: 1.5rem;
	}
</style>
