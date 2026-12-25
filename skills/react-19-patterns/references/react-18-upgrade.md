# Upgrading a codebase from React 18 to React 19

Read this only when the task is the version bump itself.

## Order of work

```
- [ ] 1. Upgrade to the latest 18.3.x first and fix every new console warning
- [ ] 2. Bump react, react-dom, @types/react, @types/react-dom together
- [ ] 3. Run the codemods (needs network for npx)
- [ ] 4. Fix type errors
- [ ] 5. Upgrade libraries that pin React 18 peer ranges
- [ ] 6. Run the full test suite and a manual smoke pass
```

React 18.3 exists only to print deprecation warnings for APIs removed in 19. Running the
app and tests on 18.3 first turns the upgrade into a list of warnings to clear.

## Install

```bash
npm install react@^19 react-dom@^19
npm install -D @types/react@^19 @types/react-dom@^19
```

Use the project's package manager from `AGENTS.md` or the lockfile. Installing packages
needs network access; in a sandbox without it, ask the user to approve or to run it.

## Codemods

```bash
npx codemod@latest react/19/migration-recipe        # runtime API changes
npx types-react-codemod@latest preset-19 ./src      # type-level changes
```

Review the diff file by file; codemods handle the common shapes, not every one.

## Removed or changed APIs

| React 18 | React 19 replacement |
|---|---|
| `ReactDOM.render`, `ReactDOM.hydrate` | `createRoot(el).render()`, `hydrateRoot(el, <App />)` |
| `unmountComponentAtNode` | `root.unmount()` |
| `ReactDOM.findDOMNode` | a ref on the DOM node |
| `propTypes` on function components | TypeScript or runtime validation at boundaries (silently ignored now) |
| `defaultProps` on function components | ES default parameters |
| String refs (`ref="input"`) | callback refs or `useRef` |
| Legacy context (`contextTypes`, `getChildContext`) | `createContext` |
| `react-test-renderer/shallow` | Testing Library; test renderer is deprecated |
| `act` from `react-dom/test-utils` | `act` from `react` |
| `element.ref` access | `element.props.ref` |

## Type changes that cause most errors

- `useRef()` with no argument is an error; pass `null` or an initial value.
- `ReactElement` props default to `unknown` instead of `any`.
- The global `JSX` namespace is gone; use `React.JSX`.
- Ref callbacks with an implicit return fail because returns are now cleanup functions.

## Behavior changes to test for

- Errors thrown during render are no longer re-thrown; they go to
  `window.reportError` (uncaught) or `console.error` (caught by a boundary). Use the
  `onUncaughtError` and `onCaughtError` options of `createRoot` to report them.
- Suspense no longer pre-renders siblings before committing a fallback, so fallbacks
  show sooner; waterfalls inside one Suspense boundary become more visible.
- `useFormState` from `react-dom` is renamed `useActionState` and moved to `react`;
  the new hook also returns `isPending`.

## Libraries

Run `npm ls react` and look for packages with `peerDependencies` on `react@^18` only.
Common ones that needed majors: state managers, form libraries, animation libraries,
testing utilities. Upgrade them in the same branch; do not use `--force` or
`--legacy-peer-deps` to hide a mismatch without checking the library supports 19.
