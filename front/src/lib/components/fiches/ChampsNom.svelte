<!-- Le nom d'une personne sans compte, ou d'une société (#4129) : elle n'a pas de prénom. -->
<script lang="ts">
	import { t } from '#lib/i18n/index.ts';

	export let prenom = '';
	export let nom = '';
	export let onSaisie: (champs: { prenom?: string; nom?: string }) => void;
</script>

<div class="form-grid form-grid-2">
	<label class="field">
		{$t('Prénom')}
		<input
			type="text"
			maxlength="120"
			value={prenom}
			on:input={(e) => onSaisie({ prenom: e.currentTarget.value })}
		/>
	</label>
	<label class="field">
		{$t('Nom ou société')}
		<input
			type="text"
			maxlength="120"
			value={nom}
			on:input={(e) => onSaisie({ nom: e.currentTarget.value })}
		/>
	</label>
</div>
