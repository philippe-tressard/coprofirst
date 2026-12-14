<script lang="ts">
	/**
	 * Le badge « 🔹 périmètre » d'une carte — **une seule écriture**.
	 *
	 * Neuf copies du même bloc l'avaient précédé ; il les a remplacées, puis il a
	 * cessé de COMPOSER le lieu (#2633, 11/11/2026) : le libellé est SERVI avec
	 * chaque contenu (`perimetre_libelle`, `api/app/utils/perimetres/servi.py`), que
	 * l'app iOS lit aussi. Il valait `""` pour le périmètre par défaut, que le badge
	 * tait. Les écueils d'avant — l'arbre arrivé après la carte, `relire()` (#947) —
	 * ne se posent plus : il n'y a plus rien à recalculer ici.
	 */

	/** Le libellé SERVI (`perimetre_libelle`) — `""` : le badge se tait. */
	export let libelle: string | null | undefined = undefined;

	//  La couleur : `gray`, partout. Elle variait d'un écran à l'autre (`blue` aux
	//  sondages et au calendrier, `purple` aux documents) ; ces écrans ont rejoint la
	//  carte commune (#1388, #1819), et le ton jamais plus passé est retiré (#3510).

	$: texte = libelle ?? '';
</script>

{#if texte}
	<!--  `badge-perimetre` est la prise stable par laquelle un écran positionne le
	      badge — en `:global()` borné, puisqu'il est rendu par CE composant. -->
	<span class="badge badge-gray badge-perimetre">🔹 {texte}</span>
{:else}
	<!--  Ce qu'un écran veut montrer À LA PLACE quand il n'y a pas de périmètre à
	      nommer. La plupart ne montrent rien — c'est le cas par défaut, un slot
	      vide. La liste des documents de la résidence, elle, affiche « Copropriété »
	      plutôt qu'un blanc : la règle d'affichage lui appartient, la décision
	      d'afficher ou non reste ici. -->
	<slot />
{/if}
