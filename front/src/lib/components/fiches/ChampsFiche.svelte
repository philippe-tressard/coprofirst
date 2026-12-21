<!--
  **Les champs d'une fiche du conseil**, en liste de définitions (#3780) : l'appelant écrit
  ses `<dt>` et ses `<dd>`, la mise en forme est ici — identité, participation, compte.
  Un champ SANS valeur ne s'écrit pas : la fiche ne montre pas de ligne vide.
-->
<dl class="champs-fiche">
	<slot />
</dl>

<style>
	.champs-fiche {
		display: grid;
		grid-template-columns: minmax(8rem, auto) 1fr;
		gap: 0.4rem 1rem;
		margin: 0;
	}
	/*  `:global` : les lignes sont rendues par l'appelant. */
	.champs-fiche :global(dt) {
		font-weight: 500;
		color: var(--color-text-muted);
	}
	.champs-fiche :global(dd) {
		margin: 0;
		overflow-wrap: anywhere;
	}
</style>
