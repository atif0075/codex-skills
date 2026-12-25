# Reading sanitizer and Valgrind reports

Read this when a report is unfamiliar. Always start at the first error: later errors are
often consequences of the first corruption.

## AddressSanitizer anatomy

```text
==4242==ERROR: AddressSanitizer: heap-buffer-overflow on address 0x602000000015 ...
WRITE of size 1 at 0x602000000015 thread T0
    #0 0x4f1a2c in copy_name src/user.c:41:17
    #1 0x4f1b10 in user_new src/user.c:63:5
0x602000000015 is located 0 bytes after 5-byte region [0x602000000010,0x602000000015)
allocated by thread T0 here:
    #0 0x49c0dd in malloc
    #1 0x4f1ae4 in user_new src/user.c:60:22
```

Read it in this order:

1. **Error type** (first line) tells the bug class (table below).
2. **READ or WRITE of size N**: a write is more dangerous; N hints at the type
   (1 = char, 4 = int, 8 = pointer).
3. **Faulting stack (#0, #1 ...)**: where the bad access happened. Frame #0 in libc
   (`memcpy`, `strlen`) means look at frame #1, the caller that passed bad arguments.
4. **Location relative to region**: "0 bytes after 5-byte region" is the classic
   off-by-one (missing room for the NUL). "N bytes before" suggests negative indexing.
5. **Allocation stack**: where the block came from. For use-after-free there is also a
   **freed by** stack: the bug is the disagreement between that free and the later use.

| Error type | Usual root cause |
|---|---|
| heap-buffer-overflow | wrong size computation, off-by-one, missing NUL byte, unchecked length from input |
| stack-buffer-overflow | fixed-size local array too small, `sizeof` on a pointer |
| global-buffer-overflow | indexing a static table with an unvalidated value |
| heap-use-after-free | pointer kept after `free`, container reallocated (`realloc`) while a pointer into it was held |
| double-free / attempting free on address which was not malloc()-ed | unclear ownership, freeing an interior pointer or a stack address |
| stack-use-after-return | returning a pointer to a local (needs `detect_stack_use_after_return=1`) |
| stack-use-after-scope | pointer to a block-scoped local used after the block |
| alloc-dealloc-mismatch | mixing allocators (C library vs custom pool) |
| SEGV on unknown address 0x000000000000 | NULL dereference; check the error path that should have returned early |
| memcpy-param-overlap | `memcpy` on overlapping regions; use `memmove` |

Symbolisation: if frames show only addresses, ensure `-g` was used and that
`llvm-symbolizer` is on `PATH` (or set `ASAN_SYMBOLIZER_PATH`).

## LeakSanitizer

```text
Direct leak of 64 byte(s) in 1 object(s) allocated from:
    #0 malloc
    #1 parse_header src/http.c:88
Indirect leak of 128 byte(s) ...
```

- **Direct** leaks have no pointer to them anywhere: fix these.
- **Indirect** leaks are reachable only from leaked blocks; they usually disappear when
  the direct leak is fixed.
- Leaks at exit in long-lived global state can be acceptable; suppress precisely with a
  suppressions file (`LSAN_OPTIONS=suppressions=lsan.supp`, lines like `leak:init_cache`)
  rather than turning detection off.

## UndefinedBehaviorSanitizer

```text
src/math.c:17:14: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'
src/buf.c:9:22: runtime error: load of misaligned address 0x... for type 'uint32_t', which requires 4 byte alignment
src/bits.c:5:12: runtime error: shift exponent 32 is too large for 32-bit type 'unsigned int'
```

UBSan reports file:line:column directly. Without `-fno-sanitize-recover=all` it prints
and continues, so tests can pass while UB happened; always build with it or set
`halt_on_error=1`. Misaligned loads from byte buffers are fixed with `memcpy` into a
properly typed local.

## MemorySanitizer

```text
WARNING: MemorySanitizer: use-of-uninitialized-value
    #0 in validate src/check.c:30
  Uninitialized value was created by a heap allocation
    #0 in malloc
    #1 in read_record src/io.c:12
```

The warning fires where an uninitialised value affects control flow or is passed to a
syscall, which can be far from where it was created; the "created by" section (needs
`-fsanitize-memory-track-origins=2`) points to the origin. False positives almost
always mean a non-instrumented library (including libc++ or a prebuilt dependency) wrote
the memory.

## ThreadSanitizer

```text
WARNING: ThreadSanitizer: data race (pid=...)
  Write of size 8 at 0x... by thread T2:
    #0 counter_inc src/stats.c:14
  Previous read of size 8 at 0x... by main thread:
    #0 counter_get src/stats.c:20
```

Two stacks touching the same address with at least one write and no common lock.
Fix with a mutex, C11 atomics (`atomic_fetch_add`), or by not sharing the data.

## Valgrind memcheck equivalents

| Valgrind message | ASan equivalent |
|---|---|
| Invalid write of size N / Invalid read of size N | heap-buffer-overflow or use-after-free (check "Address ... is N bytes after a block" vs "inside a block of size N free'd") |
| Conditional jump or move depends on uninitialised value(s) | MSan use-of-uninitialized-value (add `--track-origins=yes`) |
| Invalid free() / delete / delete[] | double-free or bad free |
| definitely lost | direct leak |
| indirectly lost | indirect leak |
| still reachable | memory alive at exit; usually not a bug |

Valgrind runs 20-50x slower than native; use small inputs.
