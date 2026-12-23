<!--
  La vue « Plan » de l'Espace CS › Plan des lots (#3931) : le choix du bâtiment, puis de
  l'étage, et le niveau dessiné (`PlanNiveau`). « Résidence » montre les bâtiments vus d'en haut
  (`PlanResidenceLecture`, #3930).

  Le niveau ouvert est celui du lot demandé (`viser`) ou du premier lot retrouvé (`allumes`) ;
  sinon le premier de la liste. Changer de recherche rouvre le bon niveau ; choisir un étage à
  la main n'est défait par rien.
-->
<script lang="ts">
	import { plan as planApi, type NiveauPlan, type NiveauResume } from '#lib/api/index.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import PlanNiveau from './PlanNiveau.svelte';
	import PlanResidenceLecture from './PlanResidenceLecture.svelte';

	export let niveaux: NiveauResume[];
	export let allumes: Set<number>;
	export let viser: number | null = null;

	const RESIDENCE = 'residence';
	let groupe = '';
	let choisi = '';
	let lus = new Map<number, NiveauPlan>();
	let erreur = '';

	$: groupes = [...new Set(niveaux.map((n) => n.batiment))];
	$: optionsGroupe = [
		...groupes.map((g) => ({ val: g, label: g })),
		{ val: RESIDENCE, label: $t('Résidence') },
	];

	$: suivre(viser, allumes);
	$: memeEtage(groupe);
	//  APRÈS les deux lignes qui changent le bâtiment et l'étage : une instruction `$:` ne se
	//  rejoue pas pour ce qu'une suivante modifie.
	$: optionsNiveau = niveaux
		.filter((n) => n.batiment === groupe)
		.map((n) => ({ val: String(n.id), label: n.libelle }));
	$: if (choisi) lire(Number(choisi));
	$: niveau = groupe === RESIDENCE ? null : (lus.get(Number(choisi)) ?? null);

	function suivre(lotId: number | null, ids: Set<number>) {
		const porte = (n: NiveauResume) =>
			lotId !== null && !ids.size ? n.lots.includes(lotId) : n.lots.some((l) => ids.has(l));
		const ouvert = niveaux.find((n) => String(n.id) === choisi);
		const cible = ouvert && porte(ouvert) ? ouvert : niveaux.find(porte);
		if (cible) ouvrir(cible);
		else if (!groupe && niveaux.length) ouvrir(niveaux[0]);
	}

	/** Un autre bâtiment s'ouvre au même étage s'il en a un, sinon à son premier. */
	function memeEtage(batiment: string) {
		const siens = niveaux.filter((n) => n.batiment === batiment);
		if (!siens.length || siens.some((n) => String(n.id) === choisi)) return;
		const etage = niveaux.find((n) => String(n.id) === choisi)?.etage;
		choisi = String((siens.find((n) => n.etage === etage) ?? siens[0]).id);
	}

	function ouvrir(n: NiveauResume) {
		groupe = n.batiment;
		choisi = String(n.id);
	}

	async function lire(id: number) {
		erreur = '';
		if (lus.has(id)) return;
		try {
			const lu = await planApi.niveau(id);
			lus = new Map(lus).set(id, lu);
		} catch (e) {
			if (Number(choisi) === id) erreur = messageErreur(e);
		}
	}
</script>

<div class="choix">
	<ChoixPastilles
		options={optionsGroupe}
		bind:valeur={groupe}
		tous={false}
		libelle={$t('Bâtiment')}
	/>
	{#if groupe !== RESIDENCE}
		<ChoixPastilles
			options={optionsNiveau}
			bind:valeur={choisi}
			tous={false}
			libelle={$t('Étage')}
		/>
	{/if}
</div>

{#if groupe === RESIDENCE}
	<PlanResidenceLecture />
{:else}
	<EtatListe
		chargement={!niveau && !erreur}
		{erreur}
		titreErreur={$t('Impossible d’afficher le plan')}
	>
		{#if niveau}
			<PlanNiveau {niveau} {allumes} {viser} />
		{/if}
	</EtatListe>
{/if}

<style>
	.choix {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
		margin-bottom: 0.8rem;
	}
</style>
