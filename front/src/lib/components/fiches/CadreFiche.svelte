<!--
  **Le cadre d'une fiche du conseil** (#3780, maquette A arbitrée le 20/12/2026) : le titre
  et ses pastilles, les deux gestes — copier le lien de la fiche, l'exporter en PDF —, le sommaire numéroté, les sections, et le rappel de confidentialité.

  La fiche d'une personne et celle d'un lot ne diffèrent que par leurs sections ; la
  dernière, « À vérifier », et sa pastille sont les mêmes : elles s'écrivent ici.

  Celle qu'une personne lit d'elle-même (`aVerifier` nul, #4026) n'a ni cette section, ni lien à
  copier — son adresse ouvre à chacun la sienne — et se dit « document personnel ».

  🔗 L'export est un LIEN, que `#lib/ouverture-pdf` suit : le sablier clignote pendant la
  préparation, puis la fiche s'ouvre (#4099).
-->
<script lang="ts">
	import type { ConstatPatrimoine } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import BoutonLien from '#lib/components/BoutonLien.svelte';
	import ConstatsLots from '#lib/components/ConstatsLots.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import IconeAttente from '#lib/components/IconeAttente.svelte';
	import { fmtDate, jourIso } from '#lib/date.ts';
	import { lienDeFiche, type SectionDeFiche, type TypeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { ouverturePdf } from '#lib/ouverture-pdf.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import SectionFiche from './SectionFiche.svelte';

	export let type: TypeFiche;
	export let id: number | string;
	export let titre: string;
	/** Ce qui situe la fiche sous son titre — « Bât. 1 · 3ème étage ». */
	export let sousTitre = '';
	export let urlPdf: string;
	/** Les sections propres à la fiche ; « À vérifier » s'y ajoute, la dernière. */
	export let sections: SectionDeFiche[];
	/** `null` : la fiche que la personne lit d'elle-même. */
	export let aVerifier: ConstatPatrimoine[] | null;

	const pdf = ouverturePdf();

	let toutes: SectionDeFiche[];
	$: toutes = aVerifier
		? [...sections, { code: 'a-verifier', titre: $t('À vérifier'), compte: aVerifier.length }]
		: sections;
</script>

<header class="entete">
	<div>
		<h2 class="titre">{titre}</h2>
		{#if sousTitre}
			<p class="sous-titre">{sousTitre}</p>
		{/if}
		<div class="pastilles">
			<slot name="pastilles" />
			{#if aVerifier?.length}
				<Badge teinte="badge-orange">{$t('{n} à vérifier', { n: aVerifier.length })}</Badge>
			{/if}
		</div>
	</div>
	<div class="gestes-fiche">
		{#if aVerifier}<BoutonLien chemin={lienDeFiche(type, id)} quoi={$t('la fiche')} />{/if}
		<a
			class="btn btn-outline"
			href={urlPdf}
			target="_blank"
			rel="noopener"
			aria-busy={$pdf.has(urlPdf)}
			on:click={(e) => pdf.suivre(e, urlPdf)}
		>
			<IconeAttente enCours={$pdf.has(urlPdf)}><IconeAction icone="file-text" /></IconeAttente>
			{$t('Exporter en PDF')}
		</a>
	</div>
</header>

<nav class="sommaire" aria-label={$t('Sommaire de la fiche')}>
	<ol>
		{#each toutes as s (s.code)}
			<li>
				<a href="#fiche-{s.code}">{s.titre}</a>
				{#if s.compte != null}
					<span class="compte">({s.compte})</span>
				{/if}
			</li>
		{/each}
	</ol>
</nav>

<slot />

{#if aVerifier}
	<SectionFiche sections={toutes} code="a-verifier">
		<ConstatsLots constats={aVerifier} videTexte={$t('Rien à vérifier.')} />
	</SectionFiche>
{/if}

<p class="pied">
	{$t('Fiche établie le {date}', { date: fmtDate(jourIso()) })}{SEPARATEUR.point}{aVerifier
		? $t('confidentielle, réservée au conseil syndical')
		: $t('document personnel')}
</p>

<style>
	.entete {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.75rem 1rem;
	}
	.titre {
		font-size: var(--fs-titre);
		font-weight: 600;
		margin: 0;
		overflow-wrap: anywhere;
	}
	.sous-titre {
		margin: 0.15rem 0 0;
		color: var(--color-text-muted);
	}
	.pastilles {
		display: flex;
		flex-wrap: wrap;
		gap: 0.3rem;
		margin-top: 0.4rem;
	}
	.gestes-fiche {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}
	.sommaire ol {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 1.25rem;
		margin: 1rem 0 0;
		padding-left: 1.25rem;
		font-size: var(--fs-sm);
	}
	.sommaire a {
		color: var(--color-primary);
	}
	.compte {
		color: var(--color-text-muted);
	}
	.pied {
		margin: 1.25rem 0 0;
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
</style>
