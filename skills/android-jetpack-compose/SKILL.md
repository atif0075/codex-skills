---
name: android-jetpack-compose
description: Builds Android UI with Jetpack Compose and Material 3 - stateless composables with state hoisting, remember, rememberSaveable and derivedStateOf, collectAsStateWithLifecycle, side effects with LaunchedEffect, DisposableEffect and rememberUpdatedState, stable keys in LazyColumn, theming with dynamic color and CompositionLocals, edge-to-edge insets, type-safe navigation, and Compose UI tests. Use when writing or refactoring a Compose screen, fixing recomposition storms or state lost on rotation, choosing the right effect API, theming an app, or converting XML layouts to Compose.
license: MIT
---

# Jetpack Compose

Done well means: screens are split into a stateful route and a stateless content
composable, state survives rotation and process death where users expect it, effects are
keyed correctly, lists have stable keys, colours and type come from `MaterialTheme`, and
every screen has a preview and a UI test.

## Inspect first

```bash
cat AGENTS.md 2>/dev/null
cat gradle/libs.versions.toml 2>/dev/null | grep -iE 'compose|kotlin|material3|navigation|lifecycle'
grep -rn 'org.jetbrains.kotlin.plugin.compose\|composeOptions' --include='*.kts' .
grep -rn 'targetSdk' --include='*.kts' .
```

- Kotlin 2.x uses the Compose Compiler Gradle plugin (`org.jetbrains.kotlin.plugin.compose`)
  instead of `composeOptions.kotlinCompilerExtensionVersion`. Strong skipping is on by default.
- Use the Compose BOM (`platform(libs.androidx.compose.bom)`) so UI, foundation and
  Material 3 versions stay aligned.
- Gradle builds need dependencies; in an offline sandbox use `--offline` only if the cache
  is warm, otherwise ask for network approval.

## Screen structure

```kotlin
@Composable
fun OrdersRoute(
    onOpenOrder: (String) -> Unit,
    viewModel: OrdersViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    OrdersScreen(state = state, onRefresh = viewModel::refresh, onOpenOrder = onOpenOrder)
}

@Composable
fun OrdersScreen(
    state: OrdersUiState,
    onRefresh: () -> Unit,
    onOpenOrder: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    when (state) {
        OrdersUiState.Loading -> LoadingIndicator(modifier)
        is OrdersUiState.Error -> ErrorMessage(state.message, onRetry = onRefresh, modifier = modifier)
        is OrdersUiState.Success -> LazyColumn(modifier.fillMaxSize()) {
            items(state.orders, key = { it.id }, contentType = { "order" }) { order ->
                OrderRow(order, onClick = { onOpenOrder(order.id) })
            }
        }
    }
}
```

- Only the route touches the ViewModel; the screen takes state and lambdas, so previews
  and tests need no DI.
- Every public composable that emits UI accepts `modifier: Modifier = Modifier` and
  applies it to its root, once.
- `collectAsStateWithLifecycle()` (lifecycle-runtime-compose) stops collecting when the
  app is in the background; plain `collectAsState()` keeps flows running.

## State APIs

| Need | API |
|---|---|
| UI-only value that may reset on rotation | `remember { mutableStateOf(x) }` |
| Survive rotation and process death (text input, selected tab) | `rememberSaveable { mutableStateOf(x) }` |
| Value computed from other state that changes less often | `remember { derivedStateOf { listState.firstVisibleItemIndex > 0 } }` |
| Screen/business state | ViewModel `StateFlow`, collected with lifecycle |
| Reading scroll/animation state frequently | Read in a lambda modifier (`Modifier.offset { }`, `graphicsLayer { }`) so only layout/draw reruns |

Use `mutableIntStateOf`, `mutableFloatStateOf` for primitives to avoid boxing.

## Side effects

| Situation | API |
|---|---|
| Run a suspend function when a key changes (load, scroll to item) | `LaunchedEffect(key) { ... }` |
| Register and unregister a listener/observer | `DisposableEffect(key) { ...; onDispose { ... } }` |
| Launch a coroutine from a click handler | `val scope = rememberCoroutineScope()` then `scope.launch { }` |
| Use the latest lambda inside a long-running effect without restarting it | `val current by rememberUpdatedState(onTimeout)` |
| Turn Compose state into a Flow | `snapshotFlow { listState.firstVisibleItemIndex }` inside `LaunchedEffect` |
| Push Compose state to non-Compose code after every successful recomposition | `SideEffect { }` |

- Key effects on exactly what should restart them. `LaunchedEffect(Unit)` runs once per
  entry into composition; it reruns after rotation unless the work is in the ViewModel.
