<!--
  Le CADRE d'un geste ouvert dans la carte de son objet — l'encadré, et le pied.

  ## Pourquoi ce composant (12/09/2026, #889)

  L'arbitrage « les gestes courts s'ouvrent dans la carte » a produit **trois**
  encadrés en deux lots, et ils différaient déjà :

  | Écran | Ce qu'il écrivait |
  |---|---|
  | `admin` | une ligne de tableau `background: --color-bg-alt`, `padding: 1rem` |
  | `espace-cs` | une carte aux coins du haut carrés, `border-top: none` |
  | `mon-lot` | un encadré `padding: .75rem`, sa propre bordure |

  Trois fois la même intention — *ceci est un geste, attaché à l'objet au-dessus* —
  et trois apparences. C'est la duplication au moment où elle naît : la corriger
  maintenant coûte un composant, la corriger dans six mois coûtera un audit.

  🔴 Il ne porte PAS le geste, seulement son cadre : l'appelant met ses champs
  dans le slot et reçoit `annule` / `enregistre`. Un composant qui saurait aussi
  *quoi faire* redeviendrait un écran, et il y en aurait un par geste.

  ⚠️ Le pied passe par `PiedFormulaire` — jamais deux boutons écrits à la main
  (#396 : neuf pieds, deux orthographes du même événement, trois « Annuler » sans
  `type="button"`).
-->
<script lang="ts">
	import PiedFormulaire from './PiedFormulaire.svelte';
	import PhraseBalisee from './PhraseBalisee.svelte';

	/**  Ce que le geste demande de confirmer, en une phrase DÉJÀ traduite, ses
	 *  variables laissées en place : `$t('Confirmer la fin du bail de {nom} ?')`.
	 *
	 *  🔴 Plus de HTML dans la question (#3499). Elle était rendue par
	 *  `{@html safeRichContent(question)}`, l'appelant y glissant un `<strong>`
	 *  autour d'un nom venu de la BASE — assaini, mais coupé en deux clés que
	 *  l'anglais ne pouvait pas réordonner. Le mot en valeur passe désormais par
	 *  `gras`, rendu par `PhraseBalisee` : du texte, jamais du HTML. */
	export let question = '';
	/**  Les variables de `question` à mettre en gras (`{ nom: … }`). */
	export let gras: Record<string, string | number> = {};
	export let enCours = false;
	/** La saisie du geste est incomplète : on ne valide pas encore (`PiedFormulaire`). */
	export let desactive = false;
	/**  Le geste est-il destructif ? Le pied le dit alors en rouge — c'est la
	 *   seule variante admise, et elle porte sur le SENS, pas sur l'écran. */
	export let danger = false;
	/**  Le libellé du bouton qui valide, quand « Enregistrer » ne dit pas le geste. */
	export let libelle: string | undefined = undefined;
	/**  Celui du bouton qui sort, quand « Annuler » mentirait : l'étape suivante d'une demande
	 *   n'a rien à annuler, elle se fait « Plus tard » (#4370). */
	export let libelleAnnuler: string | undefined = undefined;

	export let onAnnuler: () => void = () => {};
	export let onValider: () => void = () => {};
</script>

<div class="geste" class:geste--danger={danger}>
	{#if question}
		<p class="geste-question"><PhraseBalisee phrase={question} {gras} /></p>
	{/if}
	<slot />
	<!--  `soumission={false}` : ce geste s'ouvre dans une carte, pas dans un
	      `<form>`. Sans cela le bouton serait un `submit` orphelin, donc
	      inerte — c'est le défaut #1132, trouvé ici par la même sonde. -->
	<PiedFormulaire
		{enCours}
		{desactive}
		{danger}
		{libelle}
		{libelleAnnuler}
		soumission={false}
		on:annule={onAnnuler}
		on:enregistre={onValider}
	/>
</div>

<style>
	/*  Un encadré discret, pas une carte : la carte, c'est l'objet au-dessus.
	    Deux bordures pour un seul objet, c'est le défaut de #425. */
	.geste {
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		background: var(--color-neutre-fond);
		padding: 0.75rem;
		margin-bottom: 0.75rem;
	}
	/*  Le liseré rouge dit ce que le bouton dira : le geste ne se répare pas. */
	.geste--danger {
		border-left: 3px solid var(--color-danger);
	}
	.geste-question {
		margin: 0 0 0.6rem;
	}
</style>
