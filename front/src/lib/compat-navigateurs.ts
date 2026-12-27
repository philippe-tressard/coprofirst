/**
 * **Ce que Safari 14.1 à 15.3 n'a pas** — trois méthodes, posées seulement si elles manquent.
 *
 * Un iPad ancien qui n'a pas été mis à jour reste sur ces versions. La SYNTAXE plus récente est
 * récrite à la construction (`build.target`, `vite.config.ts`) ; une MÉTHODE absente, elle, ne se
 * récrit pas : `Object.hasOwn`, `.at()` et `.findLast()` (Safari 15.4) lèveraient à l'usage, dans
 * notre code comme dans une dépendance.
 *
 * Premier import de `hooks.client.ts`, que SvelteKit charge avant tout écran. Rien n'est remplacé
 * là où le navigateur sait déjà faire. 🔒 `e2e/navigateur-ancien.spec.ts` ·
 * `npm run lint:navigateurs-anciens` (la syntaxe, sur le bundle).
 */

function poser(cible: object, nom: string, valeur: unknown) {
	if (nom in cible) return;
	//  Non énumérable, comme une méthode native : un `for…in` ne doit pas la rencontrer.
	Object.defineProperty(cible, nom, { value: valeur, writable: true, configurable: true });
}

function at(this: ArrayLike<unknown>, index: number) {
	const i = Math.trunc(index) || 0;
	return this[i < 0 ? this.length + i : i];
}

function findLast(
	this: ArrayLike<unknown>,
	garde: (valeur: unknown, index: number, liste: ArrayLike<unknown>) => unknown,
	contexte?: unknown,
) {
	for (let i = this.length - 1; i >= 0; i--)
		if (garde.call(contexte, this[i], i, this)) return this[i];
	return undefined;
}

poser(Object, 'hasOwn', (objet: object, cle: PropertyKey) =>
	Object.prototype.hasOwnProperty.call(objet, cle),
);
const TABLEAU_TYPE = Object.getPrototypeOf(Uint8Array.prototype) as object;
for (const cible of [Array.prototype, String.prototype, TABLEAU_TYPE]) poser(cible, 'at', at);
for (const cible of [Array.prototype, TABLEAU_TYPE]) poser(cible, 'findLast', findLast);
