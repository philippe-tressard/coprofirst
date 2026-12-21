<!--
  **Une section d'une fiche du conseil** (#3780) : son rang, son titre, son compte, puis
  son contenu. Le rang se LIT dans la liste des sections de la fiche — celle que le
  sommaire rend aussi : les deux ne peuvent pas se désaccorder.
-->
<script lang="ts">
	import type { SectionDeFiche } from '#lib/fiches.ts';

	export let sections: SectionDeFiche[];
	/** Le code de la section, tel que la liste le déclare. */
	export let code: string;

	$: rang = sections.findIndex((s) => s.code === code);
	$: section = sections[rang];
</script>

{#if section}
	<section class="card section-fiche" id="fiche-{code}" aria-labelledby="fiche-{code}-titre">
		<h3 class="section-title" id="fiche-{code}-titre">
			{rang + 1}. {section.titre}
			{#if section.compte != null}
				<span class="compte">({section.compte})</span>
			{/if}
		</h3>
		<slot />
	</section>
{/if}

<style>
	.section-fiche {
		margin-top: 1rem;
		/*  L'ancre du sommaire s'arrête SOUS la barre d'onglets, pas dessous. */
		scroll-margin-top: 5rem;
	}
	.compte {
		font-weight: 500;
	}
</style>
