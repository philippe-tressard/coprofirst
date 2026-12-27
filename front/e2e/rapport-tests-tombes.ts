/*
 *  **Les tests tombés, rangés pour l'alerte de CI** (coprofirst-ios#841).
 *
 *  L'alerte d'échec (`scripts/ci/signaler_echec_ci.py`) se tait 12 h pour une même CAUSE :
 *  il lui faut le nom des tests, pas seulement l'étape. Ce rapporteur les ajoute au fichier
 *  que pytest remplit aussi, dans le dossier temporaire du runner. Au poste, il ne fait rien.
 *
 *  🔒 `api/tests/test_alerte_ci_causes.py` tient le nom du fichier d'accord des deux côtés.
 */
import { appendFileSync } from 'node:fs';
import { join } from 'node:path';
import type { FullConfig, Reporter, Suite } from '@playwright/test/reporter';

const FICHIER = 'tests-tombes.txt';

export default class RapportTestsTombes implements Reporter {
	private suite: Suite | undefined;

	onBegin(_config: FullConfig, suite: Suite): void {
		this.suite = suite;
	}

	onEnd(): void {
		const dossier = process.env.RUNNER_TEMP;
		if (!dossier) return;
		//  `outcome()` juge après les reprises : un test repassé au vert n'est pas tombé.
		const tombes = (this.suite?.allTests() ?? []).filter((t) => t.outcome() === 'unexpected');
		const noms = tombes.map((t) => t.titlePath().filter(Boolean).join(' › ').replace(/\s+/g, ' '));
		if (noms.length) appendFileSync(join(dossier, FICHIER), noms.join('\n') + '\n');
	}
}
