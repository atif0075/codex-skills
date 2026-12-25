# Groovy build.gradle to Kotlin DSL (build.gradle.kts)

Convert one module at a time: rename the file, fix compile errors in the build script,
run `./gradlew help` and then the module's build. Keep the diff free of unrelated changes.

## Syntax mapping

| Groovy | Kotlin DSL |
|---|---|
| `apply plugin: 'java-library'` | `plugins { `java-library` }` |
| `id 'org.springframework.boot' version '3.5.6'` | `id("org.springframework.boot") version "3.5.6"` (or `alias(libs.plugins.spring.boot)`) |
| `implementation 'g:a:1.0'` | `implementation("g:a:1.0")` |
| `sourceCompatibility = 21` | `java { toolchain { languageVersion = JavaLanguageVersion.of(21) } }` |
| `ext.foo = 'bar'` | `extra["foo"] = "bar"`; read with `val foo: String by extra` (prefer gradle.properties or the catalog) |
| `test { useJUnitPlatform() }` | `tasks.test { useJUnitPlatform() }` |
| `tasks.withType(JavaCompile) { options.encoding = 'UTF-8' }` | `tasks.withType<JavaCompile>().configureEach { options.encoding = "UTF-8" }` |
| `task hello { doLast { println 'hi' } }` | `tasks.register("hello") { doLast { println("hi") } }` |
| `configurations { integrationTestImplementation.extendsFrom testImplementation }` | `val integrationTestImplementation by configurations.creating { extendsFrom(configurations.testImplementation.get()) }` |
| `jar { manifest { attributes 'Main-Class': 'app.Main' } }` | `tasks.jar { manifest { attributes("Main-Class" to "app.Main") } }` |
| `exclude group: 'commons-logging'` | `exclude(group = "commons-logging")` |
| String interpolation `"$version"` with single quotes elsewhere | Always double quotes in Kotlin |
| `def x = 1` | `val x = 1` |

Since Gradle 8.2 the Kotlin DSL supports `=` assignment for lazy `Property` types
(`options.release = 21`); older scripts use `.set(21)`. Both are valid on current Gradle.

## Lazy configuration

- Use `tasks.register` and `tasks.named`, not `tasks.create` or `tasks.getByName`; eager
  APIs configure tasks that never run and break configuration avoidance.
- `configureEach` instead of `all` / `each` on task collections.
- Wire task outputs as providers (`from(tasks.named("generate"))`), not file paths, so
  Gradle infers dependencies.

## Settings file

```kotlin
// settings.gradle.kts
pluginManagement {
    includeBuild("build-logic")
    repositories { gradlePluginPortal(); mavenCentral() }
}
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"   // check latest
}
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories { mavenCentral() }
}
rootProject.name = "shop"
include(":app", ":core", ":persistence")
```

`FAIL_ON_PROJECT_REPOS` stops modules adding their own repositories; put every repository
here.

## Convention plugin in build-logic

```
build-logic/
├── settings.gradle.kts         # dependencyResolutionManagement { versionCatalogs { create("libs") { from(files("../gradle/libs.versions.toml")) } } }
├── build.gradle.kts            # plugins { `kotlin-dsl` }
└── src/main/kotlin/shop.java-conventions.gradle.kts
```

```kotlin
// build-logic/src/main/kotlin/shop.java-conventions.gradle.kts
plugins { java }

java { toolchain { languageVersion = JavaLanguageVersion.of(21) } }

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(listOf("-Xlint:all", "-Werror"))
}
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    maxParallelForks = (Runtime.getRuntime().availableProcessors() / 2).coerceAtLeast(1)
}
```

Modules then apply `plugins { id("shop.java-conventions") }`. Accessing the version catalog
inside precompiled script plugins needs `the<VersionCatalogsExtension>().named("libs")`
(type-safe `libs` accessors are not generated there).

## Common errors after conversion

| Error | Fix |
|---|---|
| `Unresolved reference: implementation` | The plugin providing the configuration is not applied in `plugins {}` |
| `Type mismatch: inferred type is Int but Property<Int>` | Use `.set(..)` or upgrade Gradle to 8.2+ for assignment |
| `Unresolved reference: libs` in build-logic | Declare the catalog in build-logic's settings file |
| `Cannot add task 'x' as a task with that name already exists` | Use `tasks.named("x")` to configure an existing task |
| Extremely slow first sync | Kotlin DSL compiles scripts once; later runs are cached. Keep logic in build-logic, not in each script |
