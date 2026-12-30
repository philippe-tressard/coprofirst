<!--
  Mettre des badges en stock (#4370) : une case par stock, un code par ligne. C'est le même
  écran pour l'initialiser et pour y ajouter une commande reçue.

  Chaque code se vérifie pendant la saisie : écrit deux fois, déjà en stock ou au nom de
  quelqu'un, il est laissé de côté, et l'écran le dit avant d'enregistrer. À l'initialisation,
  une case laissée vide note « 0 » : c'est un compte, pas un oubli.
-->
<script lang="ts">
	import { onDestroy } from 'svelte';
	import {
		stockBadges,
		type EntreeStock,
		type EntreeStockLue,
		type StockBadges,
	} from '#lib/api/index.ts';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { cleStock, decouperCodes, phraseEcart } from '#lib/demandes-acces.ts';
	import { messageErreur, tenter } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { fmtNombre } from '#lib/utils.ts';

	export let stock: StockBadges;
	/** N'ouvrir que ce type : la demande qui attend un Vigik. `''` : tous. */
	export let type = '';
	export let onAnnuler: () => void;
	export let onAjoute: (maj: StockBadges) => void;

	/** Laisser finir le mot avant de demander au serveur. */
	const ATTENTE_MS = 400;

	const cases = stock.lignes.filter((l) => !l.sans_batiment && (!type || l.type === type));
	const initiale = cases.some((l) => !l.compte);
	//  À l'initialisation, on ne montre que ce qui reste à compter.
	const montrees = initiale ? cases.filter((l) => !l.compte) : cases;

	let textes: Record<string, string> = Object.fromEntries(montrees.map((l) => [cleStock(l), '']));
	let lues: EntreeStockLue[] = [];
	let nonVerifie = '';
	let enCours = false;
	let minuterie: ReturnType<typeof setTimeout> | undefined;
	let tour = 0;

	$: entrees = montrees.map((l) => ({
		type: l.type,
		batiment_id: l.batiment_id,
		codes: textes[cleStock(l)],
	}));
	$: ecrits = entrees.filter((e) => decouperCodes(e.codes).length);
	$: total = ecrits.reduce((n, e) => n + decouperCodes(e.codes).length, 0);
	$: ecartes = lues.reduce((n, e) => n + e.ecartes.length, 0);
	$: retenus = Math.max(total - ecartes, 0);
	$: vides = initiale ? montrees.filter((l) => !decouperCodes(textes[cleStock(l)]).length) : [];
	$: verifier(ecrits);

	function verifier(aLire: EntreeStock[]) {
		clearTimeout(minuterie);
		const moi = ++tour;
		if (!aLire.length) {
			lues = [];
			nonVerifie = '';
			return;
		}
		minuterie = setTimeout(async () => {
			try {
				const lu = await stockBadges.ajouter(aLire, true);
				if (moi !== tour) return; // on a continué d'écrire
				lues = lu.entrees;
				nonVerifie = '';
			} catch (e) {
				if (moi === tour) nonVerifie = messageErreur(e);
			}
		}, ATTENTE_MS);
	}
	onDestroy(() => {
		clearTimeout(minuterie);
		tour += 1;
	});

	const ecartsDe = (cle: string, toutes: EntreeStockLue[]) =>
		toutes.find((e) => cleStock(e) === cle)?.ecartes ?? [];

	async function enregistrer() {
		enCours = true;
		await tenter(async () => {
			const { stock: maj } = await stockBadges.ajouter(initiale ? entrees : ecrits, false);
			if (maj) onAjoute(maj);
		}, $t('Stock enregistré'));
		enCours = false;
	}
</script>

<div class="ajout">
	<FormulaireCreation titre={initiale ? $t('Initialiser le stock') : $t('Ajouter au stock')}>
		<form on:submit|preventDefault={enregistrer}>
			<p class="aide">
				{$t(
					'Écrivez ou collez les codes gardés en réserve, un par ligne. Ils rejoignent la liste des badges, « En stock ».',
				)}
			</p>
			<div class="form-grid cases">
				{#each montrees as l (cleStock(l))}
					{@const cle = cleStock(l)}
					{@const n = decouperCodes(textes[cle]).length}
					<div class="field">
						<label for="stock-{cle}">{l.libelle}</label>
						<textarea
							id="stock-{cle}"
							rows="4"
							bind:value={textes[cle]}
							autocomplete="off"
							spellcheck="false"
							placeholder={l.type === 'vigik' ? 'V-2101\nV-2102' : '417D5927\n417D5928'}></textarea>
						<span class="aide">
							{#if n}
								{$tn('{n} code', '{n} codes', n)}
							{:else if l.nombre}
								{$t('{n} dans la liste', { n: fmtNombre(l.nombre) })}
							{/if}
						</span>
						{#each ecartsDe(cle, lues) as ecart (`${ecart.code}-${ecart.motif}`)}
							<span class="aide ecart">{phraseEcart(ecart, $t)}</span>
						{/each}
					</div>
				{/each}
			</div>
			<p class="aide" role="status">
				{#if retenus}
					{$tn('{n} badge entrera en stock.', '{n} badges entreront en stock.', retenus)}
				{/if}
				{#if ecartes}
					{$tn('{n} code sera laissé de côté.', '{n} codes seront laissés de côté.', ecartes)}
				{/if}
				{#if vides.length}
					{$t('Rien à ajouter pour : {stocks}. Une case vide compte pour zéro.', {
						stocks: vides.map((l) => l.libelle).join(' ; '),
					})}
				{/if}
			</p>
			{#if nonVerifie}
				<EncartAvertissement role="note">
					{$t('Codes non vérifiés pour l’instant.')}
					{nonVerifie}
				</EncartAvertissement>
			{/if}
			<PiedFormulaire {enCours} desactive={!retenus && !initiale} on:annule={onAnnuler} />
		</form>
	</FormulaireCreation>
</div>

<style>
	.ajout {
		margin-top: 1rem;
	}
	.cases {
		margin: 0.8rem 0;
	}
	.field textarea {
		font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
	}
	.ecart {
		color: var(--color-warning-texte);
	}
</style>
