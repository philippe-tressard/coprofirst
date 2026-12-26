<!-- Les réponses sur l'arrivée ou l'achat (#4130), telles que la personne ou le conseil les lit. -->
<script lang="ts">
	import type { ArriveeDeclaree } from '#lib/api/index.ts';
	import { lignesDeLArrivee } from '#lib/arrivee-declaree.ts';
	import ChampsFiche from '#lib/components/fiches/ChampsFiche.svelte';
	import { t } from '#lib/i18n/index.ts';

	export let arrivee: ArriveeDeclaree;
	export let statut: string;
	/** Le conseil lit aussi « non précisé ». */
	export let avecVides = false;
	export let avecSociete = true;
</script>

<ChampsFiche>
	{#each lignesDeLArrivee(arrivee, statut, $t, { avecVides, avecSociete }) as l (l.libelle)}
		<dt>{l.libelle}</dt>
		<dd>{l.valeur}</dd>
	{/each}
</ChampsFiche>
