---
name: cmake-builds
description: Writes and repairs modern target-based CMake - target_link_libraries with PUBLIC/PRIVATE/INTERFACE, CMakePresets.json, find_package and FetchContent, vcpkg or Conan toolchains, install and export rules for libraries, and CMake 4 minimum-version breakage - and audits legacy CMakeLists for global flags. Use when a CMake build fails to configure, a dependency will not link, CMakeLists.txt uses include_directories or CMAKE_CXX_FLAGS, or a library needs to be consumable with find_package.
license: MIT
---

# CMake builds

A modern CMake project describes targets and their usage requirements; nothing is set
globally that one target needs. Every developer and CI job configures with the same
`CMakePresets.json`, dependencies come from one mechanism, out-of-source builds are the
only kind, and a library installs a package config so consumers just call
`find_package`.

## Before changing anything

1. Read `AGENTS.md`, the top-level `CMakeLists.txt`, `CMakePresets.json` /
   `CMakeUserPresets.json`, `vcpkg.json` or `conanfile.*`, and the CI build script.
2. `cmake --version` locally and in CI. The `cmake_minimum_required` line plus the
   installed version decide available commands.
3. Audit the existing files for legacy patterns:
   `python3 scripts/cmake_legacy_audit.py .` (stdlib only; lists file:line findings and
   exits 1 if any exist). Fix the ones in files you are touching; do not rewrite the
   whole build in a feature change.
4. Configure into a fresh build directory to reproduce the failure. Never debug against
   a stale `CMakeCache.txt`; delete only the build directory you created.

## Project skeleton

```cmake
cmake_minimum_required(VERSION 3.25...3.31)
project(acme VERSION 1.4.0 LANGUAGES CXX)

option(ACME_BUILD_TESTS "Build tests" ${PROJECT_IS_TOP_LEVEL})

add_library(acme_core
  src/parser.cpp
  src/store.cpp)
add_library(acme::core ALIAS acme_core)

target_compile_features(acme_core PUBLIC cxx_std_20)
target_include_directories(acme_core
  PUBLIC  $<BUILD_INTERFACE:${PROJECT_SOURCE_DIR}/include>
          $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
  PRIVATE src)

find_package(fmt CONFIG REQUIRED)
target_link_libraries(acme_core PUBLIC fmt::fmt PRIVATE Threads::Threads)

add_executable(acme_cli app/main.cpp)
target_link_libraries(acme_cli PRIVATE acme::core)

if(ACME_BUILD_TESTS)
  enable_testing()
  add_subdirectory(tests)
endif()
```

- `VERSION min...max` sets policies up to `max` while accepting older CMake down to `min`.
- Use `PROJECT_IS_TOP_LEVEL` (3.21+) so the project does not build tests or install
  rules when consumed via `add_subdirectory`/FetchContent.
- Always link through namespaced `ALIAS` / imported targets (`fmt::fmt`): a typo is a
  configure error instead of a silent `-lfmtt` at link time.
- List sources explicitly. `file(GLOB)` does not notice added files without a
  re-configure; if the repo already uses it, add `CONFIGURE_DEPENDS` at minimum.

## PUBLIC, PRIVATE, INTERFACE

| Keyword | The requirement is used by | Example |
|---|---|---|
| `PRIVATE` | this target only | a `.cpp` includes `<sqlite3.h>` |
| `INTERFACE` | consumers only | header-only library include dir |
| `PUBLIC` | this target and consumers | a public header includes `<fmt/format.h>` |

The rule: if a dependency appears in your public headers, it is `PUBLIC`; otherwise
`PRIVATE`. Over-using `PUBLIC` leaks include paths and slows builds; under-using it gives
consumers "header not found".

## Legacy to modern

| Legacy | Modern |
|---|---|
| `include_directories(x)` | `target_include_directories(tgt PRIVATE x)` |
| `link_directories` + `target_link_libraries(tgt foo)` | `find_package(Foo)` + `target_link_libraries(tgt PRIVATE Foo::Foo)` |
| `add_definitions(-DFOO)` | `target_compile_definitions(tgt PRIVATE FOO)` |
| `set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -Wall")` | `target_compile_options(tgt PRIVATE -Wall)` or a warnings INTERFACE target |
| `set(CMAKE_CXX_STANDARD 20)` at top (acceptable) | `target_compile_features(tgt PUBLIC cxx_std_20)` for libraries |
| `${FOO_INCLUDE_DIRS}` / `${FOO_LIBRARIES}` variables | imported targets `Foo::Foo` |
| `ExternalProject_Add` for a source dep | `FetchContent_MakeAvailable` or a package manager |

Shared warning flags without globals:

```cmake
add_library(acme_warnings INTERFACE)
target_compile_options(acme_warnings INTERFACE
  $<$<CXX_COMPILER_ID:GNU,Clang,AppleClang>:-Wall -Wextra -Wpedantic -Wconversion>
  $<$<CXX_COMPILER_ID:MSVC>:/W4 /permissive->)
target_link_libraries(acme_core PRIVATE acme_warnings)
```

Use `CMAKE_COMPILE_WARNING_AS_ERROR` (3.24+) from a CI preset rather than hard-coding
`-Werror`, so consumers with newer compilers are not broken.

## Presets

