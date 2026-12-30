<!--
  **Demander un nouvel accès, ou en déclarer un qu'on détient déjà.**

  ## Pourquoi séparé (12/09/2026, #928)

  `OngletAcces` est né au-dessus du plafond de modularité en extrayant l'écran
  `/acces-securite`. La coupe suit la nature : d'un côté **ce que je possède**
  (mes listes, leur historique), de l'autre **ce que je demande**.

  🔴 Les deux formulaires vont ensemble et ne vont qu'ensemble : ils remplissent
  la même table côté serveur, et l'utilisateur choisit entre eux — « je n'en ai
  pas, j'en veux un » contre « j'en ai un, il n'est pas chez vous ». Les séparer
  aurait donné deux composants dont chacun n'a de sens que si l'autre existe.

  ⚠️ Ils sont OUVERTS depuis l'en-tête de page, par deux boutons (#928), et non
  par des sections à faire défiler. Leur visibilité est donc une prop liée : un
  second état chez l'hôte finirait par se désaccorder de celui-ci.
-->
<script lang="ts">
	import type { MonLot } from '#lib/api/index.ts';
	import PiedFormulaire from '#lib/components/PiedFormulaire.svelte';
	import { TYPES_ACCES } from '#lib/types-acces.ts';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import FormulaireCreation from '#lib/components/FormulaireCreation.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import FormulaireDemandeAcces from '#lib/components/demandes-acces/FormulaireDemandeAcces.svelte';
	import { t } from '#lib/i18n/index.ts';

	/** Les formulaires ouverts — liés à l'en-tête, qui porte les boutons. */
	export let showForm = false;
	export let showDeclareForm = false;

	/** Les lots de l'utilisateur, pour rattacher la demande. */
	export let mesLots: MonLot[] = [];

	/**  Ce que l'hôte sait faire : il tient les listes, donc il enregistre.
	 *   Ce composant ne parle qu'à l'utilisateur. */
	/** Une demande vient de partir : elle entre dans « Mes demandes ». */
	export let demandeEnvoyee: () => void;
	export let declarerBadge: () => void;

	/** L'enregistrement d'une déclaration est en cours. */
	export let declaring = false;
	export let declareType = 'telecommande';
	export let declareCode = '';

	//  Les libellés de `TYPES_ACCES` restent en français dans la table : traduits au rendu.
	$: typesAcces = TYPES_ACCES.map((o) => ({ ...o, label: $t(o.label) }));
</script>

<FormulaireDemandeAcces bind:ouvert={showForm} {mesLots} onEnvoyee={demandeEnvoyee} />

{#if showDeclareForm}
	<FormulaireCreation titre={$t('Déclarer un accès existant')}>
		<form on:submit|preventDefault={declarerBadge}>
			<div>
				<div class="form-grid">
					<ChoixPastilles
						options={typesAcces}
						bind:valeur={declareType}
						tous={false}
						libelle={$t("Type d'accès")}
						libelleVisible
						requis
						radio="declare-type"
						defilante={false}
					/>
					<label class="field">
						<span>{$t('Code / référence')}<EtoileRequis vide={!declareCode.trim()} /></span>
						<input
							type="text"
							bind:value={declareCode}
							placeholder={$t('Ex : 1234567890')}
							class="texte-code"
							required
						/>
					</label>
				</div>
				<p class="effet-declaration">
					{$t(
						"Si ce code figure dans nos imports, l'entrée sera automatiquement liée à votre compte.",
					)}
				</p>
			</div>
			<PiedFormulaire enCours={declaring} on:annule={() => (showDeclareForm = false)} />
		</form>
	</FormulaireCreation>
{/if}

<style>
	.effet-declaration {
		font-size: var(--fs-md);
		color: var(--color-text-muted);
		margin: 0.5rem 0 0;
	}
</style>
