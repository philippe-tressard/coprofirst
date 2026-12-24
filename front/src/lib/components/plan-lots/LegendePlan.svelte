<!--  La légende d'un niveau (#3931, #3999) : ses teintes, puis ses signes — servies par l'API.  -->
<script lang="ts">
	import type { NiveauATracer } from '#lib/api/index.ts';
	import Icon from '#lib/components/Icon.svelte';
	import { pictogrammeDe } from '#lib/plan/signes.ts';
	import { teinteDe } from '#lib/plan/teintes.ts';

	export let niveau: NiveauATracer;
</script>

<ul>
	{#each niveau.legende as l (l.teinte)}
		{@const teinte = teinteDe(l.teinte)}
		<li>
			<span
				class="pastille"
				class:murs={l.teinte === 'box'}
				style:background={teinte.fond}
				style:border-color={teinte.trait}
			></span>{l.libelle}
		</li>
	{/each}
	{#each niveau.legende_signes as s (s.nature)}
		{@const picto = pictogrammeDe(s.nature)}
		<li>
			<span class="signe" style:background={picto.fond}>
				<Icon name={picto.icone} size={12} />
			</span>{s.libelle}
		</li>
	{/each}
</ul>

<style>
	ul {
		display: flex;
		flex-wrap: wrap;
		gap: 0.3rem 1rem;
		margin: 0.6rem 0 0;
		padding: 0;
		list-style: none;
		font-size: var(--fs-sm);
	}
	li {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
	}
	.pastille {
		width: 0.9rem;
		height: 0.9rem;
		border: 1.5px solid;
		border-radius: 3px;
	}
	/*  Le trait de mur du dessin (`ZoneTracee`). */
	.pastille.murs {
		border-width: 2.5px;
		border-radius: 0;
	}
	.signe {
		display: grid;
		place-items: center;
		width: 1.1rem;
		height: 1.1rem;
		border-radius: 50%;
		color: var(--color-sur-plein);
	}
</style>