- One-off events (navigate, show snackbar): expose them as state the UI consumes and
  acknowledges, or as a `Channel`-backed flow collected in a `LaunchedEffect`; do not
  trigger navigation from inside composition.

## Performance

- Strong skipping makes most composables skippable, but unstable lambdas and
  `List`/`Map` parameters from non-Compose modules can still force recomposition. Prefer
  immutable collections (`kotlinx.collections.immutable`) or mark wrappers `@Immutable`
  only when true.
- Inspect with Layout Inspector recomposition counts; generate compiler reports when
  needed:

```kotlin
composeCompiler {
    reportsDestination = layout.buildDirectory.dir("compose_compiler")
    metricsDestination = layout.buildDirectory.dir("compose_compiler")
}
```

- Lazy lists: always pass `key` from stable IDs and `contentType` for mixed rows; never
  nest a vertically scrolling lazy list inside a `verticalScroll` column.
- Measure in release builds with R8 and a Baseline Profile; debug Compose is much slower.

## Theming

```kotlin
@Composable
fun AcmeTheme(darkTheme: Boolean = isSystemInDarkTheme(), dynamicColor: Boolean = true, content: @Composable () -> Unit) {
    val context = LocalContext.current
    val colors = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S ->
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        darkTheme -> DarkColors
        else -> LightColors
    }
    CompositionLocalProvider(LocalSpacing provides Spacing()) {
        MaterialTheme(colorScheme = colors, typography = AcmeTypography, content = content)
    }
}

@Immutable data class Spacing(val small: Dp = 8.dp, val medium: Dp = 16.dp, val large: Dp = 24.dp)
val LocalSpacing = staticCompositionLocalOf { Spacing() }
```

- Widgets read `MaterialTheme.colorScheme.primary`, `MaterialTheme.typography.titleMedium`;
  no hard-coded colours or `sp` sizes in screens.
- Use `staticCompositionLocalOf` for values that rarely change (tokens),
  `compositionLocalOf` for values that change at runtime.
- Text sizes in `sp`, layout in `dp`; test with font scale 200%.

## Edge to edge and insets

Apps targeting API 35+ are edge-to-edge by default. Call `enableEdgeToEdge()` in
`onCreate` for consistent behaviour on older versions, pass `Scaffold`'s `innerPadding`
to content, and use `Modifier.windowInsetsPadding(WindowInsets.safeDrawing)` or
`imePadding()` for screens without a Scaffold. Check that the last list item is not
hidden behind the navigation bar.

## Navigation

Navigation Compose 2.8+ supports type-safe routes with `@Serializable` classes:

```kotlin
@Serializable data object OrdersList
@Serializable data class OrderDetail(val id: String)

NavHost(navController, startDestination = OrdersList) {
    composable<OrdersList> { OrdersRoute(onOpenOrder = { navController.navigate(OrderDetail(it)) }) }
    composable<OrderDetail> { entry -> OrderDetailRoute(entry.toRoute<OrderDetail>().id) }
}
```

Navigation 3 is a newer, state-based alternative; follow whatever the project already uses.

## Gotchas

- Creating objects in composition without `remember` (formatters, `Paint`, lists)
  reallocates on every recomposition.
- Reading a frequently changing state (scroll offset) high in the tree recomposes the
  whole screen; read it as low as possible or in a lambda modifier.
- `remember` inside `items { }` is lost when the item scrolls away; hoist per-item state
  into the model keyed by ID.
- `rememberSaveable` only stores Bundle-compatible types; use `@Parcelize` or a custom
  `Saver` for others.
- Modifier order matters: `padding().clickable()` makes the padding unclickable;
  `clickable().padding()` includes it.

## Verification

```kotlin
@get:Rule val composeRule = createComposeRule()

@Test fun showsErrorAndRetries() {
    var retried = false
    composeRule.setContent {
        AcmeTheme { OrdersScreen(OrdersUiState.Error("Offline"), onRefresh = { retried = true }, onOpenOrder = {}) }
    }
    composeRule.onNodeWithText("Offline").assertIsDisplayed()
    composeRule.onNodeWithText("Retry").performClick()
    assertTrue(retried)
}
```

```bash
./gradlew :app:testDebugUnitTest            # Robolectric-based Compose tests if configured
./gradlew :app:connectedDebugAndroidTest    # needs an emulator or device
./gradlew :app:lintDebug
```

Done when tests and lint pass, each screen has `@Preview`s for light, dark and large font,
and rotation plus "Don't keep activities" keep the state the user expects.
