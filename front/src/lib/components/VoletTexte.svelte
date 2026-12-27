<!--
  Un texte d'aide ou d'information replié sous son titre — sorti d'`AidePasskeys` le
  26/12/2026, quand l'information de l'inscription en a eu besoin (#3303).

  `<details>` natif : le clavier, le lecteur d'écran et « un seul ouvert à la fois »
  (`#lib/accordeon.unSeulDetailsOuvert`, posé par le layout) sont ceux du navigateur.
-->
<script lang="ts">
	export let titre: string;
</script>

<details class="volet-texte">
	<summary class="volet-texte-titre">{titre}</summary>
	<slot />
</details>

<style>
	.volet-texte {
		margin-top: 0.35rem;
	}
	.volet-texte-titre {
		width: fit-content;
		padding: 0.35rem 0;
		cursor: pointer;
		font-size: var(--fs-md);
		color: var(--color-text-muted);
	}
	@media (hover: hover) and (pointer: fine) {
		.volet-texte-titre:hover {
			color: var(--color-text);
		}
	}
	/*  Cible tactile (socle 11 §10) : la ligne entière, au pouce. */
	@media (max-width: 480px) {
		.volet-texte-titre {
			width: auto;
			min-height: 44px;
			padding: 0.85rem 0;
		}
	}
</style>
