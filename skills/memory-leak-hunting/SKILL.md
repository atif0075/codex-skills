---
name: memory-leak-hunting
description: Finds and fixes memory leaks in browser apps, Node.js, JVM and Python services - confirms a real leak versus cache growth or fragmentation, reproduces it with a repeated action, compares heap snapshots to find what accumulates, walks retainer paths to the root that holds it, and proves the fix with a flat memory curve. Use when RSS or heap grows until OOM kills or restarts, a single-page app slows down after long use, detached DOM nodes pile up, or someone asks why memory keeps climbing.
license: MIT
---

# Memory leak hunting

Done well means: you proved memory grows per repetition of a specific action (not just
"over time"), named the object type that accumulates and the reference chain that keeps
it alive, removed that reference, and showed memory plateauing across many more
repetitions than before.

## Is it a leak?

| Pattern | Likely meaning | Next step |
|---|---|---|
| Heap rises then drops after GC, saw-tooth with flat baseline | Normal allocation | Not a leak; maybe GC pressure (profile allocations instead) |
| Baseline after GC rises with each repetition of an action, never returns | Leak | Continue below |
| Rises quickly then plateaus | Cache or pool warming up | Check cache bounds; may be fine |
| Heap flat but RSS keeps growing | Native memory, buffers, fragmentation, off-heap | Runtime-specific tools (native memory tracking, memray --native, `process.memoryUsage().external`) |
| Grows with traffic, falls with traffic | Load-proportional state (sessions, queues) | Capacity issue, not a leak |

Always force GC before measuring the baseline (DevTools trash icon, `node --expose-gc`
and `global.gc()`, `jcmd <pid> GC.run`, `gc.collect()`), or you compare garbage.

## Workflow

```
- [ ] 1. Get the memory curve (metrics, container stats, DevTools memory timeline) and its time scale
- [ ] 2. Find an action that leaks: request type, route change, modal open/close, job run
- [ ] 3. Reproduce locally: warm up, snapshot, repeat action N times, GC, snapshot, repeat N, GC, snapshot
- [ ] 4. Compare snapshots: object types whose count grows by ~N (or a multiple) per round
- [ ] 5. Pick one leaked instance; read its retainer path to a GC root
- [ ] 6. Find the code that creates that reference; fix it; repeat step 3 and see counts stay flat
- [ ] 7. Watch production memory after deploy for a full cycle (day or traffic peak)
```

### The three-snapshot technique

1. Warm up (do the action a few times so caches, JIT and lazy modules settle).
2. Snapshot A.
3. Do the action N times (pick N like 10 or 50, easy to spot in counts). GC. Snapshot B.
4. Do it N more times. GC. Snapshot C.
5. Objects allocated between A and B that are still alive in C, and whose count grows by
   N per round, are the leak candidates. Ignore one-off growth.

Use a distinctive N: if `Listener` count grows by exactly 50 per round of 50 page opens,
you have the culprit type.

### Reading retainer paths

From a leaked object, follow retainers upward until you reach something long-lived:
a module-level variable, a global, a singleton service, an event emitter, a timer, a
closure captured by one of those. That link is the bug. Ignore internal/system edges
(`(system)`, weak references, `WeakMap` values keyed by live keys are not leaks).

## The usual suspects

| Leak source | Looks like | Fix |
|---|---|---|
| Event listeners not removed (DOM, EventEmitter, socket, store subscriptions) | Growing listener arrays; detached DOM retained via closure | Remove on teardown; `AbortController` signal for `addEventListener`; React effect cleanup |
| Timers and intervals never cleared | Closures retained by timer list | `clearInterval`/`clearTimeout` on teardown; `unref()` in Node for background timers |
| Unbounded caches and memoisation | `Map`/dict grows with distinct keys | LRU with max size and TTL; `WeakMap` when keyed by objects |
| Module-level arrays collecting per-request data | Arrays of request/response objects | Scope to the request; ship to a queue or logger instead |
| Detached DOM nodes held by JS | "Detached" elements in browser snapshots | Null references on unmount; avoid storing elements in long-lived structures |
| Closures capturing large scopes | Small function retaining a big array/object | Extract the needed value before creating the closure |
| Promises that never settle, pending requests without timeouts | Growing pending promise/callback count | Timeouts and `AbortSignal.timeout()`; reject on shutdown |
| Per-request class definitions, regex or schema compilation in some libraries | Growing `Code`/class metadata (Metaspace in JVM) | Create once at startup |
| ThreadLocal / context not cleared in pooled threads (JVM) | Values retained by thread pool threads | `remove()` in `finally` |
| Native handles: unclosed files, sockets, DB cursors, streams | RSS grows, fd count grows | `using`/`try-with-resources`/`with`; close in `finally` |

## Production safety

- Heap snapshots pause the process and can need as much extra memory as the heap
  itself. Taking one on an instance near its limit can trigger the OOM you are hunting.
  Prefer a canary or an instance removed from the load balancer, and get the user's
  approval before touching production.
- Heap dumps contain user data (tokens, emails, payloads). Treat them as sensitive:
  do not upload them to third-party tools or commit them; delete after analysis.
- Automatic dump on OOM is cheap insurance: JVM `-XX:+HeapDumpOnOutOfMemoryError`,
  Node `--heapsnapshot-near-heap-limit=2`.

## Runtime recipes

For exact commands per runtime (Chrome DevTools and memlab, Node inspector and
`--heapsnapshot-signal`, JVM `jcmd`/JFR/Eclipse MAT, Python `tracemalloc`/memray/objgraph,
Go heap profiles), read [references/runtime-recipes.md](references/runtime-recipes.md)
once you know which runtime leaks.

## Verification

- Repeat the reproduction with 3-5x more iterations than before: the leaked type's count
  stays flat between snapshots and the post-GC baseline plateaus.
- Add a regression test where practical: a loop of the action with a heap-size or
  object-count assertion (memlab scenario for browsers, `process.memoryUsage()` delta
  with forced GC in Node, `tracemalloc` delta in Python), tolerant of noise.
- In production, the memory graph over a full traffic cycle is flat or saw-tooth with a
  stable floor; restarts due to OOM stop.

## Report template

```markdown
## Memory leak: <service / app>
Symptom: heap +40 MB/hour, OOM restart every ~9 h (container limit 1 GB)
Repro: open and close the order drawer 50x; post-GC heap +6.1 MB per round
Leaked type: `OrderDrawerController` (+50 per round), retaining ~120 KB each
Retainer path: window -> eventBus.listeners['order:update'][n] -> closure -> controller
Root cause: subscription in mount() never unsubscribed (src/orders/drawer.ts:44)
Fix: unsubscribe in destroy(); AbortController for DOM listeners
Proof: 250 open/close cycles, post-GC heap flat (+/-0.3 MB); memlab scenario added
Production: watch memory for 24 h after deploy
```
