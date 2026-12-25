---
name: react-native-performance
description: Finds and fixes React Native performance problems with measurements - dropped frames on the JS and UI threads, slow FlatList scrolling fixed with FlashList, wasted re-renders found with the React DevTools Profiler and React Compiler, Reanimated worklets for gestures, image decoding, and cold start time with Hermes, lazy loading and Android vitals thresholds. Use when a list janks, a screen feels slow to open, typing lags, animations stutter, app startup is slow, or before a release on low-end Android devices.
license: MIT
---

# React Native performance

Done well means: every fix is justified by a before/after measurement on a release build
on a real low-to-mid-range Android device, the frame budget (16.7 ms at 60 Hz, 8.3 ms at
120 Hz) holds on the screens users scroll most, and cold start stays well under the Android
vitals "excessive" bar of 5 s.

## Rules before profiling

- Measure release builds only. Debug builds run unoptimised JS with dev checks and can be
  5-10x slower; numbers from them are meaningless.
- Measure on the slowest device you support (a cheap Android phone), not a flagship or
  the iOS simulator.
- Identify which thread drops frames. The React Native perf monitor (Dev Menu, Perf
  Monitor) shows JS and UI FPS separately:

| Symptom | Thread | Usual cause |
|---|---|---|
| JS FPS drops, UI fine, taps respond late | JS | Re-renders, heavy work in render, big JSON parse |
| UI FPS drops while JS is fine | UI / render | Overdraw, huge images, shadows, too many views |
| Both drop during scroll | Both | List virtualisation off or item components too heavy |
| Animation stutters only while JS is busy | JS-driven animation | Move to Reanimated worklets or native driver |

## Workflow

```
- [ ] 1. Read AGENTS.md; note RN version, Expo SDK, architecture (New Arch is default since RN 0.76)
- [ ] 2. Reproduce on a release build and record a baseline number
- [ ] 3. Profile (tool table below) and name the single biggest cost
- [ ] 4. Fix that one cost
- [ ] 5. Re-measure under the same conditions; keep the fix only if the number moved
- [ ] 6. Repeat until the target is met; report before/after
```

| Question | Tool |
|---|---|
| Which components re-render and why | React DevTools Profiler inside React Native DevTools (press `j` in Metro), "record why each component rendered" |
| Where JS time goes | React Native DevTools Performance panel / Hermes sampling profiler |
| Native rendering, memory, main thread | Android Studio Profiler, Xcode Instruments (Time Profiler, Animation Hitches) |
| Repeatable Android score for CI | Flashlight (`flashlight measure`) on a device |
| Startup timing in production | Custom marks with `performance.mark` or a startup-trace library, plus Play Console Android vitals |

## Lists

Replace `FlatList` for long or heterogeneous lists with FlashList (v2 requires the New
Architecture and no longer needs `estimatedItemSize`):

```tsx
import { FlashList } from '@shopify/flash-list';

<FlashList
  data={messages}
  keyExtractor={(m) => m.id}
  getItemType={(m) => m.kind}              // recycle text rows with text rows
  renderItem={({ item }) => <MessageRow message={item} />}
/>
```

- `renderItem` components must be cheap and memoised; FlashList recycles views, so
  local `useState` in a row leaks between items unless keyed by item id.
- Stable `keyExtractor` from data IDs, never the index.
- Keep images in rows sized explicitly and served at display size.
- Staying on FlatList? Set `getItemLayout` for fixed heights, tune `windowSize` and
  `maxToRenderPerBatch`, and avoid `removeClippedSubviews` on iOS when items have
  complex layouts (it can blank cells).

## Re-renders

1. Profile first. Look for components rendering on every keystroke or every scroll event.
2. Enable React Compiler (default in new Expo templates since SDK 54; otherwise add
   `babel-plugin-react-compiler`). It auto-memoises components and hooks that follow the
   Rules of React. Run `npx react-compiler-healthcheck` or the ESLint plugin to find
   components it skips.