```json
{
  "version": 6,
  "configurePresets": [
    {
      "name": "dev",
      "generator": "Ninja",
      "binaryDir": "${sourceDir}/build/${presetName}",
      "cacheVariables": {
        "CMAKE_BUILD_TYPE": "Debug",
        "CMAKE_EXPORT_COMPILE_COMMANDS": "ON"
      }
    },
    {
      "name": "ci",
      "inherits": "dev",
      "cacheVariables": {
        "CMAKE_BUILD_TYPE": "RelWithDebInfo",
        "CMAKE_COMPILE_WARNING_AS_ERROR": "ON"
      }
    },
    {
      "name": "asan",
      "inherits": "dev",
      "cacheVariables": {
        "CMAKE_CXX_FLAGS": "-fsanitize=address,undefined -fno-omit-frame-pointer"
      }
    }
  ],
  "buildPresets": [ { "name": "dev", "configurePreset": "dev" }, { "name": "ci", "configurePreset": "ci" } ],
  "testPresets": [
    { "name": "dev", "configurePreset": "dev", "output": { "outputOnFailure": true } },
    { "name": "ci", "configurePreset": "ci", "output": { "outputOnFailure": true } }
  ],
  "workflowPresets": [
    { "name": "ci", "steps": [
      { "type": "configure", "name": "ci" }, { "type": "build", "name": "ci" }, { "type": "test", "name": "ci" } ] }
  ]
}
```

```bash
cmake --preset dev && cmake --build --preset dev && ctest --preset dev
cmake --workflow --preset ci          # configure, build, test in one command (3.25+)
```

`CMakePresets.json` is committed; personal tweaks go in the git-ignored
`CMakeUserPresets.json`. Setting `CMAKE_CXX_FLAGS` from a preset (as in `asan`) is fine:
it is a per-build choice, not something baked into targets.

## Dependencies: pick one mechanism

| Situation | Choose |
|---|---|
| Already a vcpkg or Conan project | keep it; add the dep to `vcpkg.json` / conanfile |
| Few small deps, no package manager | `FetchContent` with `FIND_PACKAGE_ARGS` so a system package wins when present |
| System libraries (OpenSSL, zlib, Threads) | `find_package` with the imported target |
| Large deps (Boost, Qt, LLVM) | package manager or system install, not FetchContent |

```cmake
include(FetchContent)
FetchContent_Declare(Catch2
  GIT_REPOSITORY https://github.com/catchorg/Catch2.git
  GIT_TAG v3.7.1                 # pin a tag or a commit hash, never a branch
  FIND_PACKAGE_ARGS 3)           # 3.24+: try find_package(Catch2 3) first
FetchContent_MakeAvailable(Catch2)
```

vcpkg manifest mode: set `"toolchainFile": "$env{VCPKG_ROOT}/scripts/buildsystems/vcpkg.cmake"`
in the configure preset. Conan 2: `conan install . --build=missing -s build_type=Debug`
generates `conan_toolchain.cmake` and presets you include. Fetching dependencies needs
network access; ask before the first configure in a sandbox without it.

## Installing and exporting a library

```cmake
include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

install(TARGETS acme_core EXPORT acmeTargets)
install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
install(EXPORT acmeTargets NAMESPACE acme:: DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/acme)

configure_package_config_file(cmake/acmeConfig.cmake.in
  ${CMAKE_CURRENT_BINARY_DIR}/acmeConfig.cmake
  INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/acme)
write_basic_package_version_file(${CMAKE_CURRENT_BINARY_DIR}/acmeConfigVersion.cmake
  COMPATIBILITY SameMajorVersion)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/acmeConfig.cmake
              ${CMAKE_CURRENT_BINARY_DIR}/acmeConfigVersion.cmake
        DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/acme)
```

`acmeConfig.cmake.in` must call `find_dependency(fmt)` for every PUBLIC dependency,
then `include("${CMAKE_CURRENT_LIST_DIR}/acmeTargets.cmake")`. Set
`EXPORT_NAME core` on the target so consumers see `acme::core`.

## Common failures

| Symptom | Cause and fix |
|---|---|
| `Compatibility with CMake < 3.5 has been removed` (CMake 4.x) | a dependency's old `cmake_minimum_required`; upgrade the dep, or configure with `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` as a temporary workaround |
| `Could not find a package configuration file provided by "Foo"` | set `CMAKE_PREFIX_PATH` to the install prefix or use the package manager toolchain; do not hard-code paths in CMakeLists |
| Header found when building, missing for consumers | dependency is `PRIVATE` but used in a public header; make it `PUBLIC` |
| Undefined references only in static builds | transitive deps not propagated; link them with the right keyword, check link order is not hand-managed |
| Changes to options ignored | stale cache; reconfigure in a fresh preset binary dir |
| Works with Make, fails with Ninja | missing dependency edge, often a generated header without `add_custom_command OUTPUT` listed in sources |

## Verification

- [ ] Fresh configure from a clean preset binary dir succeeds with no warnings
      (`cmake --preset ci --log-level=WARNING`).
- [ ] Build and `ctest --preset ci` pass.
- [ ] `python3 scripts/cmake_legacy_audit.py <changed dirs>` reports nothing new.
- [ ] For libraries: `cmake --install build/ci --prefix /tmp/acme-install`, then a
      throwaway consumer project with `find_package(acme CONFIG REQUIRED)` and
      `-DCMAKE_PREFIX_PATH=/tmp/acme-install` configures and links.
- [ ] `compile_commands.json` is generated for tooling (clangd, clang-tidy).
