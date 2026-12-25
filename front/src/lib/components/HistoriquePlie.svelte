<!--
  **Un historique plié, lu à son premier dépliage** (#3974) : l'écran s'ouvre pour agir,
  pas pour relire. Né d'`HistoriqueAccesBail` (les badges) quand l'historique du bail
  entier a demandé le même geste : la lecture, son attente, son échec et son vide vivent
  ici ; l'appelant ne donne que le titre, la route et la forme d'une ligne.
-->
<script lang="ts" generics="T">
	import type { Snippet } from 'svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';

	export let titre: string;
	export let titreVide: string;
	export let charger: () => Promise<T[]>;
	/**  Les lignes lues, rendues par l'appelant. */
	export let liste: Snippet<[T[]]>;

	/**  Change quand un geste vient d'être fait SOUS les yeux : l'historique s'ouvre et le montre. */
	export let revision = 0;

	let ouvert = false;
	let lignes: T[] | null = null;
	let chargement = false;
	let erreur = '';

	async function lire() {
		chargement = true;
		erreur = '';
		try {
			lignes = await charger();
		} catch (e) {
			erreur = messageErreur(e);
		} finally {
			chargement = false;
		}
	}

	$: if (revision > 0) {
		ouvert = true;
		void lire();
	}

	/**  Relu à CHAQUE dépliage : un geste fait entre-temps doit s'y lire. */
	function basculer() {
		ouvert = !ouvert;
		if (ouvert && !chargement) void lire();
	}
</script>

<SectionRepliee {titre} compte={lignes?.length ?? null} {ouvert} surBascule={basculer}>
	<EtatListe
		chargement={chargement && lignes === null}
		{erreur}
		vide={lignes?.length === 0}
		{titreVide}
	>
		{@render liste(lignes ?? [])}
	</EtatListe>
</SectionRepliee>
