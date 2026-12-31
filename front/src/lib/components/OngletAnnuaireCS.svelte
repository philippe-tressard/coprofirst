<!--
  L'onglet ANNUAIRE de l'Espace CS — le lien vers les consignes, les consignes de
  la fiche arrivant, le conseil syndical et le syndic.

  Extrait de `espace-cs/+page.svelte` le 12/10/2026 (#1844) : l'onglet se charge
  au geste, en UN morceau, plutôt que trois composants différés côte à côte — la
  page repassait au-dessus de 500 lignes.

  Il n'attend plus de données de référence (#2522) : le rapprochement d'un nom
  saisi se demande au serveur, fiche par fiche (`#lib/annuaire-rapprochement`).

  Les deux consignes sont pliées à l'arrivée (arbitrage n° 143) : on vient ici pour un
  contact, et elles s'affichaient en entier au-dessus du premier. Une à la fois (n° 17).
-->
<script lang="ts">
	import AnnuaireConseil from '#lib/components/AnnuaireConseil.svelte';
	import AnnuaireSyndic from '#lib/components/AnnuaireSyndic.svelte';
	import ConsignesArrivant from '#lib/components/ConsignesArrivant.svelte';
	import ConsignesArrivantAnglais from '#lib/components/ConsignesArrivantAnglais.svelte';
	import Drapeau from '#lib/components/Drapeau.svelte';
	import LienConsignes from '#lib/components/LienConsignes.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { basculer } from '#lib/accordeon.ts';
	import { LANGUES_AFFICHEES, t } from '#lib/i18n/index.ts';

	let ouverte: 'fr' | 'en' | null = null;
</script>

<!--  La fiche s'imprime en français ou en anglais, au choix (#3338) ; chaque langue derrière
      son drapeau, les boutons comme les deux titres des consignes (#3359). -->
<LienConsignes choixLangue />

<!--  Ce que la fiche imprime sous « Consignes de la copropriété » (#1727). -->
<section class="annuaire-section consignes-pliees">
	<!--  `garder` : une saisie commencée survit au repli. -->
	<SectionRepliee
		titre={$t('Consignes de la fiche arrivant')}
		niveau={2}
		ouvert={ouverte === 'fr'}
		surBascule={() => (ouverte = basculer(ouverte, 'fr'))}
		enSerie
		garder
	>
		<Drapeau slot="avant" pays={LANGUES_AFFICHEES.fr.drapeau} />
		<ConsignesArrivant />
	</SectionRepliee>
</section>

<!--  Leur version anglaise, proposée par le produit, relue et validée par le conseil (#3338). -->
<section class="annuaire-section">
	<ConsignesArrivantAnglais
		ouvert={ouverte === 'en'}
		surBascule={() => (ouverte = basculer(ouverte, 'en'))}
	/>
</section>

<section class="annuaire-section">
	<div class="annuaire-section-header">
		<h2 class="section-title">{$t('Conseil Syndical')}</h2>
	</div>
	<AnnuaireConseil />
</section>

<section class="annuaire-section">
	<div class="annuaire-section-header">
		<h2 class="section-title">{$t('Syndic')}</h2>
	</div>
	<AnnuaireSyndic />
</section>

<style>
	/*  L'annuaire porte son style avec son balisage — `AnnuaireConseil`,
	    `AnnuaireSyndic`, et `CarteMembre` pour ce qui s'écrit dans ses
	    emplacements (#779, 29/09/2026). Ne restent ici que ses sections. */
	.annuaire-section {
		margin-bottom: 2.5rem;
		max-width: 780px;
	}
	/*  Deux bandeaux qui se suivent : l'écart d'une série, pas celui de deux sections. */
	.consignes-pliees {
		margin-bottom: 0;
	}
	.annuaire-section-header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 0.75rem;
	}
	.section-title {
		margin: 0;
	} /* la charte pose `margin-bottom` (#607) */
</style>