3. Without the compiler, fix in this order:
   - Move state down to the component that uses it.
   - Split contexts: a context value that changes on every keystroke re-renders every
     consumer. Use a store with selectors (Zustand, Jotai, Redux `useSelector`).
   - `React.memo` heavy children and pass them stable props (`useCallback`, `useMemo`)
     only where the profiler shows the waste.
4. Never `JSON.stringify` or sort large arrays in render; derive once in the store or
   with `useMemo` keyed on the source data.

## Animations and gestures

- Run gesture-driven and layout animations on the UI thread with Reanimated
  (`useSharedValue`, `useAnimatedStyle`) and `react-native-gesture-handler`.
- Do not call `setState` from `onScroll` or gesture updates. Use shared values, and only
  hop to JS (`runOnJS` / `scheduleOnRN` in Reanimated 4) for discrete events.
- Classic `Animated`: always `useNativeDriver: true` for transform and opacity.
- Avoid animating `width`, `height` or `top` on large trees; animate `transform`.

## Images

- Use `expo-image` (or FastImage on bare RN) with disk caching and `recyclingKey` inside
  recycled lists.
- Request thumbnails from the server at roughly display size times pixel ratio. A
  4000 px photo decoded into a 64 pt avatar burns memory and UI-thread time.
- Prefer `contentFit` over wrapping images in extra views for cropping.

## Startup

Targets: cold start under 2 s on a mid-range Android device is good; Android vitals flags
cold starts of 5 s or more, warm 2 s or more, hot 1.5 s or more as excessive.

- Confirm Hermes is on (default). With Hermes the bundle ships as precompiled bytecode.
- Defer work out of module scope: no SDK `init()` calls, large JSON imports or storage
  reads at top level of the entry file unless the first screen needs them.
- Lazy-load heavy screens and libraries (`React.lazy`, dynamic `import()`; Metro inline
  requires are on by default in recent templates).
- Render the first screen from cached data, then refresh. Keep the splash screen only
  until that first meaningful frame.
- Audit bundle size: `npx expo export` then inspect with Expo Atlas
  (`EXPO_ATLAS=true npx expo start`) or `react-native-bundle-visualizer`. Watch for
  moment-style locale bundles, full lodash, and icon fonts imported whole.
- Android: add a Baseline Profile for the native side when startup is dominated by
  native init.

## Gotchas

- `console.log` in hot paths is expensive in release builds too unless stripped; use
  `babel-plugin-transform-remove-console` for production or a logger that no-ops.
- `useEffect` chains that set state after mount cause double renders on every screen
  open; derive values instead.
- Large `Text` inside `ScrollView` (thousands of lines) is not virtualised; use a list.
- Shadows on Android without a background colour, and `overflow: hidden` with border
  radius on many items, cost UI-thread time; flatten where possible.
- Memory growth over navigation usually means listeners or intervals not cleaned up in
  effect cleanups, or screens kept mounted in a stack. Check with the platform profilers.

## Verification

- Same device, same data set, same release build type for before and after.
- For lists: scroll the same distance three times and compare dropped frames or
  Flashlight score; report the median.
- For startup: cold start (force stop, then launch) at least five times; report median.
  `adb shell am start -W -n com.acme.app/.MainActivity` prints `TotalTime` on Android.
- If a fix does not move the number beyond noise, revert it; complexity without gain is a
  regression.

## Report template

```markdown
**Device / build:** Galaxy A15, Android 14, release AAB, Hermes on
| Scenario | Before | After | Change |
|---|---|---|---|
| Inbox scroll, 500 rows (Flashlight score) | 41 | 78 | FlatList -> FlashList, memo rows |
| Cold start TotalTime (median of 5) | 3.9 s | 2.1 s | deferred analytics init, lazy settings screen |
**Not fixed:** chat screen keyboard lag (JS thread busy in markdown parser), next step: move parsing off render
```
