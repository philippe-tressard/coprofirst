<!--
  **Créer un périmètre** — au premier niveau, ou sous un autre.

  Sortie d'`OngletPerimetres` le 31/12/2026 (#4437), sur le modèle de
  `BoiteDuplicationPerimetre` : l'onglet dit OÙ la boîte s'ouvre, elle porte sa
  saisie et son enregistrement. Les champs et la règle d'activation restent ceux
  de `BoiteNouveauPerimetre`.

  L'icône ne se demande qu'ICI, pas à la duplication : une copie garde celle de
  sa source (`CHAMPS_RECOPIES`, côté serveur), et un choix affiché là ne partirait
  pas.
-->
<script lang="ts">
	import { createEventDispatcher } from 'svelte';
	import BoiteNouveauPerimetre from '#lib/components/BoiteNouveauPerimetre.svelte';
	import ChampIconePerimetre from '#lib/components/ChampIconePerimetre.svelte';
	import { perimetres as perimetresApi } from '#lib/api/index.ts';
	import { relireApresEcriture, tenter } from '#lib/erreurs.ts';
	import { codeSousParent, type Perimetre } from '#lib/perimetres/index.ts';
	import { rechargerPerimetres } from '#lib/stores/perimetres.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Le nœud sous lequel on crée ; `null` = premier niveau. */
	export let parent: Perimetre | null = null;

	const dispatch = createEventDispatcher<{ annule: void; fini: void }>();

	let nouveau = { code: '', libelle: '', description: '' };
	let icone = '';
	let enregistrement = false;

	//  Le code est proposé à partir du libellé et du parent, mais reste modifiable :
	//  il est IMMUABLE après création (il est stocké dans les contenus publiés), donc
	//  c'est le seul moment où on peut le choisir.
	$: codePropose = codeSousParent(parent?.code ?? null, nouveau.libelle);

	async function enregistrer() {
		enregistrement = true;
		await tenter(
			async () => {
				await perimetresApi.create({
					code: (nouveau.code || codePropose).trim(),
					libelle: nouveau.libelle.trim(),
					description: nouveau.description,
					icone: icone || null,
					parent: parent?.code ?? null,
				});
				await relireApresEcriture(rechargerPerimetres);
				dispatch('fini');
			},
			$t('Périmètre créé'),
			$t('Erreur à la création'),
		);
		enregistrement = false;
	}
</script>

<BoiteNouveauPerimetre
	titre={parent
		? $t('Sous-périmètre de {libelle}', { libelle: parent.libelle })
		: $t('Nouveau périmètre de premier niveau')}
	encadre={parent === null}
	bind:nouveau
	{codePropose}
	{enregistrement}
	on:annule={() => dispatch('annule')}
	on:enregistre={enregistrer}
>
	<ChampIconePerimetre bind:valeur={icone} />
</BoiteNouveauPerimetre>
