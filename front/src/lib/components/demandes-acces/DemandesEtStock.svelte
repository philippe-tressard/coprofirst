<!--
  Les deux blocs du conseil au-dessus du registre des badges (#4370) : les demandes à traiter et
  le stock. Un seul lit le stock pour les deux : ce qu'une demande prend quitte la ligne d'à
  côté, ce qu'on ajoute se propose à la demande qui l'attendait.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { stockBadges, type LigneStock, type StockBadges } from '#lib/api/index.ts';
	import { revelerCible } from '#lib/deepLink.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import BlocStock from './BlocStock.svelte';
	import DemandesATraiter from './DemandesATraiter.svelte';

	/** Avance quand la liste des badges change : le stock en est le compte. */
	export let version = 0;
	export let onVoirLeStock: (ligne: LigneStock) => void;
	/** Une demande ou une entrée en stock a changé la liste des badges. */
	export let onRegistre: () => void;

	let stock: StockBadges | null = null;
	let erreur = '';
	let ajout: string | null = null;
	/** Les codes libres d'une demande ouverte se relisent. */
	let revision = 0;

	async function lire() {
		try {
			stock = await stockBadges.get();
			erreur = '';
		} catch (e) {
			erreur = messageErreur(e);
		}
	}
	onMount(lire);

	let vue = version;
	$: if (version !== vue) suivre(version);
	function suivre(v: number) {
		vue = v;
		revision += 1;
		void lire();
	}

	function mouvement() {
		void lire();
		onRegistre();
	}

	function ajoute(maj: StockBadges) {
		stock = maj;
		revision += 1;
		onRegistre();
	}

	function ouvrirAjout(type: string) {
		ajout = type;
		revelerCible('stock-badges');
	}
</script>

<DemandesATraiter {revision} onMouvement={mouvement} onAjouterAuStock={ouvrirAjout} />
<div id="stock-badges">
	<BlocStock
		{stock}
		{erreur}
		bind:ajout
		onVoir={onVoirLeStock}
		onAjoute={ajoute}
		onEnvoye={(maj) => (stock = maj)}
	/>
</div>
