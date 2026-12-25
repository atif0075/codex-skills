# Svelte 4 to Svelte 5 mapping

Read this when converting components by hand or reviewing what `sv migrate svelte-5`
produced. Left column is Svelte 4, right column is the runes-mode equivalent.

## Script

| Svelte 4 | Svelte 5 |
|---|---|
| `let count = 0` (top level, reactive) | `let count = $state(0)` |
| `export let name` | `let { name } = $props()` |
| `export let size = 'md'` | `let { size = 'md' } = $props()` |
| `export { klass as class }` | `let { class: klass } = $props()` |
| `$$props`, `$$restProps` | `let { a, b, ...rest } = $props()` |
| `$: doubled = count * 2` | `let doubled = $derived(count * 2)` |
| `$: { multi; line; derivation }` | `let x = $derived.by(() => { ...; return v })` |
| `$: if (open) document.body.classList.add('lock')` | `$effect(() => { if (open) { ...; return () => ... } })` |
| `$: console.log(value)` | `$inspect(value)` |
| `createEventDispatcher` + `dispatch('save', d)` | callback prop `onsave?.(d)` |
| `beforeUpdate` | `$effect.pre` |
| `afterUpdate` | `$effect` |
| `onMount`, `onDestroy` | unchanged (or `$effect` with cleanup) |
| `export function focus()` | unchanged; access via `bind:this` |
| `<svelte:options accessors />` | removed; expose via exports |
| `<svelte:options immutable />` | removed; use `$state.raw` for replace-only data |

## Template

| Svelte 4 | Svelte 5 |
|---|---|
| `on:click={handler}` | `onclick={handler}` |
| `on:click` (forwarding) | accept `onclick` prop and spread or pass it |
| `on:click|preventDefault={h}` | `onclick={(e) => { e.preventDefault(); h(e) }}` |
| `on:click|once` | wrap handler with a flag, or a small `once()` helper |
| `on:click|capture` | `onclickcapture={h}` |
| multiple `on:click` on one element | one `onclick` calling both functions |
| `<slot />` | `{@render children?.()}` with `children` from `$props()` |
| `<slot name="header" />` | `{@render header?.()}` |
| `<slot item={x} />` (slot props) | `{@render row(x)}`, parent writes `{#snippet row(x)}` |
| `<div slot="header">` in parent | `{#snippet header()}<div>...</div>{/snippet}` |
| `let:item` | snippet parameter |
| `$$slots.header` | `if (header)` on the snippet prop |
| `<svelte:component this={C} />` | `<C />` (components are dynamic by default) |
| `<svelte:fragment slot="x">` | `{#snippet x()}...{/snippet}` |

## Component API (imperative)

| Svelte 4 | Svelte 5 |
|---|---|
| `new App({ target, props })` | `mount(App, { target, props })` |
| `app.$destroy()` | `unmount(app)` |
| `app.$set({ x })` | pass a `$state` object as props and mutate it |
| `app.$on('event', cb)` | callback props passed to `mount` (the `events` option exists but is a legacy escape hatch) |
| `render(App, { props })` from `svelte/server` | `render(App, { props })` returns `{ head, body }` |
| type `SvelteComponent` | type `Component<Props>` |
| `ComponentProps<typeof X>` | unchanged, works with function components |

## Stores

Stores (`writable`, `readable`, `derived`, `$store` auto-subscription) still work in
Svelte 5 and in runes-mode components. Migrate them only when it simplifies code:

| Store pattern | Runes alternative |
|---|---|
| `writable(0)` in a module | object or class with `$state` in a `.svelte.ts` file |
| `derived(a, $a => ...)` | `$derived` field on the class |
| custom store with `subscribe` | class with `$state` fields and methods |
| store consumed outside Svelte (plain TS) | keep the store, or use `createSubscriber` from `svelte/reactivity` |

On the server (SvelteKit), both module-level stores and module-level `$state` are shared
between requests. Use context for per-request state in either version.

## Things the migration tool leaves for you

- `run(() => ...)` from `svelte/legacy`: decide `$derived` or `$effect`.
- `createBubbler()` / `handlers()` from `svelte/legacy`: event forwarding; replace with
  callback props.
- `<!-- @migration-task -->` comments: usually slots used in ways snippets cannot express
  automatically, or `$$props` access patterns.
- Mutations of props: become `$bindable` on the child and `bind:` in the parent, or a
  callback.
- CSS `:global` usage and class directives are unchanged; check component CSS only if
  you renamed props like `class`.
