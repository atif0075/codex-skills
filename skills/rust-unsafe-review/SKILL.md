---
name: rust-unsafe-review
description: Reviews unsafe Rust and FFI code for soundness - checks every unsafe block against the documented preconditions of the operation it performs (raw pointer reads, from_raw_parts, transmute, MaybeUninit, unsafe impl Send and Sync, extern C calls), requires SAFETY comments that prove them, and validates with Miri, sanitizers and clippy's unsafe lints, including Rust 2024 unsafe extern and unsafe attribute rules. Use when a PR adds or changes unsafe, when wrapping a C library, when Miri reports undefined behaviour, or when auditing a crate before depending on it.
license: MIT
---

# Reviewing unsafe Rust

A safe API is sound when no sequence of safe calls, however strange, can cause undefined
behaviour. Done well means: every `unsafe` block has a `// SAFETY:` comment that proves
each precondition from facts visible in the code, every `unsafe fn` has a `# Safety`
section stating what callers must guarantee, Miri passes on the tests that reach the
unsafe code, and anything unproven is reported as a finding, not assumed.

## Scope the review

```bash
rg -n 'unsafe' --type rust                               # blocks, fns, impls, traits, extern
rg -n 'unsafe impl (Send|Sync)' --type rust
rg -n 'transmute|from_raw_parts|set_len|assume_init|get_unchecked|from_utf8_unchecked' --type rust
rg -n 'extern "C"|#\[(unsafe\()?no_mangle' --type rust
cargo geiger 2>/dev/null                                 # dependency-wide unsafe counts, if installed
```

Read `AGENTS.md` and any `SAFETY.md` or module docs describing invariants. Note the
edition: Rust 2024 requires `unsafe extern "C" { ... }`, `#[unsafe(no_mangle)]` and
`#[unsafe(export_name = ..)]`, warns on unsafe operations inside `unsafe fn` without an
inner `unsafe {}` block (`unsafe_op_in_unsafe_fn`), and denies references to `static mut`.

## Review procedure

```
- [ ] 1. List each unsafe block/fn/impl with file:line and the exact unsafe operation(s) inside
- [ ] 2. For each operation, write down its preconditions (std docs "Safety" section)
- [ ] 3. Find where the code establishes each precondition; check the SAFETY comment says so
- [ ] 4. Widen the lens: which safe functions can change the state those proofs rely on?
- [ ] 5. Check panics, early returns and drops between establishing and using an invariant
- [ ] 6. Check Send/Sync, lifetimes and variance of any wrapper type
- [ ] 7. Run Miri (and sanitizers for FFI); add tests that hit edge cases
- [ ] 8. Report findings with severity and a concrete UB scenario
```

The soundness boundary is the module, not the block. A safe `pub fn set_len_unchecked`
elsewhere in the module, or a public field, can break an invariant that an unsafe block
relies on. Fields that unsafe code depends on must be private.

## Preconditions of the usual suspects

| Operation | Must hold |
|---|---|
| `*ptr` read/write, `ptr::read`, `ptr::write` | Non-null, aligned, points to a live allocation of `T`, initialised (for reads), no conflicting `&mut` alias |
| `slice::from_raw_parts(p, len)` | `p` non-null and aligned even when `len == 0` (use `NonNull::dangling()`), `len * size_of::<T>() <= isize::MAX`, all elements initialised, memory not mutated for lifetime `'a` |
| `Vec::set_len(n)` | `n <= capacity`, elements `old_len..n` initialised |
| `Vec::from_raw_parts` / `Box::from_raw` / `String::from_raw_parts` | Pointer came from the same allocator with the same layout and capacity; ownership is unique (no double free) |
| `MaybeUninit::assume_init` | Every byte the type needs is initialised; padding is fine; `bool`, enums, references have validity rules |
| `mem::transmute::<A, B>` | Same size (compile-checked), every bit pattern of A is a valid B, alignment and lifetimes correct; prefer `from_ne_bytes`, `cast`, `bytemuck` |
| `str::from_utf8_unchecked` | Bytes are valid UTF-8 |
| `get_unchecked(i)` | `i < len` proven at this point, not merely checked earlier on a different value |
| `unsafe impl Send` | Moving the value to another thread cannot create unsynchronised access to non-thread-safe state (e.g. a raw pointer to an `Rc`) |
| `unsafe impl Sync` | `&T` shared across threads is safe: all interior mutation is atomic or locked |
| `Pin::new_unchecked` / `get_unchecked_mut` | The pointee is never moved again until dropped, including in `Drop` |
| Calling an `extern "C"` fn | Signature matches the C header exactly, pointers valid for the duration C uses them, C does not retain them unless documented, thread-safety of the library respected |

Detailed patterns, wrong-versus-right examples and FFI ownership rules are in
[references/unsafe-patterns.md](references/unsafe-patterns.md); read it when a block uses
raw allocation, uninitialised memory, self-referential pinning or a C library.

## What a good SAFETY comment looks like

```rust
/// Returns the element at `i` without bounds checking.
///
/// # Safety
/// `i` must be less than `self.len()`.
pub unsafe fn get_unchecked(&self, i: usize) -> &T {
    // SAFETY: caller guarantees i < self.len; self.len <= self.buf.len() is upheld by
    // every method that changes len (push, truncate), and buf is fully initialised up to len.
    unsafe { self.buf.get_unchecked(i).assume_init_ref() }
}
```

Reject comments that restate the operation ("SAFETY: we read the pointer") or appeal to
hope ("should be fine", "pointer is always valid"). Each claim must point to code that
makes it true.

Enforce in the crate:

```toml
[lints.rust]
unsafe_op_in_unsafe_fn = "deny"
[lints.clippy]
undocumented_unsafe_blocks = "deny"
multiple_unsafe_ops_per_block = "warn"
missing_safety_doc = "deny"
```

## Common unsound patterns to look for

- Creating `&mut T` from a raw pointer while another `&T` or `&mut T` to the same data is
  live (aliasing violation even if never "used"). Use raw pointers throughout, or
  `&raw mut field` (Rust 1.82+) instead of `&mut field as *mut _`.
- Reading uninitialised memory through `Vec::with_capacity` + `set_len` before writing.
- `transmute` between `Vec<A>` and `Vec<B>` or between `&[u8]` and `&[u32]` (layout and
  alignment not guaranteed). Use `bytemuck::cast_slice` or `align_to` and handle the prefix.
- Lifetime extension: returning `&'static T` or a reference tied to the wrong input from a
  raw pointer.
- Panic safety: a closure or `T::clone` panics midway while a buffer has `len` updated but
  elements uninitialised, so `Drop` frees garbage. Update `len` after writing, or use a guard.
- Integer-to-pointer casts that lose provenance; prefer `ptr.with_addr()`, `map_addr()`
  (strict provenance APIs, stable since 1.84).
- `unsafe impl Send/Sync for Wrapper<T>` without bounds on `T` (`T: Send`), making any
  `T` shareable.
- Exposing a raw pointer field `pub` on a type whose methods dereference it.

## FFI checklist

- Bindings generated by `bindgen` (or checked against the header), not handwritten guesses.
  Types: `c_int`/`c_char` from `core::ffi`, `#[repr(C)]` on every struct crossing the
  boundary, no Rust enums received from C (use integer constants and validate).
- Strings: Rust to C via `CString::new(s)?` (fails on interior NUL) and keep the CString
  alive while C uses `as_ptr()`. C to Rust via `CStr::from_ptr(p)` after a null check.
  C string literals: `c"name"` (Rust 1.77+).
- Ownership: memory allocated by C is freed by the library's free function; memory allocated
  by Rust is freed by Rust (`Box::into_raw` out, `Box::from_raw` back). Never `free` a Rust
  allocation in C.
- Callbacks from C into Rust: `extern "C" fn` panicking aborts the process (Rust 1.81+); if
  unwinding across the boundary is intended, the ABI must be `"C-unwind"` on both sides.
  Usually catch with `std::panic::catch_unwind` and return an error code.
- Thread safety: does the C library allow calls from multiple threads? If not, the wrapper
  must not be `Send`/`Sync` (a `PhantomData<*const ()>` field removes both).
- Build: `build.rs` links with `cargo:rustc-link-lib=...`; check linking on every target the
  crate claims to support.

## Validation tools

```bash
rustup +nightly component add miri                         # needs network
cargo +nightly miri test                                   # interprets tests, detects UB
MIRIFLAGS="-Zmiri-strict-provenance" cargo +nightly miri test
RUSTFLAGS="-Zsanitizer=address" cargo +nightly test --target aarch64-apple-darwin   # FFI paths Miri cannot run
cargo clippy --all-targets -- -D clippy::undocumented_unsafe_blocks
```

Miri cannot execute foreign C functions; run the FFI tests under AddressSanitizer (use your
host target triple) and add Rust-only tests of the wrapper logic for Miri. A Miri pass
covers only the paths the tests execute: add tests for empty inputs, zero-sized types,
maximum lengths, and panics in user callbacks.

## Severity

| Severity | Meaning |
|---|---|
| Unsound (blocker) | A safe caller can trigger UB; give the call sequence |
| Unproven (major) | The proof is missing or relies on something not enforced locally |
| Hardening (minor) | Sound today, fragile: missing SAFETY comment, block too large, public field |
| Replaceable (suggestion) | A safe std API or `bytemuck`/`zerocopy` does the same thing |

## Report template

```markdown
## Unsafe review: crates/ringbuf (5 unsafe blocks, 1 unsafe impl)

| # | Location | Operation | Verdict |
|---|---|---|---|
| 1 | src/lib.rs:88 | slice::from_raw_parts | Unsound: len can exceed initialised region after `clear()` then `extend_from_slice` panics |
| 2 | src/lib.rs:140 | unsafe impl Sync for Ring<T> | Unsound: missing `T: Send` bound |
| 3 | src/lib.rs:201 | ptr::copy_nonoverlapping | OK: proof in SAFETY comment holds |

**Repro for #1:** test `panic_during_extend_then_read` fails under `cargo +nightly miri test`
**Fixes proposed:** set len after copy; add `T: Send` bound; private `len` field
**Tools run:** Miri (strict provenance) 41 tests; ASan for ffi/ tests; clippy unsafe lints
```
